#!/usr/bin/env python3
"""Replace gold's unsafe inline SD writes with a RAM ring and serialized delayed writer."""
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text()
start=s.index('/* ---------------------------------------------------------------------------------------------\n * Kernel log to the SD card (gold).')
end=s.index('/* (The custom on-screen console was removed:', start)
new=r'''/* ---------------------------------------------------------------------------------------------
 * Persistent console log to the SD card (gold).
 *
 * _cnputc is a low-level console hook and can run on multiple CPUs, in debugger or panic context.
 * It only try-locks a RAM ring and never performs storage IO or sleeps. A delayed worker is started
 * only after redwood_sd_root has initialized MSDC1. The worker serializes all SD reads/writes with
 * sd_strategy's sd_lock, writes data sectors first, then alternates two CRC-protected commit headers.
 *
 * Disk layout: LBA 0x3800000, outside system.apfs (at 0x3000000). Sectors 0-1 are alternating
 * headers; sectors 2..32767 are a byte ring. A reader validates both headers and uses the newer
 * valid sequence. Bytes are committed only after data write and card-ready check have completed.
 * ------------------------------------------------------------------------------------------- */

#define SDLOG_LBA_START        0x3800000ull
#define SDLOG_SECTORS          32768u
#define SDLOG_RING_SECTORS     (SDLOG_SECTORS - 2u)
#define SDLOG_RING_BYTES       ((uint64_t)SDLOG_RING_SECTORS * 512ull)
#define SDLOG_RAM_BYTES        (1u << 20)       /* enough to retain early boot even if card flush lags */
#define SDLOG_BATCH_SECTORS    16u              /* bounded: 8 KiB per callback under sd_lock */
#define SDLOG_PERIOD_MS        250u
#define SDLOG_TXDATA           0x18
#define SDLOG_CMD_WR           (1u << 13)
#define SDLOG_MAGIC            "GOLDSD02"
#define SDLOG_VERSION          2u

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
static uint64_t sdlog_callback_drops;
static bool sdlog_card_ready;
static bool sdlog_worker_started;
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
	if (bcmp(h.magic, SDLOG_MAGIC, 8) || h.version != SDLOG_VERSION || h.header_bytes != sizeof(h)) {
		return false;
	}
	crc = h.crc32;
	h.crc32 = 0;
	if (sdlog_crc32((const uint8_t *)&h, sizeof(h)) != crc) {
		return false;
	}
	if (h.committed_bytes % 512 != 0 || h.committed_bytes > (1ull << 60)) {
		return false;
	}
	*out = h;
	return true;
}

/* Caller holds sd_lock. Header recovery runs only after the SD root has initialized the card. */
static bool
sdlog_read_sector_locked(uint64_t lba, uint8_t *dst)
{
	uint32_t status = 0;
	if (!sd_wait_idle()) {
		return false;
	}
	sdwr(MSDC_CFG, sdrd(MSDC_CFG) | MSDC_CFG_PIO);
	sdwr(MSDC_FIFOCS, sdrd(MSDC_FIFOCS) | MSDC_FIFOCS_CLR);
	sdwr(MSDC_INT, sdrd(MSDC_INT));
	sd_int_seen = 0;
	sdwr(SDC_BLK_NUM, 1);
	sdwr(SDC_ARG, (uint32_t)lba);
	sdwr(SDC_CMD, 17 | CMD_RSP_R1 | CMD_DTYPE_SINGLE | CMD_BLKLEN(512));
	if (!sd_wait_int(INT_CMDRDY, INT_CMDTMO | INT_RSPCRCERR)) {
		return false;
	}
	for (uint32_t left = 128, spin = 0; left;) {
		uint32_t fifo = sdrd(MSDC_FIFOCS) & 0xff;
		if (fifo < 4) {
			status = sdrd(MSDC_INT);
			if (status & (INT_DATTMO | INT_DATCRCERR)) {
				sdwr(MSDC_INT, status);
				return false;
			}
			if (++spin > 20000000u) {
				return false;
			}
			continue;
		}
		uint32_t words = MIN(fifo / 4, left);
		uint32_t *out = (uint32_t *)(void *)dst;
		while (words--) {
			*out++ = sdrd(MSDC_RXDATA);
			left--;
		}
	}
	if (!sd_wait_int(INT_XFER_COMPL, INT_DATTMO | INT_DATCRCERR) || !sd_wait_idle()) {
		return false;
	}
	return true;
}

static bool
sdlog_write_sector_locked(uint64_t lba, const uint8_t *data)
{
	uint32_t status = 0, left = 128, spins = 0;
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
	/* CMD13 must name the assigned RCA, and card must be ready in TRAN state. */
	unsigned long response = 0;
	if (!sd_cmd(13, sd_rca << 16, CMD_RSP_R1, &response)) {
		return false;
	}
	return ((response >> 9) & 0xf) == 4 && (response & (1u << 8));
}

/* Read both commit sectors; retain the valid highest-sequence header. */
static void
sdlog_recover_locked(void)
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
		const struct sdlog_header *h = (!vb || (va && a.flush_sequence >= b.flush_sequence)) ? &a : &b;
		sdlog_flush_sequence = h->flush_sequence;
		sdlog_total_bytes = h->committed_bytes;
		sdlog_flushed_bytes = h->committed_bytes;
		/* The ring is a byte stream across boots; start new records at the committed position. */
	}
	sdlog_boot_id = mach_absolute_time() ^ (uint64_t)(uintptr_t)&sdlog_ring;
}

static void
sdlog_thread_call(__unused thread_call_param_t p0, __unused thread_call_param_t p1)
{
	uint64_t total, oldest;
	uint32_t written = 0;
	uint32_t deadline;
	if (!sdlog_card_ready) {
		return;
	}
	lck_spin_lock(&sdlog_ring_lock);
	total = sdlog_total_bytes;
	oldest = total > SDLOG_RAM_BYTES ? total - SDLOG_RAM_BYTES : 0;
	if (sdlog_flushed_bytes < oldest) {
		sdlog_dropped_bytes += oldest - sdlog_flushed_bytes;
		sdlog_flushed_bytes = (oldest + 511) & ~511ull;
	}
	lck_spin_unlock(&sdlog_ring_lock);

	if (total >= sdlog_flushed_bytes + 512) {
		lck_mtx_lock(&sd_lock);
		while (sdlog_flushed_bytes + 512 <= total && written < SDLOG_BATCH_SECTORS) {
			uint64_t pos = sdlog_flushed_bytes;
			uint64_t ring_sector = (pos / 512) % SDLOG_RING_SECTORS;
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
		if (written) {
			struct sdlog_header *h = (struct sdlog_header *)(void *)sdlog_header_sector;
			bzero(sdlog_header_sector, sizeof(sdlog_header_sector));
			bcopy(SDLOG_MAGIC, h->magic, 8);
			h->version = SDLOG_VERSION;
			h->header_bytes = sizeof(*h);
			h->boot_id = sdlog_boot_id;
			h->committed_bytes = sdlog_flushed_bytes;
			lck_spin_lock(&sdlog_ring_lock);
			h->dropped_bytes = sdlog_dropped_bytes + sdlog_callback_drops;
			lck_spin_unlock(&sdlog_ring_lock);
			h->flush_sequence = ++sdlog_flush_sequence;
			h->crc32 = 0;
			h->crc32 = sdlog_crc32(sdlog_header_sector, sizeof(sdlog_header_sector));
			if (!sdlog_write_sector_locked(SDLOG_LBA_START + (h->flush_sequence & 1), sdlog_header_sector)) {
				sdlog_last_io_error++;
			}
		}
		lck_mtx_unlock(&sd_lock);
	}
	clock_interval_to_deadline(SDLOG_PERIOD_MS, NSEC_PER_MSEC, &deadline);
	thread_call_enter_delayed(sdlog_call, deadline);
}

static void
sdlog_start(void)
{
	uint32_t deadline;
	thread_t t;
	if (sdlog_worker_started || !sd_card_ready || !sd_msdc) {
		return;
	}
	lck_mtx_lock(&sd_lock);
	sdlog_recover_locked();
	lck_mtx_unlock(&sd_lock);
	sdlog_call = thread_call_allocate(sdlog_thread_call, NULL);
	if (!sdlog_call) {
		return;
	}
	sdlog_worker_started = true;
	if (kernel_thread_start((thread_continue_t)sdlog_thread_call, NULL, &t) == KERN_SUCCESS) {
		thread_deallocate(t);
	} else {
		clock_interval_to_deadline(SDLOG_PERIOD_MS, NSEC_PER_MSEC, &deadline);
		thread_call_enter_delayed(sdlog_call, deadline);
	}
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
	/* Called only after redwood_sd_root has identified/selected the card. */
	sdlog_start();
}

'''
s = s[:start] + new + s[end:]

