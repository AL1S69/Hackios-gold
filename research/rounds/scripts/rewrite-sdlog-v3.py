#!/usr/bin/env python3
"""Install a per-boot RAM-ring logger, serialized with SD root reads and recoverable by headers."""
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text()
start=s.index('/* ---------------------------------------------------------------------------------------------\n * Persistent console log to the SD card (gold).')
# The logger is the final section in this file after the earlier scripted rewrite.
new=r'''/* ---------------------------------------------------------------------------------------------
 * Persistent console log to the SD card (gold).
 *
 * The logger lives after the SD block driver so it can use that driver's configured controller,
 * RCA and state. redwood_sd_root starts it immediately after identify/register, before APFS mount
 * traffic. _cnputc itself NEVER sleeps or does SD I/O: it try-appends to a 1 MiB RAM ring only.
 * A delayed worker commits complete sectors under sd_lock, shared with sd_strategy, so root reads
 * and log writes cannot race the shared MSDC1 command/FIFO registers.
 *
 * Disk layout at LBA 0x3800000 (16 MiB, after the 24 GiB system image): sectors 0-1 are alternating
 * GOLDSD02 headers; sectors 2..32767 form an absolute-position byte ring. Each header includes
 * boot_id, session_base, committed_end, retained_start, flush sequence and CRC32. Data sectors are
 * written and the card is polled READY/TRAN before the alternate header is committed. The reader
 * selects the newest valid header and reconstructs [retained_start, committed_end) by ring offset.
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
	uint32_t version;
	uint32_t header_bytes;
	uint64_t boot_id;
	uint64_t session_base;
	uint64_t committed_end;
	uint64_t retained_start;
	uint64_t dropped_bytes;
	uint64_t flush_sequence;
	uint32_t crc32;
	uint8_t reserved[512 - 8 - 4 - 4 - 8 - 8 - 8 - 8 - 8 - 8 - 4];
};
_Static_assert(sizeof(struct sdlog_header) == 512, "SD log header must be one sector");

static uint8_t sdlog_ring[SDLOG_RAM_BYTES];
static uint8_t sdlog_sector[512] __attribute__((aligned(16)));
static uint8_t sdlog_header_sector[512] __attribute__((aligned(16)));
static uint64_t sdlog_total_bytes;       /* byte sequence within this boot; indexes RAM ring */
static uint64_t sdlog_dropped_bytes;
static uint64_t sdlog_callback_drops;
static uint64_t sdlog_boot_id;
static uint64_t sdlog_disk_base;         /* aligned absolute start of this boot's disk stream */
static uint64_t sdlog_flush_sequence;
static uint64_t sdlog_flushed_bytes;     /* current boot bytes committed on card */
static uint64_t sdlog_last_io_error;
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
	if (bcmp(header.magic, SDLOG_MAGIC, sizeof(header.magic)) != 0 ||
	    header.version != SDLOG_VERSION || header.header_bytes != sizeof(header) ||
	    header.session_base > header.committed_end ||
	    header.retained_start > header.committed_end ||
	    header.committed_end - header.retained_start > SDLOG_RING_BYTES) {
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

/* SD one-block read; caller holds sd_lock and normal root-card state is already initialized. */
static bool
sdlog_read_sector_locked(uint64_t lba, uint8_t *dst)
{
	return sd_read_blocks(lba, 1, (uint32_t *)(void *)dst);
}

/* Caller holds sd_lock; log writes share this lock with the root read strategy. */
static bool
sdlog_write_sector_locked(uint64_t lba, const uint8_t *data)
{
	uint32_t status = 0;
	uint32_t words_left = 128;
	uint32_t spins = 0;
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
		if (tx_words < 128u) {
			sdwr(SDLOG_TXDATA, *words++);
			words_left--;
		} else if (++spins > 20000000u) {
			return false;
		}
	}
	if (!sd_wait_int(INT_XFER_COMPL, INT_DATTMO | INT_DATCRCERR) || !sd_wait_idle()) {
		return false;
	}
	/* Check the card accepted/programmed this sector: RCA-addressed CMD13, READY+TRAN. */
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
sdlog_commit_header_locked(uint64_t committed_end, uint64_t dropped)
{
	struct sdlog_header *header = (struct sdlog_header *)(void *)sdlog_header_sector;
	bzero(sdlog_header_sector, sizeof(sdlog_header_sector));
	bcopy(SDLOG_MAGIC, header->magic, sizeof(header->magic));
	header->version = SDLOG_VERSION;
	header->header_bytes = sizeof(*header);
	header->boot_id = sdlog_boot_id;
	header->session_base = sdlog_disk_base;
	header->committed_end = committed_end;
	header->retained_start = committed_end > SDLOG_RING_BYTES ? committed_end - SDLOG_RING_BYTES : 0;
	if (header->retained_start < sdlog_disk_base) {
		header->retained_start = sdlog_disk_base;
	}
	header->dropped_bytes = dropped;
	header->flush_sequence = ++sdlog_flush_sequence;
	header->crc32 = 0;
	header->crc32 = sdlog_crc32(sdlog_header_sector, sizeof(sdlog_header_sector));
	return sdlog_write_sector_locked(SDLOG_LBA_START + (header->flush_sequence & 1u), sdlog_header_sector);
}

/* Start a fresh boot session at an aligned absolute byte position; preserve prior sessions in ring. */
static bool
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
		sdlog_disk_base = (last->committed_end + 511u) & ~511ull;
	} else {
		sdlog_flush_sequence = 0;
		sdlog_disk_base = 0;
	}
	sdlog_boot_id = mach_absolute_time() ^ (uint64_t)(uintptr_t)&sdlog_ring;
	sdlog_total_bytes = 0;
	sdlog_flushed_bytes = 0;
	sdlog_dropped_bytes = 0;
	return sdlog_commit_header_locked(sdlog_disk_base, 0);
}

static void
sdlog_thread_call(__unused thread_call_param_t p0, __unused thread_call_param_t p1)
{
	uint32_t deadline;
	if (!sdlog_enabled) {
		return;
	}
	lck_mtx_lock(&sd_lock);
	for (uint32_t count = 0; count < SDLOG_BATCH_SECTORS; count++) {
		uint64_t total, oldest, position;
		lck_spin_lock(&sdlog_ring_lock);
		total = sdlog_total_bytes;
		oldest = total > SDLOG_RAM_BYTES ? total - SDLOG_RAM_BYTES : 0;
		position = sdlog_flushed_bytes;
		if (position < oldest) {
			uint64_t advance = (oldest + 511u) & ~511ull;
			sdlog_dropped_bytes += advance - position;
			sdlog_flushed_bytes = position = advance;
		}
		if (position >= total) {
			lck_spin_unlock(&sdlog_ring_lock);
			break;
		}
		/* Keep partial tail in RAM; on next callback write a complete zero-padded sector. */
		uint64_t sector_base = position & ~511ull;
		uint64_t sector_end = sector_base + 512;
		if (sector_base < oldest) {
			uint64_t advance = sector_end;
			sdlog_dropped_bytes += advance > position ? advance - position : 0;
			sdlog_flushed_bytes = advance;
			lck_spin_unlock(&sdlog_ring_lock);
			continue;
		}
		bzero(sdlog_sector, sizeof(sdlog_sector));
		uint32_t copy_start = (uint32_t)(position - sector_base);
		uint32_t available = (uint32_t)MIN((uint64_t)(512 - copy_start), total - position);
		for (uint32_t i = 0; i < available; i++) {
			sdlog_sector[copy_start + i] = sdlog_ring[(position + i) % SDLOG_RAM_BYTES];
		}
		lck_spin_unlock(&sdlog_ring_lock);
		uint64_t global_sector = ((sdlog_disk_base + sector_base) / 512u) % SDLOG_RING_SECTORS;
		if (!sdlog_write_sector_locked(SDLOG_LBA_START + 2u + global_sector, sdlog_sector)) {
			sdlog_last_io_error++;
			sdlog_enabled = false;
			break;
		}
		lck_spin_lock(&sdlog_ring_lock);
		/* A partial sector is padded on disk but exact committed end stays at available bytes. */
		sdlog_flushed_bytes = position + available;
		uint64_t committed_end = sdlog_disk_base + sdlog_flushed_bytes;
		uint64_t dropped = sdlog_dropped_bytes + os_atomic_load(&sdlog_callback_drops, relaxed);
		lck_spin_unlock(&sdlog_ring_lock);
		if (!sdlog_commit_header_locked(committed_end, dropped)) {
			sdlog_last_io_error++;
			sdlog_enabled = false;
			break;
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
	if (sdlog_worker_started || !sd_card_ready || !sd_msdc) {
		return;
	}
	/* Recover the last commit and write a new session header before logger is enabled. */
	lck_mtx_lock(&sd_lock);
	bool ok = sdlog_begin_session_locked();
	lck_mtx_unlock(&sd_lock);
	if (!ok) {
		sdlog_last_io_error++;
		printf("sdlog: cannot write session header; disabled (error %llu)\n", sdlog_last_io_error);
		return;
	}
	sdlog_call = thread_call_allocate(sdlog_thread_call, NULL);
	if (sdlog_call == NULL) {
		printf("sdlog: cannot allocate flush call\n");
		return;
	}
	sdlog_worker_started = true;
	sdlog_enabled = true;
	thread_call_enter(sdlog_call);
	/* This line is deliberately after enabling: it becomes the first record in the session. */
	printf("sdlog: session %llx, async ring %u bytes, SD at LBA %#llx\n",
	    sdlog_boot_id, SDLOG_RAM_BYTES, SDLOG_LBA_START);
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

# replace logger section. It is the tail section beginning at this exact anchor
anchor='/* ---------------------------------------------------------------------------------------------\n * Persistent console log to the SD card (gold).'
start=s.index(anchor)
s=s[:start]+new

# RC: the old, misplaced logger code was appended after redwood_sd_devfs and is the file tail.
# Ensure this rewrite did not leave helper `sdlog_snapshot` duplicate; replacement erased it.
# Existing SD root code calls redwood_sdlog_init via forward declaration already present.
# Avoid duplicate declaration if source already has exactly one forward decl earlier.

p.write_text(s)
print('rewrote logger as one-session-at-a-time crash-recoverable ring; partial sectors flush; logger write errors do not disable SD root')
