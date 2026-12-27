#!/usr/bin/env python3
"""Replace the logger block with a per-boot session format and bounded async flush."""
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text()
start=s.index('/* ---------------------------------------------------------------------------------------------\n * Persistent console log to the SD card (gold).')
end=s.index('/* (The custom on-screen console was removed:', start)
new=r'''/* ---------------------------------------------------------------------------------------------
 * Crash-recoverable console log to the SD card (gold).
 *
 * Important ordering: redwood_sd_root() identifies/selects the card and starts this logger before
 * vfs_mountroot starts reading APFS. Console output never waits on or touches MSDC. It only appends
 * to a fixed 1 MiB RAM ring under a try-only spin lock. A delayed worker batches sector writes and
 * shares sd_lock with sd_strategy, the sole owner of the MSDC1 command/FIFO registers.
 *
 * Disk region: SD LBA 0x3800000, 16 MiB. Sector 0 and 1 are alternating GOLDSD02 commit headers;
 * remaining sectors are the log ring. Each boot creates a new session header (old sessions remain
 * in the ring until overwritten). Data is written first; header with CRC/sequence is committed last.
 * A reader validates both headers, chooses the newest sequence, and reads only the committed range
 * for that boot. Partial tail sectors are padded on disk but committed_bytes is exact.
 * ------------------------------------------------------------------------------------------- */
#define SDLOG_LBA_START        0x3800000ull
#define SDLOG_SECTORS          32768u
#define SDLOG_HEADER_COPIES    2u
#define SDLOG_RING_SECTORS     (SDLOG_SECTORS - SDLOG_HEADER_COPIES)
#define SDLOG_RING_BYTES       ((uint64_t)SDLOG_RING_SECTORS * 512ull)
#define SDLOG_RAM_BYTES        (1u << 20)
#define SDLOG_BATCH_SECTORS    16u
#define SDLOG_PERIOD_MS        250u
#define SDLOG_TXDATA           0x18
#define SDLOG_CMD_WR           (1u << 13)
#define SDLOG_MAGIC            "GOLDSD02"
#define SDLOG_VERSION          2u

struct sdlog_header {
	char magic[8];
	uint32_t version, header_bytes;
	uint64_t boot_id, committed_bytes, first_byte, dropped_bytes, flush_sequence;
	uint32_t crc32;
	uint8_t reserved[512 - 8 - 4 - 4 - 8 - 8 - 8 - 8 - 8 - 4];
};
_Static_assert(sizeof(struct sdlog_header) == 512, "SD log header must occupy one sector");

static uint8_t sdlog_ring[SDLOG_RAM_BYTES];
static uint8_t sdlog_sector[512] __attribute__((aligned(16)));
static uint8_t sdlog_header_sector[512] __attribute__((aligned(16)));
static uint64_t sdlog_total_bytes;       /* current boot byte stream / RAM-ring sequence */
static uint64_t sdlog_dropped_bytes;
static uint64_t sdlog_callback_drops;
static uint64_t sdlog_boot_id;
static uint64_t sdlog_flush_sequence;
static uint64_t sdlog_flushed_bytes;     /* current session bytes durable on the card */
static uint64_t sdlog_last_io_error;
static uint32_t sdlog_worker_started;
static thread_call_t sdlog_call;
static LCK_GRP_DECLARE(sdlog_lck_grp, "redwood-sdlog");
static LCK_SPIN_DECLARE(sdlog_ring_lock, &sdlog_lck_grp);

static uint32_t
sdlog_crc32(const uint8_t *p, size_t n)
{
	uint32_t crc = 0xffffffffu;
	for (size_t i = 0; i < n; i++) {
		crc ^= p[i];
		for (unsigned b = 0; b < 8; b++) {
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
	if (bcmp(h.magic, SDLOG_MAGIC, sizeof(h.magic)) || h.version != SDLOG_VERSION ||
	    h.header_bytes != sizeof(h) || h.committed_bytes > (1ull << 60) ||
	    h.first_byte > h.committed_bytes || h.first_byte > h.committed_bytes + SDLOG_RING_BYTES) {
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

/* Caller holds sd_lock; all reads share the same controller lock as root reads. */
static bool
sdlog_read_sector_locked(uint64_t lba, uint8_t *dst)
{
	return sd_read_blocks(lba, 1, (uint32_t *)(void *)dst);
}

/* Caller holds sd_lock; RCA is assigned by sd_identify() before logger start. */
static bool
sdlog_write_sector_locked(uint64_t lba, const uint8_t *data)
{
	uint32_t status = 0, left = 128, spins = 0;
	unsigned long response = 0;
	const uint32_t *in = (const uint32_t *)(const void *)data;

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
	while (left) {
		uint32_t tx = (sdrd(MSDC_FIFOCS) >> 16) & 0xff;
		status = sdrd(MSDC_INT);
		if (status & (INT_DATTMO | INT_DATCRCERR)) {
			sdwr(MSDC_INT, status);
			return false;
		}
		if (tx < 128u) {
			sdwr(SDLOG_TXDATA, *in++);
			left--;
		} else if (++spins > 20000000u) {
			return false;
		}
	}
	if (!sd_wait_int(INT_XFER_COMPL, INT_DATTMO | INT_DATCRCERR) || !sd_wait_idle()) {
		return false;
	}
	/* A write is durable only when CMD13 says READY_FOR_DATA in TRAN state. */
	for (uint32_t retry = 0; retry < 500; retry++) {
		if (!sd_cmd(13, sd_rca << 16, CMD_RSP_R1, &response)) {
			return false;
		}
		if (((response >> 9) & 0xf) == 4 && (response & (1u << 8))) {
			return true;
		}
		delay(1000);
	}
	return false;
}

/* Called with sd_lock held. Header selects a new boot session or advances the committed tail. */
static bool
sdlog_commit_header_locked(uint64_t committed, uint64_t dropped)
{
	struct sdlog_header *h = (struct sdlog_header *)(void *)sdlog_header_sector;
	bzero(sdlog_header_sector, sizeof(sdlog_header_sector));
	bcopy(SDLOG_MAGIC, h->magic, 8);
	h->version = SDLOG_VERSION;
	h->header_bytes = sizeof(*h);
	h->boot_id = sdlog_boot_id;
	h->committed_bytes = committed;
	h->first_byte = committed > SDLOG_RING_BYTES ? committed - SDLOG_RING_BYTES : 0;
	h->dropped_bytes = dropped;
	h->flush_sequence = ++sdlog_flush_sequence;
	h->crc32 = 0;
	h->crc32 = sdlog_crc32(sdlog_header_sector, sizeof(sdlog_header_sector));
	return sdlog_write_sector_locked(SDLOG_LBA_START + (h->flush_sequence & 1u), sdlog_header_sector);
}

/* Read last header only for global sequence, then start a clean per-boot byte session. */
static void
sdlog_begin_session_locked(void)
{
	struct sdlog_header a, b;
	bool va, vb;
	bzero(&a, sizeof(a));
	bzero(&b, sizeof(b));
	va = sdlog_read_sector_locked(SDLOG_LBA_START, sdlog_header_sector) &&
	    sdlog_header_valid(sdlog_header_sector, &a);
	vb = sdlog_read_sector_locked(SDLOG_LBA_START + 1, sdlog_header_sector) &&
	    sdlog_header_valid(sdlog_header_sector, &b);
	if (va || vb) {
		sdlog_flush_sequence = (!vb || (va && a.flush_sequence >= b.flush_sequence)) ? a.flush_sequence : b.flush_sequence;
	} else {
		sdlog_flush_sequence = 0;
	}
	/* Per-boot RAM ring starts at byte zero; never index it by last boot's absolute byte count. */
	sdlog_total_bytes = 0;
	sdlog_flushed_bytes = 0;
	sdlog_dropped_bytes = 0;
	sdlog_boot_id = mach_absolute_time() ^ (uint64_t)(uintptr_t)&sdlog_ring;
	if (!sdlog_commit_header_locked(0, 0)) {
		sdlog_last_io_error++;
		return;
	}
	printf("sdlog: session %llx started, prior seq %llu (%s)
",
	    sdlog_boot_id, sdlog_flush_sequence, va || vb ? "recovered" : "blank area");
}

static void
sdlog_thread_call(__unused thread_call_param_t p0, __unused thread_call_param_t p1)
{
	uint32_t deadline;
	if (!sd_card_ready) {
		return;
	}
	lck_mtx_lock(&sd_lock);
	for (uint32_t written = 0; written < SDLOG_BATCH_SECTORS; written++) {
		uint64_t total, oldest, pos;
		uint32_t copied;
		lck_spin_lock(&sdlog_ring_lock);
		total = sdlog_total_bytes;
		oldest = total > SDLOG_RAM_BYTES ? total - SDLOG_RAM_BYTES : 0;
		pos = sdlog_flushed_bytes;
		if (pos < oldest) {
			uint64_t advance = ((oldest + 511u) & ~511ull);
			sdlog_dropped_bytes += advance - pos;
			pos = advance;
			sdlog_flushed_bytes = pos;
		}
		if (pos >= total) {
			lck_spin_unlock(&sdlog_ring_lock);
			break;
		}
		uint64_t base = pos & ~511ull;
		uint64_t upto = MIN(base + 512, total);
		/* If ring overwrite invalidated the prefix of this sector, skip to the next intact sector. */
		if (base < oldest) {
			uint64_t advance = (base + 512);
			sdlog_dropped_bytes += advance > pos ? advance - pos : 0;
			sdlog_flushed_bytes = advance;
			lck_spin_unlock(&sdlog_ring_lock);
			continue;
		}
		bzero(sdlog_sector, sizeof(sdlog_sector));
		copied = (uint32_t)(upto - base);
		for (uint32_t i = 0; i < copied; i++) {
			sdlog_sector[i] = sdlog_ring[(base + i) % SDLOG_RAM_BYTES];
		}
		lck_spin_unlock(&sdlog_ring_lock);
		uint64_t disk_sector = (base / 512) % SDLOG_RING_SECTORS;
		if (!sdlog_write_sector_locked(SDLOG_LBA_START + 2 + disk_sector, sdlog_sector)) {
			sdlog_last_io_error++;
			/* Disable rather than repeatedly competing with the root reader on a dead card. */
			sd_card_ready = false;
			break;
		}
		lck_spin_lock(&sdlog_ring_lock);
		if (sdlog_flushed_bytes < upto) {
			sdlog_flushed_bytes = upto;
		}
		uint64_t dropped = sdlog_dropped_bytes + os_atomic_load(&sdlog_callback_drops, relaxed);
		lck_spin_unlock(&sdlog_ring_lock);
		if (!sdlog_commit_header_locked(upto, dropped)) {
			sdlog_last_io_error++;
			sd_card_ready = false;
			break;
		}
	}
	lck_mtx_unlock(&sd_lock);
	clock_interval_to_deadline(SDLOG_PERIOD_MS, NSEC_PER_MSEC, &deadline);
	thread_call_enter_delayed(sdlog_call, deadline);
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
	if (sdlog_last_io_error) {
		printf("sdlog: session header write failed, logger disabled
");
		return;
	}
	sdlog_call = thread_call_allocate(sdlog_thread_call, NULL);
	if (sdlog_call == NULL) {
		return;
	}
	sdlog_worker_started = true;
	thread_call_enter(sdlog_call);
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

# Place definitions after SD root code? Keep actual location at block after all driver funcs, that's where it was.
s=s[:start]+new+s[end:]

# Emit partial-sector data commits no more often than worker tick: logic above handles any upto <= total.
# Ensure logger start happened once the card has been registered as root; this is currently after sd_identify.
# Protect worker's card-off flag from data read/write: use a distinct logger-on flag, not root's card-ready.
s=s.replace('static uint32_t sdlog_worker_started;','static uint32_t sdlog_worker_started;\nstatic bool sdlog_enabled;',1)
s=s.replace('if (!sd_card_ready) {\n\t\treturn;\n\t}\n\tlck_mtx_lock(&sd_lock);\n\tfor (uint32_t written', 'if (!sdlog_enabled) {\n\t\treturn;\n\t}\n\tlck_mtx_lock(&sd_lock);\n\tfor (uint32_t written',1)
s=s.replace('\t\t\tsd_card_ready = false;\n\t\t\tbreak;', '\t\t\tsdlog_enabled = false;\n\t\t\tbreak;',2)
s=s.replace('\tsdlog_worker_started = true;\n\tthread_call_enter(sdlog_call);','\tsdlog_worker_started = true;\n\tsdlog_enabled = true;\n\tthread_call_enter(sdlog_call);',1)
# Commit session header currently before setting enabled; write routine checks global sd_card_ready only, correct.
p.write_text(s)
print('installed per-boot session log format; logger read/write remains serialized under sd_lock')
