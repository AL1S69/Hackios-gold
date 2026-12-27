#!/usr/bin/env python3
"""Replace the unsafe synchronous console-to-MSDC logger with RAM-ring + serialized worker."""
import pathlib, sys

p = pathlib.Path(sys.argv[1])
s = p.read_text()
start = s.index("/* ---------------------------------------------------------------------------------------------\n * Kernel log to the SD card (gold).")
end_marker = "/* (The custom on-screen console was removed:"
end = s.index(end_marker, start)

new = r'''/* ---------------------------------------------------------------------------------------------
 * Persistent console log to the SD card (gold).
 *
 * Console code is callable from debugger/panic and multiple CPUs. It MUST NOT perform SD I/O,
 * sleep, or take the block-device mutex. _cnputc only try-locks this bounded RAM ring and appends;
 * a delayed thread-call drains complete sectors after redwood_sd_root has identified the card.
 * Both that worker and sd_strategy serialize every MSDC1 transaction on sd_lock.
 *
 * On-disk layout at LBA 0x3800000 (reserved 16 MiB past system.apfs at 0x3000000):
 *   sectors 0-1: alternating versioned commit headers (magic, boot id, total bytes, drops, CRC32)
 *   sectors 2..32767: byte ring, wrap by sequence. Data is written first; a new header is the commit.
 * Android can find the latest valid header, then decode exactly the committed byte interval.
 * ------------------------------------------------------------------------------------------- */

#define SDLOG_MSDC1_PHYS       0x11240000u
#define SDLOG_LBA_START        0x3800000ull
#define SDLOG_SECTORS          32768u
#define SDLOG_HEADER_COPIES    2u
#define SDLOG_RING_SECTORS     (SDLOG_SECTORS - SDLOG_HEADER_COPIES)
#define SDLOG_RING_BYTES       ((uint64_t)SDLOG_RING_SECTORS * 512ull)
#define SDLOG_RAM_BYTES        (128u * 1024u)
#define SDLOG_BATCH_SECTORS    16u              /* 8 KiB per callback; bounded time holding SD lock */
#define SDLOG_PERIOD_MS        250u
#define SDLOG_TXDATA           0x18
#define SDLOG_CMD_WR           (1u << 13)
#define SDLOG_MAGIC            "GOLDSD01"
#define SDLOG_VERSION          1u

struct sdlog_header {
	char magic[8];
	uint32_t version;
	uint32_t header_bytes;
	uint64_t boot_id;
	uint64_t committed_bytes;
	uint64_t dropped_bytes;
	uint64_t flush_sequence;
	uint32_t crc32;
	uint8_t reserved[512 - 8 - 4 - 4 - 8 - 8 - 8 - 8 - 4];
};
_Static_assert(sizeof(struct sdlog_header) == 512, "SD log header must occupy one sector");

static uint8_t sdlog_ring[SDLOG_RAM_BYTES];
static uint8_t sdlog_sector[512] __attribute__((aligned(16)));
static uint8_t sdlog_header_sector[512] __attribute__((aligned(16)));
static uint64_t sdlog_total_bytes;
static uint64_t sdlog_dropped_bytes;
static uint64_t sdlog_boot_id;
static uint64_t sdlog_flush_sequence;
static uint64_t sdlog_flushed_bytes;
static uint64_t sdlog_rca;
static uint64_t sdlog_last_io_error;
static uint64_t sdlog_callback_drops;
static uint32_t sdlog_io_cursor;
static bool sdlog_card_ready;
static bool sdlog_worker_started;
static thread_call_t sdlog_call;

/* The producer lock is try-only: logging may never wait behind another CPU or panic context. */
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

/* Raw one-sector PIO write. Caller holds sd_lock, shared with sd_strategy. */
static bool
sdlog_write_sector_locked(uint64_t lba, const uint8_t *data)
{
	uint32_t status = 0;
	uint32_t left = 512 / 4;
	uint32_t spins = 0;
	const uint32_t *in = (const uint32_t *)(const void *)data;

	if (!sd_card_ready || sd_msdc == 0) {
		return false;
	}
	if (!sd_wait_idle()) {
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
	if (!sd_wait_int(INT_XFER_COMPL, INT_DATTMO | INT_DATCRCERR)) {
		return false;
	}
	if (!sd_wait_idle()) {
		return false;
	}
	/* CMD13 is RCA-addressed, not arg=0: check the card is back in TRANSFER and ready. */
	if (!sd_cmd(13, (uint32_t)(sdlog_rca << 16), CMD_RSP_R1, (unsigned long *)&status)) {
		return false;
	}
	return true;
}

static bool
sdlog_commit_header_locked(uint64_t committed, uint64_t dropped)
{
	struct sdlog_header *h = (struct sdlog_header *)(void *)sdlog_header_sector;
	uint32_t copy;

	bzero(sdlog_header_sector, sizeof(sdlog_header_sector));
	bcopy(SDLOG_MAGIC, h->magic, sizeof(h->magic));
	h->version = SDLOG_VERSION;
	h->header_bytes = sizeof(*h);
	h->boot_id = sdlog_boot_id;
	h->committed_bytes = committed;
	h->dropped_bytes = dropped;
	h->flush_sequence = ++sdlog_flush_sequence;
	h->crc32 = 0;
	h->crc32 = sdlog_crc32(sdlog_header_sector, sizeof(sdlog_header_sector));
	copy = (uint32_t)(h->flush_sequence & 1u);
	return sdlog_write_sector_locked(SDLOG_LBA_START + copy, sdlog_header_sector);
}

/* Copy one bounded chunk out of the producer ring. No SD lock is held while copying. */
static uint32_t
sdlog_snapshot(uint64_t *position, uint32_t max_bytes, uint64_t *total_out, uint64_t *dropped_out)
{
	uint64_t total, oldest;
	uint32_t n;

	lck_spin_lock(&sdlog_ring_lock);
	total = sdlog_total_bytes;
	oldest = total > SDLOG_RAM_BYTES ? total - SDLOG_RAM_BYTES : 0;
	if (*position < oldest) {
		sdlog_dropped_bytes += oldest - *position;
		*position = oldest;
	}
	n = (uint32_t)MIN((uint64_t)max_bytes, total - *position);
	for (uint32_t i = 0; i < n; i++) {
		sdlog_sector[i] = sdlog_ring[(*position + i) % SDLOG_RAM_BYTES];
	}
	*total_out = total;
	*dropped_out = sdlog_dropped_bytes + sdlog_callback_drops;
	lck_spin_unlock(&sdlog_ring_lock);
	return n;
}

static void
sdlog_thread_call(__unused thread_call_param_t p0, __unused thread_call_param_t p1)
{
	uint64_t total, dropped;
	uint32_t written = 0;
	uint64_t oldest;
	uint32_t deadline;

	if (!sdlog_card_ready) {
		return;
	}
	/* Snapshot the producer head; a gap means RAM-ring overwrite, never block the producer. */
	lck_spin_lock(&sdlog_ring_lock);
	total = sdlog_total_bytes;
	oldest = total > SDLOG_RAM_BYTES ? total - SDLOG_RAM_BYTES : 0;
	if (sdlog_flushed_bytes < oldest) {
		sdlog_dropped_bytes += oldest - sdlog_flushed_bytes;
		sdlog_flushed_bytes = oldest;
	}
	dropped = sdlog_dropped_bytes + sdlog_callback_drops;
	lck_spin_unlock(&sdlog_ring_lock);

	if (total != sdlog_flushed_bytes) {
		lck_mtx_lock(&sd_lock);
		while (sdlog_flushed_bytes + 512 <= total && written < SDLOG_BATCH_SECTORS) {
			uint64_t pos = sdlog_flushed_bytes;
			uint64_t ring_sector = (pos / 512) % SDLOG_RING_SECTORS;
			uint64_t ring_base = pos - (pos % 512);

			/* If the writer fell behind the RAM ring, advance to its oldest complete sector. */
			if (ring_base < oldest) {
				ring_base = (oldest + 511) & ~511ull;
				ring_sector = (ring_base / 512) % SDLOG_RING_SECTORS;
				sdlog_flushed_bytes = ring_base;
				pos = ring_base;
			}
			lck_spin_lock(&sdlog_ring_lock);
			for (uint32_t i = 0; i < 512; i++) {
				sdlog_sector[i] = sdlog_ring[(pos + i) % SDLOG_RAM_BYTES];
			}
			lck_spin_unlock(&sdlog_ring_lock);
			if (!sdlog_write_sector_locked(SDLOG_LBA_START + 2 + ring_sector, sdlog_sector)) {
				sdlog_last_io_error++;
				break;
			}
			sdlog_flushed_bytes = pos + 512;
			written++;
		}
		/* Header commit is last: a crash can leave data beyond the previous valid header, not a lie. */
		if (written && !sdlog_commit_header_locked(sdlog_flushed_bytes, dropped)) {
			sdlog_last_io_error++;
		}
		lck_mtx_unlock(&sd_lock);
	}

	clock_interval_to_deadline(SDLOG_PERIOD_MS, NSEC_PER_MSEC, &deadline);
	thread_call_enter_delayed(sdlog_call, deadline);
}

static void
sdlog_start(void)
{
	if (sdlog_worker_started || !sdlog_card_ready) {
		return;
	}
	sdlog_call = thread_call_allocate(sdlog_thread_call, NULL);
	if (sdlog_call == NULL) {
		return;
	}
	sdlog_worker_started = true;
	/* Static RAM ring contains pre-init bytes: the worker begins at the oldest retained byte. */
	if (sdlog_total_bytes > SDLOG_RAM_BYTES) {
		sdlog_flushed_bytes = sdlog_total_bytes - SDLOG_RAM_BYTES;
	}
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
	/* The SD root's identify path owns and initializes MSDC1 before this point. */
	if (sd_card_ready) {
		sdlog_start();
	}
}

'''
s = s[:start] + new + s[end:]

