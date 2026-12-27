#!/usr/bin/env python3
"""Rewrite gold SD logger as a per-boot session ring with deferred sector I/O."""
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text()
start=s.index('/* ---------------------------------------------------------------------------------------------\n * Persistent console log to the SD card (gold).')
new=r'''/* ---------------------------------------------------------------------------------------------
 * Persistent console log to the SD card (gold).
 *
 * Why the old logger produced no readable log: it probed CMD13 with argument 0 although SD RCA
 * was assigned by CMD3; it initialized only in redwood_input_init after root mount (losing earliest
 * root/dyld messages); it issued synchronous CMD24 writes from _cnputc when a sector filled; and it
 * had no lock shared with sd_strategy, so writer and root reader could corrupt each other's MSDC1
 * command/FIFO state. Its partial sector vanished on reboot and there was no magic/header/CRC to
 * identify valid bytes. The first redesign fixed some of these but its recovery reused the prior
 * boot's absolute byte sequence to index a zeroed RAM ring. This version uses per-boot sessions.
 *
 * _cnputc is safe in panic/debugger and multi-CPU contexts: redwood_sdlog_putc only try-locks and
 * appends one byte to a static RAM ring; it never sleeps, formats, maps IO or touches MSDC registers.
 * After redwood_sd_root has identified the card and published sd0, a delayed worker writes batches
 * under sd_lock, shared with sd_strategy. Sector data is written first; an alternating, CRC-checked
 * GOLDSD04 header commits the exact session byte range last. Partial tails are zero-padded on disk
 * but header committed_bytes remains exact. Every boot selects a fresh 1 MiB slot in the reserved
 * 16 MiB region, preserving the prior boots until slots wrap (15 sessions).
 * ------------------------------------------------------------------------------------------- */
#define SDLOG_LBA_START        0x3800000ull
#define SDLOG_SECTORS          32768u
#define SDLOG_HEADER_COPIES    2u
#define SDLOG_DATA_SECTORS     (SDLOG_SECTORS - SDLOG_HEADER_COPIES)
#define SDLOG_DATA_BYTES       ((uint64_t)SDLOG_DATA_SECTORS * 512ull)
#define SDLOG_RAM_BYTES        (1u << 20)
#define SDLOG_SESSION_SECTORS  (SDLOG_RAM_BYTES / 512u)
#define SDLOG_SESSION_COUNT    (SDLOG_DATA_SECTORS / SDLOG_SESSION_SECTORS)
#define SDLOG_BATCH_SECTORS    64u              /* 32 KiB maximum while holding sd_lock */
#define SDLOG_PERIOD_MS        250u
#define SDLOG_TXDATA           0x18
#define SDLOG_CMD_WR           (1u << 13)
#define SDLOG_MAGIC            "GOLDSD04"
#define SDLOG_VERSION          4u

struct sdlog_header {
	char magic[8];
	uint32_t version;
	uint32_t header_bytes;
	uint64_t boot_id;
	uint32_t session_start_sector;
	uint32_t session_sectors;
	uint64_t committed_bytes;
	uint64_t retained_start;
	uint64_t dropped_bytes;
	uint64_t flush_sequence;
	uint32_t crc32;
	uint8_t reserved[512 - 8 - 4 - 4 - 8 - 4 - 4 - 8 - 8 - 8 - 8 - 4];
};
_Static_assert(sizeof(struct sdlog_header) == 512, "GOLDSD04 header must be exactly one sector");

static uint8_t sdlog_ring[SDLOG_RAM_BYTES];
static uint8_t sdlog_sector[512] __attribute__((aligned(16)));
static uint8_t sdlog_header_sector[512] __attribute__((aligned(16)));
static uint64_t sdlog_total_bytes;       /* current-session sequence; indexes the RAM ring */
static uint64_t sdlog_flushed_bytes;     /* exact current-session end committed to disk */
static uint64_t sdlog_retained_start;    /* oldest current-session byte still present */
static uint64_t sdlog_dropped_bytes;
static uint64_t sdlog_callback_drops;
static uint64_t sdlog_boot_id;
static uint64_t sdlog_flush_sequence;
static uint64_t sdlog_last_io_error;
static uint32_t sdlog_session_start_sector;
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
	struct sdlog_header h;
	uint32_t crc;
	bcopy(sector, &h, sizeof(h));
	if (bcmp(h.magic, SDLOG_MAGIC, 8) || h.version != SDLOG_VERSION ||
	    h.header_bytes != sizeof(h) || h.session_sectors != SDLOG_SESSION_SECTORS ||
	    h.session_start_sector >= SDLOG_DATA_SECTORS ||
	    h.session_start_sector + h.session_sectors > SDLOG_DATA_SECTORS ||
	    h.retained_start > h.committed_bytes || h.committed_bytes - h.retained_start > SDLOG_RAM_BYTES) {
		return false;
	}
	crc = h.crc32;
	h.crc32 = 0;
	if (sdlog_crc32((const uint8_t *)&h, sizeof(h)) != crc) {
		return false;
	}
	*out = h;
	return true;
}

/* Caller holds sd_lock, the same lock that serializes sd_strategy root reads. */
static bool
sdlog_read_sector_locked(uint64_t lba, uint8_t *dst)
{
	return sd_read_blocks(lba, 1, (uint32_t *)(void *)dst);
}

/* CMD24 sector write. PIO TXCNT is occupancy in bytes; reserve a whole 32-bit word (<=124). */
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
		uint32_t tx_bytes = (sdrd(MSDC_FIFOCS) >> 16) & 0xff;
		status = sdrd(MSDC_INT);
		if (status & (INT_DATTMO | INT_DATCRCERR)) {
			sdwr(MSDC_INT, status);
			return false;
		}
		if (tx_bytes <= 124u) {
			sdwr(SDLOG_TXDATA, *words++);
			words_left--;
		} else if (++spins > 20000000u) {
			return false;
		}
	}
	if (!sd_wait_int(INT_XFER_COMPL, INT_DATTMO | INT_DATCRCERR) || !sd_wait_idle()) {
		return false;
	}
	for (uint32_t retry = 0; retry < 500; retry++) {
		if (!sd_cmd(13, sd_rca << 16, CMD_RSP_R1, &response)) {
			return false;
		}
		if (((response >> 9) & 0xfu) == 4u && (response & (1u << 8))) {
			return true; /* READY_FOR_DATA and current state TRAN */
		}
		delay(1000);
	}
	return false;
}

static bool
sdlog_commit_header_locked(uint64_t committed, uint64_t dropped)
{
	struct sdlog_header *h = (struct sdlog_header *)(void *)sdlog_header_sector;
	bzero(sdlog_header_sector, sizeof(sdlog_header_sector));
	bcopy(SDLOG_MAGIC, h->magic, 8);
	h->version = SDLOG_VERSION;
	h->header_bytes = sizeof(*h);
	h->boot_id = sdlog_boot_id;
	h->session_start_sector = sdlog_session_start_sector;
	h->session_sectors = SDLOG_SESSION_SECTORS;
	h->committed_bytes = committed;
	h->retained_start = sdlog_retained_start;
	h->dropped_bytes = dropped;
	h->flush_sequence = ++sdlog_flush_sequence;
	h->crc32 = 0;
	h->crc32 = sdlog_crc32(sdlog_header_sector, sizeof(sdlog_header_sector));
	return sdlog_write_sector_locked(SDLOG_LBA_START + (h->flush_sequence & 1u), sdlog_header_sector);
}

/* Recover header sequence and choose next independent, non-overlapping 1MiB session slot. */
static bool
sdlog_begin_session_locked(void)
{
	struct sdlog_header a, b;
	bool va, vb;
	bzero(&a, sizeof(a));
	bzero(&b, sizeof(b));
	va = sdlog_read_sector_locked(SDLOG_LBA_START, sdlog_header_sector) && sdlog_header_valid(sdlog_header_sector, &a);
	vb = sdlog_read_sector_locked(SDLOG_LBA_START + 1, sdlog_header_sector) && sdlog_header_valid(sdlog_header_sector, &b);
	const struct sdlog_header *last = NULL;
	if (va || vb) {
		last = (!vb || (va && a.flush_sequence >= b.flush_sequence)) ? &a : &b;
		sdlog_flush_sequence = last->flush_sequence;
		sdlog_session_start_sector = (last->session_start_sector + SDLOG_SESSION_SECTORS) %
		    (SDLOG_SESSION_COUNT * SDLOG_SESSION_SECTORS);
	} else {
		sdlog_flush_sequence = 0;
		sdlog_session_start_sector = 0;
	}
	sdlog_boot_id = mach_absolute_time() ^ (uint64_t)(uintptr_t)&sdlog_ring;
	sdlog_total_bytes = sdlog_flushed_bytes = sdlog_retained_start = sdlog_dropped_bytes = 0;
	return sdlog_commit_header_locked(0, 0); /* durable marker: new session started */
}

static void
sdlog_thread_call(__unused thread_call_param_t p0, __unused thread_call_param_t p1)
{
	uint32_t deadline;
	if (!sdlog_enabled) {
		return;
	}
	lck_mtx_lock(&sd_lock);
	uint32_t written = 0;
	while (written < SDLOG_BATCH_SECTORS) {
		uint64_t total, pos;
		lck_spin_lock(&sdlog_ring_lock);
		total = sdlog_total_bytes;
		uint64_t oldest = total > SDLOG_RAM_BYTES ? total - SDLOG_RAM_BYTES : 0;
		pos = sdlog_flushed_bytes;
		if (pos < oldest) {
			sdlog_dropped_bytes += oldest - pos;
			sdlog_retained_start = oldest;
			sdlog_flushed_bytes = pos = oldest;
		}
		if (pos >= total) {
			lck_spin_unlock(&sdlog_ring_lock);
			break;
		}
		uint64_t base = pos & ~511ull;
		uint32_t in_sector = (uint32_t)(pos - base);
		uint32_t copy = (uint32_t)MIN((uint64_t)(512u - in_sector), total - pos);
		bzero(sdlog_sector, sizeof(sdlog_sector));
		for (uint32_t i = 0; i < copy; i++) {
			sdlog_sector[in_sector + i] = sdlog_ring[(pos + i) % SDLOG_RAM_BYTES];
		}
		lck_spin_unlock(&sdlog_ring_lock);
		uint32_t data_index = (uint32_t)((base / 512u) % SDLOG_SESSION_SECTORS);
		uint64_t lba = SDLOG_LBA_START + SDLOG_HEADER_COPIES +
		    sdlog_session_start_sector + data_index;
		if (!sdlog_write_sector_locked(lba, sdlog_sector)) {
			sdlog_last_io_error++;
			sdlog_enabled = false;
			break;
		}
		uint64_t new_end = pos + copy;
		uint64_t dropped;
		lck_spin_lock(&sdlog_ring_lock);
		if (new_end > sdlog_flushed_bytes) {
			sdlog_flushed_bytes = new_end;
		}
		dropped = sdlog_dropped_bytes + os_atomic_load(&sdlog_callback_drops, relaxed);
		lck_spin_unlock(&sdlog_ring_lock);
		/* Header commit after every data sector; commit pointer is byte exact, including partial tail. */
		if (!sdlog_commit_header_locked(new_end, dropped)) {
			sdlog_last_io_error++;
			sdlog_enabled = false;
			break;
		}
		written++;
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
	if (sdlog_worker_started || !sd_card_ready || !sd_msdc) {
		return;
	}
	lck_mtx_lock(&sd_lock);
	bool ok = sdlog_begin_session_locked();
	lck_mtx_unlock(&sd_lock);
	if (!ok) {
		sdlog_last_io_error++;
		printf("sdlog: failed to commit session header, disabled\n");
		return;
	}
	sdlog_call = thread_call_allocate(sdlog_thread_call, NULL);
	if (!sdlog_call) {
		printf("sdlog: cannot allocate worker call\n");
		return;
	}
	sdlog_worker_started = true;
	sdlog_enabled = true;
	thread_call_enter(sdlog_call);
	printf("sdlog: GOLDSD04 session %llx slot %u started, RAM ring %u bytes\n",
	    sdlog_boot_id, sdlog_session_start_sector, SDLOG_RAM_BYTES);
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
	if (sd_card_ready) {
		sdlog_start();
	}
}

'''

anchor='/* ---------------------------------------------------------------------------------------------\n * Persistent console log to the SD card (gold).'
start=s.index(anchor)
s=s[:start]+new
p.write_text(s)
print('GOLDSD04 session ring installed; one reserved slot per boot, correct header/recovery contract')
