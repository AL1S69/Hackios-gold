#!/usr/bin/env python3
"""Replace logger block with a simpler per-boot, sector-aligned, CRC-committed SD ring."""
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text()
start=s.index('/* ---------------------------------------------------------------------------------------------\n * Persistent console log to the SD card (gold).')
new=r'''/* ---------------------------------------------------------------------------------------------
 * Persistent console log to the SD card (gold).
 *
 * The console hook is used from early boot, multiple CPUs, debugger and panic contexts: it must
 * never sleep or perform MMIO. It appends bytes only to a 1 MiB RAM ring with a try-only spin lock.
 * After redwood_sd_root identifies/selects MSDC1, a delayed worker writes batches under sd_lock,
 * the same mutex sd_strategy uses for root reads. Thus logging cannot race the root block path.
 *
 * On-disk area: LBA 0x3800000 (16 MiB outside the system APFS payload at 0x3000000). Sectors 0-1
 * are alternating CRC-protected headers. Remaining sectors are a circular data area. Each boot is
 * an independent session with a deterministic ring start derived from the last header sequence.
 * Data sectors are committed before the new header. Header stores session id, ring start, exact
 * committed byte count, retained byte start, drops, sequence and CRC. A recovery reader chooses the
 * newest valid header; it never treats an uncommitted sector as log data.
 * ------------------------------------------------------------------------------------------- */
#define SDLOG_LBA_START        0x3800000ull
#define SDLOG_SECTORS          32768u
#define SDLOG_DATA_SECTORS     (SDLOG_SECTORS - 2u)
#define SDLOG_DATA_BYTES       ((uint64_t)SDLOG_DATA_SECTORS * 512ull)
#define SDLOG_RAM_BYTES        (1u << 20)
#define SDLOG_BATCH_SECTORS    16u
#define SDLOG_PERIOD_MS        250u
#define SDLOG_TXDATA           0x18
#define SDLOG_CMD_WR           (1u << 13)
#define SDLOG_MAGIC            "GOLDSD03"
#define SDLOG_VERSION          3u

struct sdlog_header {
	char magic[8];
	uint32_t version;
	uint32_t header_bytes;
	uint64_t boot_id;
	uint32_t ring_start_sector;
	uint32_t reserved0;
	uint64_t committed_bytes;
	uint64_t retained_start;
	uint64_t dropped_bytes;
	uint64_t flush_sequence;
	uint32_t crc32;
	uint8_t reserved[512 - 8 - 4 - 4 - 8 - 4 - 4 - 8 - 8 - 8 - 8 - 4];
};
_Static_assert(sizeof(struct sdlog_header) == 512, "SD log header must be one sector");

static uint8_t sdlog_ring[SDLOG_RAM_BYTES];
static uint8_t sdlog_sector[512] __attribute__((aligned(16)));
static uint8_t sdlog_header_sector[512] __attribute__((aligned(16)));
static uint64_t sdlog_total_bytes;
static uint64_t sdlog_flushed_bytes;
static uint64_t sdlog_dropped_bytes;
static uint64_t sdlog_callback_drops;
static uint64_t sdlog_boot_id;
static uint64_t sdlog_flush_sequence;
static uint64_t sdlog_last_io_error;
static uint32_t sdlog_ring_start_sector;
static bool sdlog_enabled;
static bool sdlog_worker_started;
static thread_call_t sdlog_call;
static LCK_GRP_DECLARE(sdlog_lck_grp, "redwood-sdlog");
static LCK_SPIN_DECLARE(sdlog_ring_lock, &sdlog_lck_grp);

static uint32_t
sdlog_crc32(const uint8_t *data, size_t length)
{
	uint32_t crc = 0xffffffffu;
	for (size_t i = 0; i < length; i++) {
		crc ^= data[i];
		for (unsigned bit = 0; bit < 8; bit++) {
			crc = (crc >> 1) ^ (0xedb88320u & (0u - (crc & 1u)));
		}
	}
	return ~crc;
}

static bool
sdlog_header_valid(const uint8_t *sector, struct sdlog_header *out)
{
	struct sdlog_header header;
	uint32_t expected;
	bcopy(sector, &header, sizeof(header));
	if (bcmp(header.magic, SDLOG_MAGIC, sizeof(header.magic)) ||
	    header.version != SDLOG_VERSION || header.header_bytes != sizeof(header) ||
	    header.ring_start_sector >= SDLOG_DATA_SECTORS ||
	    header.retained_start > header.committed_bytes ||
	    header.committed_bytes - header.retained_start > SDLOG_DATA_BYTES) {
		return false;
	}
	expected = header.crc32;
	header.crc32 = 0;
	if (sdlog_crc32((const uint8_t *)&header, sizeof(header)) != expected) {
		return false;
	}
	*out = header;
	return true;
}

/* Logger sector read uses normal SD PIO and must be called with the shared SD lock held. */
static bool
sdlog_read_sector_locked(uint64_t lba, uint8_t *destination)
{
	return sd_read_blocks(lba, 1, (uint32_t *)(void *)destination);
}

/* One CMD24 write; caller holds sd_lock, shared with sd_strategy. */
static bool
sdlog_write_sector_locked(uint64_t lba, const uint8_t *data)
{
	uint32_t status = 0, words_left = 128, spins = 0;
	unsigned long response = 0;
	const uint32_t *words = (const uint32_t *)(const void *)data;

	if (!sd_card_ready || sd_msdc == 0 || !sd_wait_idle()) {
		return false;
	}
	sdwr(MSDC_CFG, sdrd(MSDC_CFG) | MSDC_CFG_PIO);
	sdwr(MSDC_FIFOCS, sdrd(MSDC_FIFOCS) | MSDC_FIFOCS_CLR);
	sdwr(MSDC_INT, sdrd(MSDC_INT));
	sd_int_seen = 0;
	sdwr(SDC_BLK_NUM, 1);
	sdwr(SDC_ARG, (uint32_t)lba);
	sdwr(SDC_CMD, 24 | CMD_RSP_R1 | SDLOG_CMD_WR | CMD_DTYPE_SINGLE | CMD_BLKLEN(512));
	if (!sd_wait_int(INT_CMDRDY, INT_CMDTMO | INT_RSPCRCERR)) {
		return false;
	}
	while (words_left) {
		uint32_t tx_words = (sdrd(MSDC_FIFOCS) >> 16) & 0xff;
		status = sdrd(MSDC_INT);
		if (status & (INT_DATTMO | INT_DATCRCERR)) {
			sdwr(MSDC_INT, status);
			return false;
		}
		/* TXCNT is FIFO occupancy in bytes: one 32-bit write adds four bytes. */
		if (tx_words <= 124u) {
			sdwr(SDLOG_TXDATA, *words++);
			words_left--;
		} else if (++spins > 20000000u) {
			return false;
		}
	}
	if (!sd_wait_int(INT_XFER_COMPL, INT_DATTMO | INT_DATCRCERR) || !sd_wait_idle()) {
		return false;
	}
	/* SD spec: CMD13 is RCA-addressed; wait for READY_FOR_DATA and current_state=TRAN. */
	for (uint32_t retry = 0; retry < 500; retry++) {
		if (!sd_cmd(13, sd_rca << 16, CMD_RSP_R1, &response)) {
			return false;
		}
		if (((response >> 9) & 0xfu) == 4u && (response & (1u << 8))) {
			return true;
		}
		delay(1000);
	}
	return false;
}

static bool
sdlog_commit_header_locked(uint64_t committed, uint64_t dropped)
{
	struct sdlog_header *header = (struct sdlog_header *)(void *)sdlog_header_sector;
	bzero(sdlog_header_sector, sizeof(sdlog_header_sector));
	bcopy(SDLOG_MAGIC, header->magic, 8);
	header->version = SDLOG_VERSION;
	header->header_bytes = sizeof(*header);
	header->boot_id = sdlog_boot_id;
	header->ring_start_sector = sdlog_ring_start_sector;
	header->committed_bytes = committed;
	header->retained_start = committed > SDLOG_DATA_BYTES ? committed - SDLOG_DATA_BYTES : 0;
	header->dropped_bytes = dropped;
	header->flush_sequence = ++sdlog_flush_sequence;
	header->crc32 = 0;
	header->crc32 = sdlog_crc32(sdlog_header_sector, sizeof(sdlog_header_sector));
	return sdlog_write_sector_locked(SDLOG_LBA_START + (header->flush_sequence & 1u), sdlog_header_sector);
}

/* Recover only the alternating-header sequence. Each boot starts a separate byte stream/session. */
static void
sdlog_begin_session_locked(void)
{
	struct sdlog_header first, second;
	bool first_valid, second_valid;
	bzero(&first, sizeof(first));
	bzero(&second, sizeof(second));
	first_valid = sdlog_read_sector_locked(SDLOG_LBA_START, sdlog_header_sector) &&
	    sdlog_header_valid(sdlog_header_sector, &first);
	second_valid = sdlog_read_sector_locked(SDLOG_LBA_START + 1, sdlog_header_sector) &&
	    sdlog_header_valid(sdlog_header_sector, &second);
	if (first_valid || second_valid) {
		const struct sdlog_header *last = (!second_valid || (first_valid &&
		    first.flush_sequence >= second.flush_sequence)) ? &first : &second;
		sdlog_flush_sequence = last->flush_sequence;
	} else {
		sdlog_flush_sequence = 0;
	}
	sdlog_ring_start_sector = (uint32_t)(((sdlog_flush_sequence + 1) * 1024u) % SDLOG_DATA_SECTORS);
	sdlog_boot_id = mach_absolute_time() ^ (uint64_t)(uintptr_t)&sdlog_ring;
	sdlog_total_bytes = 0;
	sdlog_flushed_bytes = 0;
	sdlog_dropped_bytes = 0;
}

/* Background writer: short bounded batches, no console output while holding the SD lock. */
static void
sdlog_thread_call(__unused thread_call_param_t p0, __unused thread_call_param_t p1)
{
	uint32_t deadline;
	if (!sdlog_enabled) {
		return;
	}
	lck_mtx_lock(&sd_lock);
	uint32_t written = 0;
	uint64_t batch_end = sdlog_flushed_bytes;
	while (written < SDLOG_BATCH_SECTORS) {
		uint64_t total, oldest, pos;
		lck_spin_lock(&sdlog_ring_lock);
		total = sdlog_total_bytes;
		oldest = total > SDLOG_RAM_BYTES ? total - SDLOG_RAM_BYTES : 0;
		pos = sdlog_flushed_bytes;
		if (pos < oldest) {
			uint64_t advance = (oldest + 511u) & ~511ull;
			sdlog_dropped_bytes += advance - pos;
			sdlog_flushed_bytes = batch_end = pos = advance;
		}
		if (pos >= total) {
			lck_spin_unlock(&sdlog_ring_lock);
			break;
		}
		uint64_t sector_base = pos & ~511ull;
		/* Never commit a partial block: next tick retries the same tail with the new bytes. */
		if ((pos & 511u) != 0 || pos + 512u > total || sector_base < oldest) {
			lck_spin_unlock(&sdlog_ring_lock);
			break;
		}
		bcopy(&sdlog_ring[pos % SDLOG_RAM_BYTES], sdlog_sector, 512);
		lck_spin_unlock(&sdlog_ring_lock);
		uint32_t ring_sector = (sdlog_ring_start_sector + (uint32_t)(pos / 512u)) % SDLOG_DATA_SECTORS;
		if (!sdlog_write_sector_locked(SDLOG_LBA_START + 2u + ring_sector, sdlog_sector)) {
			sdlog_last_io_error++;
			sdlog_enabled = false;
			break;
		}
		batch_end = pos + 512u;
		sdlog_flushed_bytes = batch_end;
		written++;
	}
	if (written && sdlog_enabled) {
		uint64_t dropped;
		lck_spin_lock(&sdlog_ring_lock);
		dropped = sdlog_dropped_bytes + os_atomic_load(&sdlog_callback_drops, relaxed);
		lck_spin_unlock(&sdlog_ring_lock);
		if (!sdlog_commit_header_locked(batch_end, dropped)) {
			sdlog_last_io_error++;
			sdlog_enabled = false;
		}
	}
	lck_mtx_unlock(&sd_lock);
	if (sdlog_enabled) {
		clock_interval_to_deadline(SDLOG_PERIOD_MS, NSEC_PER_MSEC, &deadline);
		thread_call_enter_delayed(sdlog_call, deadline);
	}
}

static void
sdlog_start(void)
{
	uint32_t deadline;
	if (sdlog_worker_started || !sd_card_ready || !sd_msdc) {
		return;
	}
	lck_mtx_lock(&sd_lock);
	sdlog_begin_session_locked();
	lck_mtx_unlock(&sd_lock);
	sdlog_call = thread_call_allocate(sdlog_thread_call, NULL);
	if (sdlog_call == NULL) {
		printf("sdlog: cannot allocate worker call\n");
		return;
	}
	sdlog_worker_started = true;
	sdlog_enabled = true;
	/* Write initial header before scheduling the flush worker. */
	lck_mtx_lock(&sd_lock);
	bool ok = sdlog_commit_header_locked(0, 0);
	lck_mtx_unlock(&sd_lock);
	if (!ok) {
		sdlog_enabled = false;
		sdlog_last_io_error++;
		printf("sdlog: initial header write failed, disabled\n");
		return;
	}
	thread_call_enter(sdlog_call);
	printf("sdlog: session %llx start sector %u, RAM ring %u bytes\n",
	    sdlog_boot_id, sdlog_ring_start_sector, SDLOG_RAM_BYTES);
}

void
redwood_sdlog_putc(char c)
{
	if (!lck_spin_try_lock(&sdlog_ring_lock)) {
		os_atomic_inc(&sdlog_callback_drops, relaxed);
		return;
	}
	sdlog_ring[sdlog_total_bytes % SDLOG_RAM_BYTES] = (uint8_t)c;
	sdlog_total_bytes++;
	lck_spin_unlock(&sdlog_ring_lock);
}

static void
redwood_sdlog_init(void)
{
	/* Called by redwood_sd_root immediately after SD identify and registration, before APFS mount. */
	if (sd_card_ready) {
		sdlog_start();
	}
}

'''

# Replace tail logger block.
anchor='/* ---------------------------------------------------------------------------------------------\n * Persistent console log to the SD card (gold).'
start=s.index(anchor)
s=s[:start]+new
p.write_text(s)
print('installed session-isolated logger: initial header, full-sector async batches, absolute overwrite semantics')