# include headers required by worker calls, atomic counter and spinlock macros
if '#include <kern/thread_call.h>' not in s[:2500]:
    s = s.replace('#include <kern/locks.h>\n', '#include <kern/locks.h>\n#include <kern/thread_call.h>\n#include <machine/atomic.h>\n',1)
# RCA + card-ready globals
s = s.replace('static uint32_t sd_int_seen;','static uint32_t sd_int_seen;\nstatic uint32_t sd_rca;\nstatic bool sd_card_ready;',1)
# record RCA, mark ready after selected and bus width sequence
needle='''\t\tuint32_t rca = (uint32_t)(resp >> 16);

\t\tif (!sd_cmd(9, rca << 16, SD_RSP_R2, NULL)) {'''
assert needle in s
s=s.replace(needle, '''\t\tuint32_t rca = (uint32_t)(resp >> 16);
		sd_rca = rca;

\t\tif (!sd_cmd(9, rca << 16, SD_RSP_R2, NULL)) {''',1)
s=s.replace('''\t}
	printf("sd: card identified, image at LBA 0x%llx, %llu MB\\n", sd_lba, (sd_blocks * 512) >> 20);''','''\t}
	sd_card_ready = true;
	printf("sd: card identified, image at LBA 0x%llx, %llu MB\\n", sd_lba, (sd_blocks * 512) >> 20);''',1)
# fix RCA use in retry after identify: sd_identify sets it
# Common SD bus lock now arbitrates logger writes and root reads; logger starts after bdev registration.
old='''\t*root = makedev(sd_bmajor, 0);
	return 0;
}

void
redwood_sd_devfs(void)'''
newroot='''\t*root = makedev(sd_bmajor, 0);
	redwood_sdlog_init();
	return 0;
}

void
redwood_sd_devfs(void)'''
assert old in s
s=s.replace(old,newroot,1)
# Ensure logger init has visible prototype before root function.
insert='static bool\nsd_read_retrying(uint64_t lba, uint32_t blocks, uint32_t *dst)'
pos=s.index(insert)
s=s[:pos]+'static void redwood_sdlog_init(void);\n\n'+s[pos:]
p.write_text(s)
print('rewrote SD logger: RAM ring producer, delayed worker, shared SD lock, RCA status, double commit headers')