# imports required by RAM ring atomics, spin lock, delayed worker
pre=s[:s.index('#define MSDC0_PHYS')]
if '#include <machine/atomic.h>' not in pre:
    s=s.replace('#include <kern/locks.h>\n','#include <kern/locks.h>\n#include <kern/thread_call.h>\n#include <machine/atomic.h>\n',1)
# shared global lock must be defined before SD logger; remove prior definition near SD device globals
oldlock='static LCK_GRP_DECLARE(sd_lck_grp, "redwood-sd");\nstatic LCK_MTX_DECLARE(sd_lock, &sd_lck_grp);\n'
assert s.count(oldlock)==1, f'sd lock count {s.count(oldlock)}'
s=s.replace(oldlock,'',1)
insert=s.index('static vm_offset_t sd_msdc;')
s=s[:insert]+'static LCK_GRP_DECLARE(sd_lck_grp, "redwood-sd");\nstatic LCK_MTX_DECLARE(sd_lock, &sd_lck_grp);\n'+s[insert:]
# RCA and card ready state
s=s.replace('static uint32_t sd_int_seen;','static uint32_t sd_int_seen;\nstatic uint32_t sd_rca;\nstatic bool sd_card_ready;',1)
needle='\t\tuint32_t rca = (uint32_t)(resp >> 16);\n'
assert needle in s
s=s.replace(needle,needle+'\t\tsd_rca = rca;\n',1)
# mark ready once selected and width command attempted; put immediately before identified print
needle2='\tprintf("sd: card identified, image at LBA 0x%llx, %llu MB\\n", sd_lba, (sd_blocks * 512) >> 20);'
assert needle2 in s
s=s.replace(needle2,'\tsd_card_ready = true;\n'+needle2,1)
# root init calls log start before root-device completion message, but after card ready and bdev install
needle3='\t*root = makedev(sd_bmajor, 0);\n\treturn 0;\n}\n\nvoid\nredwood_sd_devfs(void)'
assert needle3 in s
s=s.replace(needle3,'\t*root = makedev(sd_bmajor, 0);\n\tredwood_sdlog_init();\n\treturn 0;\n}\n\nvoid\nredwood_sd_devfs(void)',1)
# forward declaration since redwood_sd_root appears later
needle4='static bool\nsd_read_retrying(uint64_t lba, uint32_t blocks, uint32_t *dst)'
assert needle4 in s
s=s.replace(needle4,'static void redwood_sdlog_init(void);\n\n'+needle4,1)
p.write_text(s)
print('rewrote logger, moved shared lock before it, added RCA/card-ready handoff')
