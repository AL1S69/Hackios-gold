#!/usr/bin/env python3
"""Install GOLDSD06 logger: per-boot fixed slot, RAM ring producer, background data+double-tail commits."""
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text()
start=s.index('/* ---------------------------------------------------------------------------------------------\n * Persistent console log to the SD card (gold).')
new=r'''/* ---------------------------------------------------------------------------------------------
 * Persistent console log to the SD card (gold), GOLDSD06.
 *
 * _cnputc can run during panic/debugger and on multiple CPUs. It only try-appends to a 1 MiB RAM
 * ring and never performs IO, sleeps, allocates or waits. A delayed worker starts only after
 * redwood_sd_root has identified the card. It shares sd_lock with sd_strategy for every MSDC1
 * transaction; no logger write can race root APFS reads.
 *
 * SD LBA 0x3800000, 16 MiB reserved outside system.apfs. Header sectors 0-1 alternate CRC commits.
 * Remaining sectors are divided into non-overlapping 1 MiB per-boot slots. Each slot reserves its
 * last two sectors as alternating partial-tail sectors; the earlier sectors hold complete data
 * sectors. A new boot gets the next slot, so previous boot logs survive until all 15 slots wrap.
 * Header commits are made only after data write and RCA CMD13 READY/TRAN. Each header stores the
 * boot id, slot, exact committed bytes, retained start, partial-tail selector/length, loss count,
 * generation and CRC. The host decoder reads only the range selected by the newest valid header.
 * ------------------------------------------------------------------------------------------- */
#define SDLOG_LBA_START        0x3800000ull
#define SDLOG_SECTORS          32768u
#define SDLOG_HEADER_COPIES    2u
#define SDLOG_DATA_SECTORS     (SDLOG_SECTORS - SDLOG_HEADER_COPIES)
#define SDLOG_RAM_BYTES        (1u << 20)
#define SDLOG_SESSION_SECTORS  (SDLOG_RAM_BYTES / 512u)
#define SDLOG_TAIL_COPIES      2u
#define SDLOG_PAYLOAD_SECTORS  (SDLOG_SESSION_SECTORS - SDLOG_TAIL_COPIES)
#define SDLOG_SESSION_COUNT    (SDLOG_DATA_SECTORS / SDLOG_SESSION_SECTORS)
#define SDLOG_BATCH_SECTORS    32u
#define SDLOG_PERIOD_MS        250u
#define SDLOG_TXDATA           0x18
#define SDLOG_CMD_WR           (1u << 13)
#define SDLOG_MAGIC            "GOLDSD06"
#define SDLOG_VERSION          6u
#define SDLOG_NO_TAIL          0xffffffffu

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
	uint32_t tail_sector;
	uint32_t tail_bytes;
	uint32_t crc32;
	uint8_t reserved[512 - 8 - 4 - 4 - 8 - 4 - 4 - 8 - 8 - 8 - 8 - 4 - 4 - 4];
};
_Static_assert(sizeof(struct sdlog_header) == 512, "GOLDSD06 header exactly one sector");

static uint8_t sdlog_ring[SDLOG_RAM_BYTES];
static uint8_t sdlog_sector[512] __attribute__((aligned(16)));
static uint8_t sdlog_header_sector[512] __attribute__((aligned(16)));
static uint64_t sdlog_total_bytes;       /* absolute byte cursor in this boot's RAM producer ring */
static uint64_t sdlog_session_base;     /* RAM cursor captured at logger start, sector aligned */
static uint64_t sdlog_data_flushed;     /* complete data bytes persisted in this slot */
static uint64_t sdlog_committed_bytes;  /* exact data+tail end committed in header */
static uint64_t sdlog_retained_start;
static uint64_t sdlog_dropped_bytes;
static uint64_t sdlog_callback_drops;
static uint64_t sdlog_boot_id;
static uint64_t sdlog_flush_sequence;
static uint64_t sdlog_last_io_error;
static uint32_t sdlog_session_start_sector;
static uint32_t sdlog_tail_selector;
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
	uint32_t expected;
	bcopy(sector, &h, sizeof(h));
	if (bcmp(h.magic, SDLOG_MAGIC, 8) || h.version != SDLOG_VERSION ||
	    h.header_bytes != sizeof(h) || h.session_sectors != SDLOG_SESSION_SECTORS ||
	    h.session_start_sector + h.session_sectors > SDLOG_DATA_SECTORS ||
	    h.retained_start > h.committed_bytes ||
	    h.committed_bytes - h.retained_start > SDLOG_RAM_BYTES ||
	    (h.tail_bytes && (h.tail_bytes >= 512 || h.tail_sector < SDLOG_PAYLOAD_SECTORS ||
	                      h.tail_sector >= SDLOG_SESSION_SECTORS)) ||
	    (!h.tail_bytes && h.tail_sector != SDLOG_NO_TAIL)) {
		return false;
	}
	expected = h.crc32;
	h.crc32 = 0;
	if (sdlog_crc32((const uint8_t *)&h, sizeof(h)) != expected) {
		return false;
	}
	*out = h;
	return true;
}

static bool
sdlog_read_sector_locked(uint64_t lba, uint8_t *dst)
{
	return sd_read_blocks(lba, 1, (uint32_t *)(void *)dst);
}

/* Caller holds sd_lock shared with sd_strategy. One CMD24; poll exact FIFO occupancy semantics. */
static bool
sdlog_write_sector_locked(uint64_t lba, const uint8_t *data)
{
	uint32_t status = 0, words_left = 128, spins = 0;
	unsigned long response = 0;
	const uint32_t *words = (const uint32_t *)(const void *)data;
	if (!sd_card_ready || !sd_msdc || !sd_wait_idle()) return false;
	sdwr(MSDC_CFG, sdrd(MSDC_CFG) | MSDC_CFG_PIO);
	sdwr(MSDC_FIFOCS, sdrd(MSDC_FIFOCS) | MSDC_FIFOCS_CLR);
	sdwr(MSDC_INT, sdrd(MSDC_INT));
	sd_int_seen = 0;
	sdwr(SDC_BLK_NUM, 1);
	sdwr(SDC_ARG, (uint32_t)lba);
	sdwr(SDC_CMD, 24 | CMD_RSP_R1 | SDLOG_CMD_WR | CMD_DTYPE_SINGLE | CMD_BLKLEN(512));
	if (!sd_wait_int(INT_CMDRDY, INT_CMDTMO | INT_RSPCRCERR)) return false;
	while (words_left) {
		uint32_t tx_bytes = (sdrd(MSDC_FIFOCS) >> 16) & 0xff;
		status = sdrd(MSDC_INT);
		if (status & (INT_DATTMO | INT_DATCRCERR)) { sdwr(MSDC_INT, status); return false; }
		if (tx_bytes <= 124u) { sdwr(SDLOG_TXDATA, *words++); words_left--; }
		else if (++spins > 20000000u) return false;
	}
	if (!sd_wait_int(INT_XFER_COMPL, INT_DATTMO | INT_DATCRCERR) || !sd_wait_idle()) return false;
	for (uint32_t retry = 0; retry < 500; retry++) {
		if (!sd_cmd(13, sd_rca << 16, CMD_RSP_R1, &response)) return false;
		if (((response >> 9) & 0xfu) == 4u && (response & (1u << 8))) return true;
		delay(1000);
	}
	return false;
}

static bool
sdlog_commit_header_locked(uint64_t committed, uint32_t tail_sector, uint32_t tail_bytes, uint64_t dropped)
{
	struct sdlog_header *h = (struct sdlog_header *)(void *)sdlog_header_sector;
	bzero(sdlog_header_sector, 512);
	bcopy(SDLOG_MAGIC, h->magic, 8);
	h->version = SDLOG_VERSION; h->header_bytes = sizeof(*h); h->boot_id = sdlog_boot_id;
	h->session_start_sector = sdlog_session_start_sector; h->session_sectors = SDLOG_SESSION_SECTORS;
	h->committed_bytes = committed;
	h->retained_start = committed > SDLOG_RAM_BYTES ? committed - SDLOG_RAM_BYTES : 0;
	h->dropped_bytes = dropped; h->flush_sequence = ++sdlog_flush_sequence;
	h->tail_sector = tail_sector; h->tail_bytes = tail_bytes; h->crc32 = 0;
	h->crc32 = sdlog_crc32(sdlog_header_sector, 512);
	return sdlog_write_sector_locked(SDLOG_LBA_START + (h->flush_sequence & 1u), sdlog_header_sector);
}

static bool
sdlog_begin_session_locked(void)
{
	struct sdlog_header a, b;
	bool va, vb;
	bzero(&a, sizeof(a)); bzero(&b, sizeof(b));
	va = sdlog_read_sector_locked(SDLOG_LBA_START, sdlog_header_sector) && sdlog_header_valid(sdlog_header_sector, &a);
	vb = sdlog_read_sector_locked(SDLOG_LBA_START + 1, sdlog_header_sector) && sdlog_header_valid(sdlog_header_sector, &b);
	if (va || vb) {
		const struct sdlog_header *last = (!vb || (va && a.flush_sequence >= b.flush_sequence)) ? &a : &b;
		sdlog_flush_sequence = last->flush_sequence;
		sdlog_session_start_sector = (last->session_start_sector + SDLOG_SESSION_SECTORS) %
		    (SDLOG_SESSION_COUNT * SDLOG_SESSION_SECTORS);
	} else { sdlog_flush_sequence = 0; sdlog_session_start_sector = 0; }
	lck_spin_lock(&sdlog_ring_lock);
	uint64_t oldest = sdlog_total_bytes > SDLOG_RAM_BYTES ? sdlog_total_bytes - SDLOG_RAM_BYTES : 0;
	sdlog_session_base = (oldest + 511u) & ~511ull;
	sdlog_data_flushed = sdlog_committed_bytes = 0;
	sdlog_retained_start = sdlog_dropped_bytes = sdlog_session_base;
	sdlog_tail_selector = 0;
	sdlog_boot_id = mach_absolute_time() ^ (uint64_t)(uintptr_t)&sdlog_ring;
	lck_spin_unlock(&sdlog_ring_lock);
	return sdlog_commit_header_locked(0, SDLOG_NO_TAIL, 0, sdlog_dropped_bytes);
}

static void
sdlog_thread_call(__unused thread_call_param_t p0, __unused thread_call_param_t p1)
{
	uint32_t deadline;
	if (!sdlog_enabled) return;
	lck_mtx_lock(&sd_lock);
	uint32_t written = 0;
	while (written < SDLOG_BATCH_SECTORS) {
		uint64_t total, oldest, absolute_pos, local_pos;
		lck_spin_lock(&sdlog_ring_lock);
		total = sdlog_total_bytes; oldest = total > SDLOG_RAM_BYTES ? total - SDLOG_RAM_BYTES : 0;
		if (sdlog_data_flushed < oldest) {
			sdlog_dropped_bytes += oldest - sdlog_data_flushed;
			sdlog_data_flushed = (oldest + 511u) & ~511ull;
			sdlog_retained_start = sdlog_data_flushed - sdlog_session_base;
		}
		absolute_pos = sdlog_data_flushed;
		local_pos = absolute_pos - sdlog_session_base;
		uint64_t session_limit = (uint64_t)SDLOG_PAYLOAD_SECTORS * 512u;
		if (local_pos + 512u > session_limit || absolute_pos + 512u > total) {
			lck_spin_unlock(&sdlog_ring_lock);
			break;
		}
		bcopy(&sdlog_ring[absolute_pos % SDLOG_RAM_BYTES], sdlog_sector, 512);
		lck_spin_unlock(&sdlog_ring_lock);
		uint32_t data_index = (uint32_t)(local_pos / 512u);
		uint64_t data_lba = SDLOG_LBA_START + SDLOG_HEADER_COPIES + sdlog_session_start_sector + data_index;
		if (!sdlog_write_sector_locked(data_lba, sdlog_sector)) { sdlog_last_io_error++; sdlog_enabled = false; break; }
		sdlog_data_flushed = absolute_pos + 512u;
		written++;
	}
	/* Persist the partial tail in an alternating scratch sector: never overwrite the tail referenced
	 * by the previous header before the new header is committed. */
	uint64_t total, dropped, local_end;
	uint32_t tail_bytes = 0, tail_sector = SDLOG_NO_TAIL;
	lck_spin_lock(&sdlog_ring_lock);
	total = sdlog_total_bytes; dropped = sdlog_dropped_bytes + os_atomic_load(&sdlog_callback_drops, relaxed);
	local_end = total > sdlog_session_base ? total - sdlog_session_base : 0;
	if (local_end > (uint64_t)SDLOG_PAYLOAD_SECTORS * 512u) {
		dropped += local_end - (uint64_t)SDLOG_PAYLOAD_SECTORS * 512u;
		local_end = (uint64_t)SDLOG_PAYLOAD_SECTORS * 512u;
	}
	if (local_end > sdlog_data_flushed - sdlog_session_base) {
		tail_bytes = (uint32_t)(local_end - (sdlog_data_flushed - sdlog_session_base));
		if (tail_bytes > 511u) tail_bytes = 511u;
		sdlog_tail_selector ^= 1u;
		tail_sector = SDLOG_PAYLOAD_SECTORS + sdlog_tail_selector;
		uint64_t tail_abs = sdlog_session_base + sdlog_data_flushed - sdlog_session_base;
		bzero(sdlog_sector, 512);
		for (uint32_t i = 0; i < tail_bytes; i++) sdlog_sector[i] = sdlog_ring[(tail_abs + i) % SDLOG_RAM_BYTES];
	}
	lck_spin_unlock(&sdlog_ring_lock);
	if (tail_bytes && sdlog_enabled) {
		uint64_t lba = SDLOG_LBA_START + SDLOG_HEADER_COPIES + sdlog_session_start_sector + tail_sector;
		if (!sdlog_write_sector_locked(lba, sdlog_sector)) { sdlog_last_io_error++; sdlog_enabled = false; }
	}
	uint64_t commit_end = local_end;
	uint32_t commit_tail = tail_bytes ? tail_sector : SDLOG_NO_TAIL;
	if (sdlog_enabled && (written || tail_bytes || sdlog_committed_bytes != commit_end)) {
		if (sdlog_commit_header_locked(commit_end, commit_tail, tail_bytes, dropped)) sdlog_committed_bytes = commit_end;
		else { sdlog_last_io_error++; sdlog_enabled = false; }
	}
	lck_mtx_unlock(&sd_lock);
	if (sdlog_enabled) { clock_interval_to_deadline(SDLOG_PERIOD_MS, NSEC_PER_MSEC, &deadline); thread_call_enter_delayed(sdlog_call, deadline); }
}

static void
sdlog_start(void)
{
	if (sdlog_worker_started || !sd_card_ready || !sd_msdc) return;
	lck_mtx_lock(&sd_lock);
	bool ok = sdlog_begin_session_locked();
	lck_mtx_unlock(&sd_lock);
	if (!ok) { sdlog_last_io_error++; printf("sdlog: initial session commit failed\n"); return; }
	sdlog_call = thread_call_allocate(sdlog_thread_call, NULL);
	if (!sdlog_call) { printf("sdlog: cannot allocate worker call\n"); return; }
	sdlog_worker_started = true; sdlog_enabled = true; thread_call_enter(sdlog_call);
	printf("sdlog: GOLDSD06 session %llx slot %u started, RAM ring %u bytes\n", sdlog_boot_id, sdlog_session_start_sector, SDLOG_RAM_BYTES);
}

void
redwood_sdlog_putc(char c)
{
	if (!lck_spin_try_lock(&sdlog_ring_lock)) { os_atomic_inc(&sdlog_callback_drops, relaxed); return; }
	sdlog_ring[sdlog_total_bytes % SDLOG_RAM_BYTES] = (uint8_t)c;
	sdlog_total_bytes++;
	lck_spin_unlock(&sdlog_ring_lock);
}

static void
redwood_sdlog_init(void)
{
	if (sd_card_ready) sdlog_start();
}

'''
anchor='/* ---------------------------------------------------------------------------------------------\n * Persistent console log to the SD card (gold).'
start=s.index(anchor)
s=s[:start]+new
p.write_text(s)
print('installed GOLDSD06 with alternating partial-tail sectors and non-overlapping boot slots')
