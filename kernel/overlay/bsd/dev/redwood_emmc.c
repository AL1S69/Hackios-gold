/*
 * The X6826B's eMMC as a block device: the "xnusys" partition, where the system image lives, read
 * when the kernel asks for it rather than held in memory. Boot-arg emmc_root=1 makes it the root
 * (iokit/bsddev/IOKitBSDInit.cpp asks redwood_emmc_root for it); /dev/emmc0 and /dev/remmc0 are its
 * nodes once devfs is up.
 *
 * Until now the loader read the whole image -- 2.4 GB of it -- into DRAM as the RAM disk md0,
 * in the 4 GB the kernel has: 2.5 GB wired before the first program ran, the rest too little for
 * iOS with its wallpaper (run 320: 10-26 MB free, the system "unhealthy", jetsam at work), and
 * three and a half minutes of every boot spent reading it (11 MB/s).
 *
 * Nothing is set up here: LK has powered the card, set its bus up and left it in the transfer
 * state, and mtkloader has read the GPT through it the same way (mtkloader/msdc.h) -- MSDC0 in PIO
 * mode, plain block reads (CMD17, or CMD18 then CMD12). Registers as Linux's
 * drivers/mmc/host/mtk-sd.c has them.
 *
 * Read only, by construction: the strategy routine refuses writes and opening for writing is
 * refused. One request at a time, under a mutex, in pieces of EMMC_MAX_BLOCKS.
 */
#include <kern/clock.h>
#include <kern/kalloc.h>
#include <kern/locks.h>
#include <kern/thread_call.h>
#include <machine/atomic.h>
#include <libkern/libkern.h>
#include <mach/mach_types.h>
#include <miscfs/devfs/devfs.h>
#include <pexpert/pexpert.h>
#include <sys/buf.h>
#include <sys/conf.h>
#include <sys/disk.h>
#include <sys/errno.h>
#include <sys/fcntl.h>
#include <sys/redwood_emmc.h>
#include <sys/sysctl.h>
#include <sys/systm.h>

extern vm_offset_t ml_io_map(vm_offset_t phys_addr, vm_size_t size);

#define MSDC0_PHYS       0x11230000u
#define EMMC_PART        "xnusys"
#define EMMC_MAX_BLOCKS  256                /* 128 KB a command */

#define MSDC_CFG         0x00
#define MSDC_CFG_PIO     (1u << 3)
#define MSDC_INT         0x0c
#define MSDC_FIFOCS      0x14
#define MSDC_FIFOCS_CLR  (1u << 31)
#define MSDC_RXDATA      0x1c
#define SDC_CMD          0x34
#define SDC_ARG          0x38
#define SDC_STS          0x3c
#define SDC_STS_BUSY     3u                 /* SDCBUSY, CMDBUSY */
#define SDC_BLK_NUM      0x50

#define INT_CMDRDY       (1u << 8)
#define INT_CMDTMO       (1u << 9)
#define INT_RSPCRCERR    (1u << 10)
#define INT_XFER_COMPL   (1u << 12)
#define INT_DATTMO       (1u << 14)
#define INT_DATCRCERR    (1u << 15)

#define CMD_RSP_R1       (1u << 7)
#define CMD_RSP_R1B      (6u << 7)
#define CMD_DTYPE_SINGLE (1u << 11)
#define CMD_DTYPE_MULTI  (2u << 11)
#define CMD_STOP         (1u << 14)
#define CMD_BLKLEN(n)    (((n) & 0xfffu) << 16)

static vm_offset_t msdc;
static uint64_t emmc_lba, emmc_blocks;      /* the partition: its first block, and the image's length in blocks */
static int emmc_bmajor = -1, emmc_cmajor = -1;
static uint32_t emmc_int_seen;              /* MSDC_INT bits read (reading clears them) but not yet used */
static const char *emmc_failed;
static uint32_t emmc_failed_status;
static uint64_t emmc_reads, emmc_read_blocks, emmc_errors;
static LCK_GRP_DECLARE(emmc_lck_grp, "redwood-emmc");
static LCK_MTX_DECLARE(emmc_lock, &emmc_lck_grp);

static inline uint32_t
rd(uint32_t reg)
{
	return *(volatile uint32_t *)(msdc + reg);
}

static inline void
wr(uint32_t reg, uint32_t value)
{
	*(volatile uint32_t *)(msdc + reg) = value;
}

static bool
fail(const char *what, uint32_t status)
{
	emmc_failed = what;
	emmc_failed_status = status;
	return false;
}

/* (spins are counted in register reads, as the loader does: about a microsecond each, give or take) */
static bool
wait_idle(void)
{
	for (uint32_t i = 0; i < 2000000; i++) {
		if (!(rd(SDC_STS) & SDC_STS_BUSY)) {
			return true;
		}
	}
	return fail("controller busy", rd(SDC_STS));
}

static bool
wait_int(uint32_t want, uint32_t bad, const char *what)
{
	for (uint32_t i = 0; i < 20000000; i++) {
		uint32_t status = rd(MSDC_INT);

		if (status) {
			wr(MSDC_INT, status);
			emmc_int_seen |= status;
		}
		if (emmc_int_seen & bad) {
			status = emmc_int_seen;
			emmc_int_seen = 0;
			return fail(what, status);
		}
		if (emmc_int_seen & want) {
			emmc_int_seen &= ~want;
			return true;
		}
	}
	return fail(what, emmc_int_seen);
}

static void
pio_mode(void)
{
	wr(MSDC_CFG, rd(MSDC_CFG) | MSDC_CFG_PIO);
	wr(MSDC_INT, rd(MSDC_INT));
	emmc_int_seen = 0;
	wr(MSDC_FIFOCS, rd(MSDC_FIFOCS) | MSDC_FIFOCS_CLR);
	for (uint32_t i = 0; i < 100000 && (rd(MSDC_FIFOCS) & MSDC_FIFOCS_CLR); i++) {
	}
}

static bool
stop(void)
{
	wr(SDC_ARG, 0);
	wr(SDC_CMD, 12 | CMD_RSP_R1B | CMD_STOP);
	return wait_int(INT_CMDRDY, INT_CMDTMO | INT_RSPCRCERR, "stop") && wait_idle();
}

/* blocks of 512 bytes from the card's block lba into dst (4-aligned) */
static bool
read_blocks(uint64_t lba, uint32_t blocks, uint32_t *dst)
{
	if (!wait_idle()) {
		return false;
	}
	pio_mode();
	wr(SDC_BLK_NUM, blocks);
	wr(SDC_ARG, (uint32_t)lba);                 /* high capacity: the unit is a block */
	wr(SDC_CMD, (blocks == 1 ? 17 : 18) | CMD_RSP_R1 | (blocks == 1 ? CMD_DTYPE_SINGLE : CMD_DTYPE_MULTI) | CMD_BLKLEN(512));
	if (!wait_int(INT_CMDRDY, INT_CMDTMO | INT_RSPCRCERR, "command")) {
		return false;
	}
	for (uint32_t left = blocks * 512 / 4; left;) {
		uint32_t fifo = rd(MSDC_FIFOCS) & 0xff, spin = 0, words;

		while (fifo < 4) {
			uint32_t status = rd(MSDC_INT);

			if (status & (INT_DATTMO | INT_DATCRCERR)) {
				wr(MSDC_INT, status);
				if (blocks > 1) {
					(void)stop();
				}
				return fail("data", status);
			}
			if (++spin > 20000000) {
				return fail("data stalled", rd(MSDC_FIFOCS));
			}
			fifo = rd(MSDC_FIFOCS) & 0xff;
		}
		words = fifo / 4 < left ? fifo / 4 : left;
		for (uint32_t i = 0; i < words; i++) {
			*dst++ = rd(MSDC_RXDATA);
		}
		left -= words;
	}
	if (!wait_int(INT_XFER_COMPL, INT_DATTMO | INT_DATCRCERR, "transfer end")) {
		return false;
	}
	return blocks == 1 || stop();
}

/* the same, tried again once after a failure (the controller cleared and the card told to stop) */
static bool
read_retrying(uint64_t lba, uint32_t blocks, uint32_t *dst)
{
	if (read_blocks(lba, blocks, dst)) {
		return true;
	}
	emmc_errors++;
	printf("emmc: reading %u blocks at %llu: %s (%#x); trying again\n", blocks, lba, emmc_failed, emmc_failed_status);
	pio_mode();
	(void)stop();
	return read_blocks(lba, blocks, dst);
}

/* ---- the partition ---- */

static uint32_t sector[128] __attribute__((aligned(16)));
static uint32_t entries[128 * 128 / 4] __attribute__((aligned(16)));

static bool
find_partition(void)
{
	const uint8_t *s = (const uint8_t *)sector;
	uint64_t entries_lba, at;
	uint32_t count, size;

	if (!read_retrying(1, 1, sector) || memcmp(s, "EFI PART", 8) != 0) {
		printf("emmc: no GPT (%s)\n", emmc_failed ? emmc_failed : "no signature");
		return false;
	}
	memcpy(&entries_lba, s + 72, 8);
	memcpy(&count, s + 80, 4);
	memcpy(&size, s + 84, 4);
	if (count > 128 || size != 128 || !read_retrying(entries_lba, count * size / 512, entries)) {
		printf("emmc: the GPT's entries: %u of %u bytes\n", count, size);
		return false;
	}
	for (uint32_t i = 0; i < count; i++) {
		const uint8_t *e = (const uint8_t *)entries + i * size;
		size_t k;
		uint64_t first, last;

		for (k = 0; EMMC_PART[k] && e[56 + 2 * k] == (uint8_t)EMMC_PART[k] && e[57 + 2 * k] == 0; k++) {
		}
		if (EMMC_PART[k] != 0 || e[56 + 2 * k] != 0 || e[57 + 2 * k] != 0) {
			continue;
		}
		memcpy(&first, e + 32, 8);
		memcpy(&last, e + 40, 8);
		if (first == 0 || last < first) {
			return false;
		}
		emmc_lba = first;
		emmc_blocks = last - first + 1;
		break;
	}
	if (emmc_lba == 0) {
		printf("emmc: no " EMMC_PART " partition\n");
		return false;
	}
	/* as long as its APFS containers, back to back, as the loader measured it for md0 */
	for (at = 0; at < emmc_blocks * 512;) {
		uint32_t bs;
		uint64_t n;

		if (!read_retrying(emmc_lba + at / 512, 1, sector) || sector[8] != 0x4253584eu) {   /* "NXSB" */
			break;
		}
		bs = sector[9];
		memcpy(&n, s + 40, 8);
		if (bs < 512 || bs > 65536 || n == 0 || n * bs > emmc_blocks * 512 - at) {
			break;
		}
		at += n * bs;
	}
	if (at == 0) {
		printf("emmc: no APFS container in " EMMC_PART " (tools/system-flash.sh writes it)\n");
		return false;
	}
	printf("emmc: " EMMC_PART " at block %llu, %llu MB of %llu MB in its APFS containers\n", emmc_lba, at >> 20,
	    (emmc_blocks * 512) >> 20);
	emmc_blocks = at / 512;
	return true;
}

/* ---- the devices ---- */

static int
emmc_open(__unused dev_t dev, int flags, __unused int devtype, __unused proc_t p)
{
	return (flags & FWRITE) ? EROFS : 0;
}

static int
emmc_close(__unused dev_t dev, __unused int flags, __unused int devtype, __unused proc_t p)
{
	return 0;
}

static void
emmc_strategy(buf_t bp)
{
	uint64_t block = (uint64_t)buf_blkno(bp);
	uint32_t count = buf_count(bp), done = 0;
	uint8_t *data = (uint8_t *)buf_dataptr(bp);
	int error = 0;

	if (!(buf_flags(bp) & B_READ)) {
		error = EROFS;                      /* this device never writes */
		goto out;
	}
	if (block >= emmc_blocks) {
		buf_setresid(bp, count);
		error = block == emmc_blocks ? 0 : EINVAL;
		goto out;
	}
	if (count > (emmc_blocks - block) * 512) {
		count = (uint32_t)((emmc_blocks - block) * 512);
	}
	lck_mtx_lock(&emmc_lock);
	while (done < count && error == 0) {
		uint32_t blocks = (count - done) / 512;

		if (blocks == 0 || ((uintptr_t)(data + done) & 3)) {
			/* a part block, or a buffer not 4-aligned: one block at a time through the sector buffer */
			uint32_t n = count - done < 512 ? count - done : 512;

			if (!read_retrying(emmc_lba + block + done / 512, 1, sector)) {
				error = EIO;
				break;
			}
			memcpy(data + done, sector, n);
			done += n;
			continue;
		}
		if (blocks > EMMC_MAX_BLOCKS) {
			blocks = EMMC_MAX_BLOCKS;
		}
		if (!read_retrying(emmc_lba + block + done / 512, blocks, (uint32_t *)(void *)(data + done))) {
			error = EIO;
			break;
		}
		emmc_reads++;
		emmc_read_blocks += blocks;
		done += blocks * 512;
	}
	lck_mtx_unlock(&emmc_lock);
	buf_setresid(bp, buf_count(bp) - done);
	if (error) {
		printf("emmc: block %llu, %u bytes: %s (%#x)\n", block, count, emmc_failed, emmc_failed_status);
	}
out:
	if (error) {
		buf_seterror(bp, error);
	}
	buf_biodone(bp);
}

static int
emmc_ioctl(__unused dev_t dev, u_long cmd, caddr_t data, __unused int fflag, __unused proc_t p)
{
	switch (cmd) {
	case DKIOCGETBLOCKSIZE:
		*(uint32_t *)data = 512;
		return 0;
	case DKIOCSETBLOCKSIZE:
		/* (spec_open sets 512 and back again, and takes a refusal for a broken device) */
		return *(uint32_t *)data == 512 ? 0 : EINVAL;
	case DKIOCGETBLOCKCOUNT:
		*(uint64_t *)data = emmc_blocks;
		return 0;
	case DKIOCISWRITABLE:
		*(uint32_t *)data = 0;
		return 0;
	case DKIOCGETMAXBLOCKCOUNTREAD:
		*(uint64_t *)data = EMMC_MAX_BLOCKS;
		return 0;
	default:
		return ENOTTY;
	}
}

static int
emmc_size(__unused dev_t dev)
{
	return 512;
}

static int
emmc_read(dev_t dev, struct uio *uio, __unused int ioflag)
{
	return physio(emmc_strategy, NULL, dev, B_READ, (u_int (*)(buf_t))emmc_size, uio, 512);
}

static const struct bdevsw emmc_bdevsw = {
	.d_open     = emmc_open,
	.d_close    = emmc_close,
	.d_strategy = emmc_strategy,
	.d_ioctl    = emmc_ioctl,
	.d_dump     = eno_dump,
	.d_psize    = emmc_size,
	.d_type     = D_DISK,
};

static const struct cdevsw emmc_cdevsw = {
	.d_open       = emmc_open,
	.d_close      = emmc_close,
	.d_read       = emmc_read,
	.d_write      = eno_rdwrt,
	.d_ioctl      = emmc_ioctl,
	.d_stop       = eno_stop,
	.d_reset      = eno_reset,
	.d_ttys       = NULL,
	.d_select     = eno_select,
	.d_mmap       = eno_mmap,
	.d_strategy   = eno_strat,
	.d_reserved_1 = eno_getc,
	.d_reserved_2 = eno_putc,
	.d_type       = D_DISK,
};

int
redwood_emmc_root(dev_t *root)
{
	uint64_t t0 = mach_absolute_time(), ns;
	uint32_t *probe;

	if (emmc_bmajor >= 0) {
		*root = makedev(emmc_bmajor, 0);
		return 0;
	}
	msdc = ml_io_map(MSDC0_PHYS, 0x1000);
	if (!find_partition()) {
		return ENXIO;
	}
	/* how fast: the first 4 MB, which the root's mount reads anyway */
	probe = kalloc_data(EMMC_MAX_BLOCKS * 512, Z_WAITOK);
	if (probe != NULL) {
		for (uint32_t at = 0; at < 4 * 2048 && at + EMMC_MAX_BLOCKS <= emmc_blocks; at += EMMC_MAX_BLOCKS) {
			if (!read_retrying(emmc_lba + at, EMMC_MAX_BLOCKS, probe)) {
				break;
			}
		}
		absolutetime_to_nanoseconds(mach_absolute_time() - t0, &ns);
		printf("emmc: 4 MB in %llu ms\n", ns / 1000000);
		kfree_data(probe, EMMC_MAX_BLOCKS * 512);
	}
	emmc_bmajor = bdevsw_add(-1, &emmc_bdevsw);
	if (emmc_bmajor < 0 || (emmc_cmajor = cdevsw_add_with_bdev(-1, &emmc_cdevsw, emmc_bmajor)) < 0) {
		printf("emmc: no room among the devices (%d, %d)\n", emmc_bmajor, emmc_cmajor);
		return ENXIO;
	}
	*root = makedev(emmc_bmajor, 0);
	return 0;
}


void
redwood_emmc_devfs(void)
{
	redwood_sd_devfs();
	if (emmc_bmajor < 0 || emmc_cmajor < 0) {
		return;
	}
	if (devfs_make_node(makedev(emmc_bmajor, 0), DEVFS_BLOCK, UID_ROOT, GID_OPERATOR, 0640, "emmc0") == NULL ||
	    devfs_make_node(makedev(emmc_cmajor, 0), DEVFS_CHAR, UID_ROOT, GID_OPERATOR, 0640, "remmc0") == NULL) {
		printf("emmc: no /dev nodes\n");
	}
}

/* sysctl kern.redwood.emmc: how much it has read, and its errors */
static int
emmc_sysctl SYSCTL_HANDLER_ARGS
{
#pragma unused(oidp, arg1, arg2)
	char line[160];

	snprintf(line, sizeof(line), "emmc: %llu reads, %llu MB, %llu errors%s%s", emmc_reads, emmc_read_blocks >> 11,
	    emmc_errors, emmc_failed ? "; last: " : "", emmc_failed ? emmc_failed : "");
	return SYSCTL_OUT(req, line, strlen(line) + 1);
}

SYSCTL_DECL(_kern_redwood);
SYSCTL_PROC(_kern_redwood, OID_AUTO, emmc, CTLTYPE_STRING | CTLFLAG_RD | CTLFLAG_LOCKED, NULL, 0, emmc_sysctl, "A",
    "the eMMC's reads so far");


/* (The custom on-screen console was removed: this port follows the reference repo here, which
 * uses XNU's own video console through boot_args->Video and then the GPU path, rather than a
 * driver of its own. See DISPLAY-AND-SDLOG.md.) */


/* ---------------------------------------------------------------------------------------------
 * An on-screen text console of our own.
 *
 * XNU's video console lets go of the framebuffer when the boot hands it over (kPEReleaseScreen),
 * and gold has no iOS display driver behind it yet, so the panel would show nothing. This keeps
 * drawing into the same framebuffer the loader set up (1080x2400, 4352-byte rows, 32 bpp at
 * 0x73c10000, the Boot_Video the loader passes on).
 *
 * It is mapped the way osfmk/console/video_console.c maps that very buffer -- ml_io_map_unmappable
 * with VM_WIMG_WCOMB. ml_io_map() is not usable here: it kmem_allocs a buffer of the mapping's
 * size, which fails (KERN_RESOURCE_SHORTAGE) for a 10 MB framebuffer.
 * ------------------------------------------------------------------------------------------- */

#include "redwood_font8x16.h"

#define FBCON_PHYS      0x73c10000
#define FBCON_SIZE      (4352u * 2400u)
#define FBCON_STRIDE    4352u
#define FBCON_WIDTH     1080u
#define FBCON_HEIGHT    2400u
#define FBCON_CW        8u
#define FBCON_CH        16u
#define FBCON_WIMG      0x6u            /* VM_WIMG_WCOMB: VM_MEM_NOT_CACHEABLE | VM_MEM_COHERENT */

extern vm_offset_t ml_io_map_unmappable(vm_offset_t phys_addr, vm_size_t size, unsigned int flags);

static volatile uint32_t *fbcon_fb;
static uint32_t fbcon_cols, fbcon_rows;
static uint32_t fbcon_x, fbcon_y;
static int fbcon_ready;
static uint32_t fbcon_scrolls;      /* how many times the screen has scrolled */
#define FBCON_MAX_SCROLLS 500u      /* then stop: launchd logs for ever */

static void
fbcon_pixel(uint32_t x, uint32_t y, uint32_t color)
{
	if (x < FBCON_WIDTH && y < FBCON_HEIGHT) {
		fbcon_fb[(y * (FBCON_STRIDE / 4)) + x] = color;
	}
}

static void
fbcon_fill_row(uint32_t y, uint32_t color)
{
	for (uint32_t x = 0; x < FBCON_WIDTH; x++) {
		fbcon_pixel(x, y, color);
	}
}

static void
fbcon_clear_rows(uint32_t row, uint32_t count)
{
	for (uint32_t y = row * FBCON_CH; y < (row + count) * FBCON_CH && y < FBCON_HEIGHT; y++) {
		fbcon_fill_row(y, 0xff000000u);
	}
}

static void
fbcon_scroll(void)
{
	if (++fbcon_scrolls > FBCON_MAX_SCROLLS) {
		/* the boot is done being interesting to look at, and userland never stops logging:
		 * leave the last screenful up instead of scrolling it away for ever */
		fbcon_ready = 0;
		return;
	}
	for (uint32_t y = 0; y < FBCON_HEIGHT - FBCON_CH; y++) {
		for (uint32_t x = 0; x < FBCON_WIDTH; x++) {
			fbcon_pixel(x, y, fbcon_fb[((y + FBCON_CH) * (FBCON_STRIDE / 4)) + x]);
		}
	}
	fbcon_clear_rows(fbcon_rows - 1, 1);
}

static void
fbcon_newline(void)
{
	fbcon_x = 0;
	if (++fbcon_y >= fbcon_rows) {
		fbcon_y = fbcon_rows - 1;
		fbcon_scroll();
	}
}

static void
fbcon_draw(uint8_t c)
{
	/* the table covers ASCII 0x20..0x7e as [95][16] */
	const uint8_t *glyph = (const uint8_t *)font8x16 + (uint32_t)(c - 0x20) * 16u;

	for (uint32_t row = 0; row < FBCON_CH; row++) {
		uint8_t bits = glyph[row];

		for (uint32_t col = 0; col < FBCON_CW; col++) {
			uint32_t on = (bits >> (7 - col)) & 1u;

			fbcon_pixel(fbcon_x * FBCON_CW + col, fbcon_y * FBCON_CH + row,
			    on ? 0xffffffffu : 0xff000000u);
		}
	}
}

void
redwood_fbcon_putc(char c)
{
	if (!fbcon_ready) {
		return;
	}
	if (c == '\n') {
		fbcon_newline();
		return;
	}
	if (c == '\r') {
		fbcon_x = 0;
		return;
	}
	if (c < 0x20 || c > 0x7e) {
		c = '?';
	}
	fbcon_draw((uint8_t)c);
	if (++fbcon_x >= fbcon_cols) {
		fbcon_newline();
	}
}

void
redwood_fbcon_init(void)
{
	if (fbcon_ready) {
		return;
	}
	/* v_display = 1 is iBoot's graphics mode: the framebuffer belongs to iOS then (this is how
	 * the reference port lets SpringBoard draw), so draw nothing and stay out of the way. */
	if (PE_state.video.v_display == 1) {
		printf("fbcon: graphics mode (v_display=1), the screen is left to iOS\n");
		return;
	}
	fbcon_fb = (volatile uint32_t *)ml_io_map_unmappable(FBCON_PHYS,
	    round_page_64(FBCON_SIZE), FBCON_WIMG);
	if (fbcon_fb == NULL) {
		printf("fbcon: cannot map the framebuffer, on-screen text stays off\n");
		return;
	}
	fbcon_cols = FBCON_WIDTH / FBCON_CW;
	fbcon_rows = FBCON_HEIGHT / FBCON_CH;
	fbcon_x = 0;
	fbcon_y = 0;
	fbcon_ready = 1;
	fbcon_clear_rows(0, fbcon_rows);
}


/* ---------------------------------------------------------------------------------------------
 * The SD card as a block device (gold).
 *
 * The iOS system image sits at LBA 0x3000000 of the card (written there from Android) and XNU, not
 * the loader, reads it: the loader only powers the slot's rails and muxes the pads. Mounting APFS
 * straight from the card removes the 2.35 GiB copy into DRAM, which cost minutes per boot and a
 * third of the RAM. Same shape as the eMMC path above.
 * ------------------------------------------------------------------------------------------- */

#define SD_MSDC_PHYS        0x11240000u
#define SD_IMAGE_LBA        0x3000000ull
#define SD_IMAGE_BYTES      2527547392ull
#define SD_MAX_BLOCKS       256u

#define SD_CFG_CKPDN        (1u << 1)
#define SD_CFG_RST          (1u << 2)
#define SD_CFG_CKSTB        (1u << 7)
#define SD_CFG_CKMOD_EXT    (0x3u << 20)
#define SD_CFG_CKDIV_EXT    (0xfffu << 8)
#define SDC_RESP0           0x40
#define SD_MSDC_IOCON       0x04
#define SD_PATCH_BIT0       0xb0
#define SD_PATCH_BIT1       0xb4
#define SDC_CFG             0x30
#define SD_CFG_SDIO         (1u << 19)
#define SD_CFG_SDIOIDE      (1u << 20)
#define SD_CFG_BUSWIDTH    (0x3u << 16)     /* 0 = 1-bit, 1 = 4-bit, 2 = 8-bit */
#define SD_RSP_R2           (2u << 7)
#define SD_RSP_R3           (3u << 7)

static vm_offset_t sd_msdc;
static uint64_t sd_lba = SD_IMAGE_LBA;
static uint64_t sd_blocks = SD_IMAGE_BYTES / 512;
static int sd_bmajor = -1, sd_cmajor = -1;
static uint32_t sd_int_seen;
static uint32_t sd_rca;
static bool sd_card_ready;
static const char *sd_failed;
static uint64_t sd_reads, sd_total_blocks, sd_retries;
static uint64_t sd_bytes_since, sd_ns_since, sd_report_ns;
/*
 * Read-ahead: one command fills this window, and the requests that follow are answered
 * from memory. Without it every 32 KB page-in pays a whole CMD18/PIO/CMD12 sequence,
 * which measured at 0.5 MB/s -- a gigabyte of dyld cache then took half an hour.
 */
#define SD_WINDOW_BLOCKS 256u          /* 128 KB: one command, U-Boot's proven chunk */
static uint8_t sd_window[SD_WINDOW_BLOCKS * 512] __attribute__((aligned(4096)));
static uint64_t sd_window_lba = ~0ull;
static uint32_t sd_window_blocks;
/* where the last request ended: the next one at that LBA is sequential */
static uint64_t sd_next_lba = ~0ull;
static LCK_GRP_DECLARE(sd_lck_grp, "redwood-sd");
static LCK_MTX_DECLARE(sd_lock, &sd_lck_grp);

static inline uint32_t
sdrd(uint32_t reg)
{
	return *(volatile uint32_t *)(sd_msdc + reg);
}

static inline void
sdwr(uint32_t reg, uint32_t value)
{
	*(volatile uint32_t *)(sd_msdc + reg) = value;
}

static bool
sd_fail(const char *what)
{
	sd_failed = what;
	return false;
}

static bool
sd_wait_idle(void)
{
	for (uint32_t i = 0; i < 2000000; i++) {
		if (!(sdrd(SDC_STS) & SDC_STS_BUSY)) {
			return true;
		}
	}
	return sd_fail("controller busy");
}

static bool
sd_wait_int(uint32_t want, uint32_t bad)
{
	for (uint32_t i = 0; i < 20000000; i++) {
		uint32_t status = sdrd(MSDC_INT);

		if (status) {
			sdwr(MSDC_INT, status);
			sd_int_seen |= status;
		}
		if (sd_int_seen & bad) {
			sd_int_seen = 0;
			return sd_fail("command");
		}
		if (sd_int_seen & want) {
			sd_int_seen &= ~want;
			return true;
		}
	}
	return sd_fail("command timeout");
}

/*
 * The controller as the loader configures it for SD: this IP needs the patch bits and IOCON for
 * command/response handling to be right -- without them CMD8 answers and ACMD41 never does.
 */
static void
sd_init_hw(void)
{
	sdwr(MSDC_CFG, sdrd(MSDC_CFG) | SD_CFG_RST);
	for (uint32_t i = 0; i < 1000000; i++) {
		if (!(sdrd(MSDC_CFG) & SD_CFG_RST)) {
			break;
		}
	}
	sdwr(MSDC_CFG, sdrd(MSDC_CFG) | MSDC_CFG_PIO);
	sdwr(SD_MSDC_IOCON, 0);
	sdwr(SD_PATCH_BIT0, 0x403c0046u);
	sdwr(SD_PATCH_BIT1, 0xffff4089u);
	sdwr(SDC_CFG, sdrd(SDC_CFG) | SD_CFG_SDIO);
	sdwr(SDC_CFG, sdrd(SDC_CFG) & ~SD_CFG_SDIOIDE);
	sdwr(MSDC_INT, sdrd(MSDC_INT));
}

static bool
sd_cmd(uint32_t index, uint32_t arg, uint32_t rsptyp, unsigned long *resp)
{
	if (!sd_wait_idle()) {
		return false;
	}
	sdwr(MSDC_INT, sdrd(MSDC_INT));
	sd_int_seen = 0;
	sdwr(SDC_ARG, arg);
	sdwr(SDC_CMD, index | rsptyp);
	if (!sd_wait_int(INT_CMDRDY, INT_CMDTMO | INT_RSPCRCERR)) {
		return false;
	}
	if (resp) {
		*resp = sdrd(SDC_RESP0);
	}
	return true;
}

static bool
sd_set_div(uint32_t div)
{
	uint32_t cfg = sdrd(MSDC_CFG);

	sdwr(MSDC_CFG, cfg & ~SD_CFG_CKPDN);
	cfg = sdrd(MSDC_CFG);
	cfg &= ~(SD_CFG_CKMOD_EXT | SD_CFG_CKDIV_EXT);
	cfg |= (div & 0xfffu) << 8;
	sdwr(MSDC_CFG, cfg);
	for (uint32_t i = 0; i < 1000000; i++) {
		if (sdrd(MSDC_CFG) & SD_CFG_CKSTB) {
			sdwr(MSDC_CFG, sdrd(MSDC_CFG) | SD_CFG_CKPDN);
			return true;
		}
	}
	return sd_fail("clock never stabilised");
}

static bool
sd_identify(void)
{
	unsigned long resp = 0;
	static const uint32_t divs[] = { 1, 8, 32, 64, 128, 255, 512, 1023 };
	bool found = false;

	sd_init_hw();
    sdwr(SDC_CFG,sdrd(SDC_CFG)&~SD_CFG_BUSWIDTH);
	for (uint32_t d = 0; d < sizeof(divs) / sizeof(divs[0]) && !found; d++) {
		if (!sd_set_div(divs[d])) {
			continue;
		}
		if (!sd_cmd(0, 0, 0, NULL)) {
			continue;
		}
		if (!sd_cmd(8, 0x1AA, CMD_RSP_R1, &resp)) {
			continue;
		}
		if ((resp & 0xfffu) == 0x1AAu) {
			found = true;
			printf("sd: CMD8 answered at divider %u\n", divs[d]);
		}
	}
	if (!found) {
		return sd_fail("no card answered CMD8");
	}

	for (uint32_t i = 0; i < 500; i++) {
		if (!sd_cmd(55, 0, CMD_RSP_R1, NULL) ||
		    !sd_cmd(41, 0x40000000u | 0x00FF8000u, SD_RSP_R3, &resp)) {
			return sd_fail("ACMD41");
		}
		if (resp & 0x80000000u) {
			break;
		}
		/* delay() counts microseconds: 10 ms here. At 10 us the card never had time to
		 * power up and answered OCR 0xff8000 for ever. */
		delay(10000);
	}
	if (!(resp & 0x80000000u)) {
		printf("sd: ACMD41 stayed busy, last OCR %#lx\n", resp);
		return sd_fail("card never became ready");
	}
	printf("sd: ACMD41 ready, OCR %#lx\n", resp);
	if (!(resp & 0x40000000u)) {
		return sd_fail("card is not block addressed");
	}

	if (!sd_cmd(2, 0, SD_RSP_R2, NULL)) {
		return sd_fail("CMD2");
	}
	if (!sd_cmd(3, 0, CMD_RSP_R1, &resp)) {
		return sd_fail("CMD3");
	}
	{
		uint32_t rca = (uint32_t)(resp >> 16);
		sd_rca = rca;

		if (!sd_cmd(9, rca << 16, SD_RSP_R2, NULL)) {
			return sd_fail("CMD9");
		}
		if (!sd_cmd(7, rca << 16, CMD_RSP_R1B, NULL)) {
			return sd_fail("CMD7");
		}
		if (!sd_cmd(16, 512, CMD_RSP_R1, NULL)) {
			return sd_fail("CMD16");
		}
		/*
		 * The card has been answering on CMD alone, which is one bit wide. Wide is what makes
		 * a large read (the iOS shared cache is over a gigabyte) finish in a minute rather than
		 * ten: ACMD6 says "4 data lines", and the controller's own bus-width field follows.
		 */
		if (sd_cmd(55, rca << 16, CMD_RSP_R1, NULL) &&
		    sd_cmd(6, 2, CMD_RSP_R1, NULL)) {
			sdwr(SDC_CFG, (sdrd(SDC_CFG) & ~SD_CFG_BUSWIDTH) | (1u << 16));
			printf("sd: the bus is 4 bits wide\n");
		} else {
			printf("sd: ACMD6 did not take; staying 1-bit\n");
		}
	}
	sd_card_ready = true;
	printf("sd: card identified, image at LBA 0x%llx, %llu MB\n", sd_lba, (sd_blocks * 512) >> 20);
	return true;
}

static bool
sd_read_blocks(uint64_t lba, uint32_t blocks, uint32_t *dst)
{
	if (!sd_wait_idle()) {
		return false;
	}
	sdwr(MSDC_CFG, sdrd(MSDC_CFG) | MSDC_CFG_PIO);
	sdwr(MSDC_FIFOCS, sdrd(MSDC_FIFOCS) | MSDC_FIFOCS_CLR);
	sdwr(MSDC_INT, sdrd(MSDC_INT));
	sd_int_seen = 0;

	sdwr(SDC_BLK_NUM, blocks);
	sdwr(SDC_ARG, (uint32_t)lba);
	sdwr(SDC_CMD, (blocks == 1 ? 17 : 18) | CMD_RSP_R1 |
	    (blocks == 1 ? CMD_DTYPE_SINGLE : CMD_DTYPE_MULTI) | CMD_BLKLEN(512));
	if (!sd_wait_int(INT_CMDRDY, INT_CMDTMO | INT_RSPCRCERR)) {
		return false;
	}
	if(sdrd(SDC_RESP0)&0xfff98008u)return sd_fail("R1 read");
    for (uint32_t left = blocks * 512 / 4; left;) {
        uint32_t fifo = sdrd(MSDC_FIFOCS) & 0xff, spin = 0, words;

		while (fifo < 4) {
			uint32_t status = sdrd(MSDC_INT);

			if (status & (INT_DATTMO | INT_DATCRCERR)) {
				sdwr(MSDC_INT, status);
				return sd_fail("data");
			}
			if (++spin > 20000000) {
				return sd_fail("data stalled");
			}
			fifo = sdrd(MSDC_FIFOCS) & 0xff;
		}
		words = fifo / 4 < left ? fifo / 4 : left;
		uint32_t i=0;
        for(;i+8<=words;i+=8){
            uint32_t a=sdrd(MSDC_RXDATA),b=sdrd(MSDC_RXDATA),c=sdrd(MSDC_RXDATA),d=sdrd(MSDC_RXDATA);
            uint32_t e=sdrd(MSDC_RXDATA),f=sdrd(MSDC_RXDATA),g=sdrd(MSDC_RXDATA),h=sdrd(MSDC_RXDATA);
            dst[0]=a;dst[1]=b;dst[2]=c;dst[3]=d;dst[4]=e;dst[5]=f;dst[6]=g;dst[7]=h;dst+=8;
        }
        for(;i<words;i++)*dst++=sdrd(MSDC_RXDATA);
		left -= words;
	}
	if (!sd_wait_int(INT_XFER_COMPL, INT_DATTMO | INT_DATCRCERR)) {
		return false;
	}
	if (blocks > 1) {
		sdwr(SDC_ARG, 0);
		sdwr(SDC_CMD, 12 | CMD_RSP_R1B | CMD_STOP);
		if(!sd_wait_int(INT_CMDRDY, INT_CMDTMO | INT_RSPCRCERR)||!sd_wait_idle())return false;
	}
	/* what the path actually does, said every 32 MB so a slow boot can be told from a hang */
	{
		uint64_t now = mach_absolute_time(), ns = 0;

		absolutetime_to_nanoseconds(now, &ns);
		sd_bytes_since += (uint64_t)blocks * 512;
		if (sd_report_ns == 0) {
			sd_report_ns = ns;
		}
		if (sd_bytes_since >= (32ull << 20)) {
			uint64_t span = ns - sd_report_ns;

			if (span > 0) {
				printf("sd: %u MB in %u ms = %u KB/s (%llu retries so far)\n", (unsigned)(sd_bytes_since >> 20),
				    (unsigned)(span / 1000000),
				    (unsigned)((sd_bytes_since / 1024) * 1000000000ull / span), sd_retries);
			}
			sd_bytes_since = 0;
			sd_report_ns = ns;
		}
		sd_ns_since = ns;
	}
	return true;
}

extern void redwood_host_keep_add(const char *,...) __printflike(1,2);
/* GOLD SD deployment v1. All addresses below are 512-byte LBAs. */
#define GV_FIRST 41943040ull
#define GV_END 50331648ull
#define GV_LIMIT ((GV_END-GV_FIRST)*512ull)
#define GV_LABEL 55572480ull
static const char gv_label[]="GOLD-IOSDATA-v1\nA=41943040 B=46137344 SLOT=4194304 SYS=50331648 AUX=55574528\n";
static int gv_mbr(const uint8_t *p)
{
    static const uint8_t entries[66]={
        0,254,255,255,12,254,255,255,0,8,0,0,0,248,127,2,
        0,254,255,255,218,254,255,255,0,0,128,2,0,200,35,1,
        [64]=85,[65]=170};
    for(unsigned i=0;i<66;i++)if(p[446+i]!=entries[i])return 0;
    return 1;
}
static int gv_label_ok(const uint8_t *p)
{
    for(unsigned i=0;i<512;i++)if(p[i]!=(i<sizeof(gv_label)?(uint8_t)gv_label[i]:0))return 0;
    return 1;
}

_Static_assert(SD_IMAGE_LBA==GV_END && SD_IMAGE_BYTES%4096==0 && SD_IMAGE_LBA+SD_IMAGE_BYTES/512<=GV_LABEL,"SD p2 bounds");
static uint32_t hdr36[1024] __attribute__((aligned(64)));
static bool gold36_valid(void){
    unsigned long status=0;
    if(sd_rca!=1 || !sd_cmd(13,sd_rca<<16,CMD_RSP_R1,&status) || (status&0xfff98008u) || (status&0x1f00)!=0x900)return false;
    if(!sd_read_blocks(0,1,hdr36)||!gv_mbr((const uint8_t*)hdr36))return false;
    if(!sd_read_blocks(GV_LABEL,1,hdr36)||!gv_label_ok((const uint8_t*)hdr36))return false;
    return sd_read_blocks(GV_END,8,hdr36) && hdr36[8]==0x4253584e && hdr36[9]==4096 && !hdr36[11] && hdr36[10] && hdr36[10]<=SD_IMAGE_BYTES/4096;
}
static bool gold36_range(uint64_t lba,uint32_t blocks){
    return lba>=SD_IMAGE_LBA && blocks>0 && blocks<=SD_MAX_BLOCKS && lba-SD_IMAGE_LBA<SD_IMAGE_BYTES/512 && blocks<=SD_IMAGE_BYTES/512-(lba-SD_IMAGE_LBA);
}


static bool
sd_read_retrying(uint64_t lba, uint32_t blocks, uint32_t *dst)
{
	if(!sd_card_ready || !gold36_range(lba,blocks))return false;
    for (int attempt = 0; attempt < 3; attempt++) {
        if (sd_read_blocks(lba, blocks, dst)) {
			return true;
		}
		sd_retries++;
		sd_window_lba=~0ull;sd_window_blocks=0;sd_next_lba=~0ull;
        if(attempt==2 || !sd_identify() || !gold36_valid()){sd_card_ready=false;return sd_fail("p2 recovery failed");}
	}
	return false;
}

static int
sd_open(__unused dev_t dev, int flags, __unused int devtype, __unused proc_t p)
{
	return (flags & FWRITE) ? EROFS : 0;
}

static int
sd_close(__unused dev_t dev, __unused int flags, __unused int devtype, __unused proc_t p)
{
	return 0;
}

static void
sd_strategy(buf_t bp)
{
	uint64_t block = (uint64_t)buf_blkno(bp);
	uint32_t count = buf_count(bp), done = 0;
	uint8_t *data = (uint8_t *)buf_dataptr(bp);
	int error = 0;

	if (!(buf_flags(bp) & B_READ)) {
		error = EROFS;
		goto out;
	}
	if (count && !data){error=EFAULT;goto out;}
    if (block >= sd_blocks) {
		buf_setresid(bp, count);
		error = block == sd_blocks ? 0 : EINVAL;
		goto out;
	}
	if (count > (sd_blocks - block) * 512) {
		count = (uint32_t)((sd_blocks - block) * 512);
	}
	uint64_t begin41=mach_absolute_time();
    lck_mtx_lock(&sd_lock);
    uint64_t locked41=mach_absolute_time();
    if (!sd_card_ready) error=EIO;
    while (done < count && error == 0) {
		uint32_t blocks = (count - done) / 512;

		if (blocks == 0 || ((uintptr_t)(data + done) & 3)) {
			uint32_t n = count - done < 512 ? count - done : 512;

			if (!sd_read_retrying(sd_lba + block + done / 512, 1, sector)) {
				error = EIO;
				break;
			}
			memcpy(data + done, sector, n);
			done += n;
			continue;
		}
		if (blocks > SD_MAX_BLOCKS) {
			blocks = SD_MAX_BLOCKS;
		}
		{
			uint64_t want_lba = sd_lba + block + done / 512;
			uint32_t want_bytes = blocks * 512;
			uint64_t in_window = (sd_window_lba == ~0ull) ? 0 :
			    (want_lba >= sd_window_lba &&
			     want_lba + blocks <= sd_window_lba + sd_window_blocks);

			int sequential = (sd_next_lba == want_lba);
			uint64_t want_end = want_lba + blocks;

			sd_next_lba = want_end;
			if (!in_window && !sequential) {
				/*
				 * A random read: do just what was asked for. Filling the 128 KB window
				 * here would read 32x more than the caller wants, and the boot's last
				 * minutes are nothing but 4 KB metadata reads.
				 */
				if (!sd_read_retrying(want_lba, blocks,
				    (uint32_t *)(void *)(data + done))) {
					error = EIO;
					break;
				}
				sd_window_lba = ~0ull;
				done += want_bytes;
				continue;
			}
			if (!in_window) {
				uint32_t span = blocks > SD_WINDOW_BLOCKS ? SD_WINDOW_BLOCKS : blocks;
				uint32_t ask = blocks<=8 ? 64u : SD_WINDOW_BLOCKS;

				if (want_lba + ask > sd_lba + sd_blocks) {
					ask = (uint32_t)((sd_lba + sd_blocks) - want_lba);
				}
				if (ask < span) {
					ask = span;
				}
				sd_window_lba=~0ull;sd_window_blocks=0;
                if (sd_read_retrying(want_lba, ask, (uint32_t *)(void *)sd_window)) {
					sd_window_lba = want_lba;
					sd_window_blocks = ask;
					in_window = 1;
				} else if (sd_read_retrying(want_lba, blocks,
				    (uint32_t *)(void *)(data + done))) {
					/* the window read failed but the plain one worked */
					done += want_bytes;
					continue;
				} else {
					error = EIO;
					break;
				}
			}
			if (in_window) {
				memcpy(data + done, sd_window + (want_lba - sd_window_lba) * 512, want_bytes);
				done += want_bytes;
				continue;
			}
		}
		if (!sd_read_retrying(sd_lba + block + done / 512, blocks,
		    (uint32_t *)(void *)(data + done))) {
			error = EIO;
			break;
		}
		
		done += blocks * 512;
	}
	sd_reads++;sd_total_blocks+=done/512;
    static uint64_t sum41,max41,wait41,slow41;
    uint64_t dur41=0,lock41=0;
    absolutetime_to_nanoseconds(mach_absolute_time()-locked41,&dur41);
    absolutetime_to_nanoseconds(locked41-begin41,&lock41);
    sum41+=dur41;wait41+=lock41;if(dur41>max41)max41=dur41;if(dur41>=11000000)slow41++;
    if(!(sd_reads%4096) || error){
        redwood_host_keep_add("G41 sd reads=%llu io_ms=%llu lock_ms=%llu max_us=%llu over11=%llu err=%d",sd_reads,sum41/1000000ull,wait41/1000000ull,max41/1000ull,slow41,error);
        sum41=max41=wait41=slow41=0;
    }
    if(sd_reads==1 || !(sd_reads%8192))redwood_host_keep_add("G36 sd0 requests=%llu MiB=%llu retry=%llu",sd_reads,sd_total_blocks>>11,sd_retries);
    lck_mtx_unlock(&sd_lock);
    buf_setresid(bp, buf_count(bp) - done);
	if (error) {
		printf("sd: block %llu, %u bytes: %s\n", block, count, sd_failed ? sd_failed : "?");
	}
out:
	if (error) {
		buf_seterror(bp, error);
	}
	buf_biodone(bp);
}

static int
sd_ioctl(__unused dev_t dev, u_long cmd, caddr_t data, __unused int fflag, __unused proc_t p)
{
	switch (cmd) {
	case DKIOCGETBLOCKSIZE:
		*(uint32_t *)data = 512;
		return 0;
	case DKIOCSETBLOCKSIZE:
		return *(uint32_t *)data == 512 ? 0 : EINVAL;
	case DKIOCGETBLOCKCOUNT:
		*(uint64_t *)data = sd_blocks;
		return 0;
	case DKIOCISWRITABLE:
		*(uint32_t *)data = 0;
		return 0;
	case DKIOCGETMAXBLOCKCOUNTREAD:
		*(uint64_t *)data = SD_MAX_BLOCKS;
		return 0;
	default:
		return ENOTTY;
	}
}

static int
sd_size(__unused dev_t dev)
{
	return 512;
}

static int
sd_read(dev_t dev, struct uio *uio, __unused int ioflag)
{
	return physio(sd_strategy, NULL, dev, B_READ, (u_int (*)(buf_t))sd_size, uio, 512);
}

static const struct bdevsw sd_bdevsw = {
	.d_open     = sd_open,
	.d_close    = sd_close,
	.d_strategy = sd_strategy,
	.d_ioctl    = sd_ioctl,
	.d_dump     = eno_dump,
	.d_psize    = sd_size,
	.d_type     = D_DISK,
};

static const struct cdevsw sd_cdevsw = {
	.d_open       = sd_open,
	.d_close      = sd_close,
	.d_read       = sd_read,
	.d_write      = eno_rdwrt,
	.d_ioctl      = sd_ioctl,
	.d_stop       = eno_stop,
	.d_reset      = eno_reset,
	.d_ttys       = NULL,
	.d_select     = eno_select,
	.d_mmap       = eno_mmap,
	.d_strategy   = eno_strat,
	.d_reserved_1 = eno_getc,
	.d_reserved_2 = eno_putc,
	.d_type       = D_DISK,
};

int
redwood_sd_root(dev_t *root)
{
	if (sd_bmajor >= 0) {
		*root = makedev(sd_bmajor, 0);
		return 0;
	}
	sd_msdc = ml_io_map(SD_MSDC_PHYS, 0x1000);
	if (!sd_msdc) {
		return ENXIO;
	}
	int direct=0;
    if(!PE_parse_boot_argn("gold_sd36",&direct,sizeof(direct))||direct!=1)return ENXIO;
    sd_rca=1;
    if(((sdrd(SDC_CFG)&SD_CFG_BUSWIDTH)!=(1u<<16) || !gold36_valid()) && (!sd_identify() || !gold36_valid())) {
        printf("sd: %s\n", sd_failed ? sd_failed : "cannot identify the card");
		return ENXIO;
	}
	sd_bmajor = bdevsw_add(-1, &sd_bdevsw);
	if (sd_bmajor < 0 || (sd_cmajor = cdevsw_add_with_bdev(-1, &sd_cdevsw, sd_bmajor)) < 0) {
		printf("sd: no room among the devices (%d, %d)\n", sd_bmajor, sd_cmajor);
		return ENXIO;
	}
	*root = makedev(sd_bmajor, 0);
	/* Check only the two existing archive header sectors, before publishing sd0.
     * No SD writes. Never interpret an unknown header as permission to initialize it. */
    int slots38=0;
    if(PE_parse_boot_argn("gold_slots",&slots38,sizeof(slots38)) && slots38==1)for(unsigned slot=0;slot<2;slot++){
        uint64_t lba=GV_FIRST+(GV_END-GV_FIRST)/2*slot;
        if(!sd_read_blocks(lba,8,hdr36)){
            redwood_host_keep_add("G38 slot %u unavailable",slot);
            if(!sd_identify() || !gold36_valid())return ENXIO;
            break;
        }
        unsigned nz=0;for(unsigned j=0;j<1024;j++)nz|=hdr36[j];
        const uint8_t *bytes42=(const uint8_t*)hdr36;
        unsigned signature42=((unsigned)bytes42[1024]<<8)|bytes42[1025];
        redwood_host_keep_add("G42 slot=%u lba=%llu blank4k=%u hfs=%u apfs=%u read-only",slot,lba,nz==0?1u:0u,signature42==0x482b?1u:signature42==0x4858?2u:0u,hdr36[8]==0x4253584e?1u:0u);
    }
    sd_card_ready=true;
    printf("G36 sd0: p2 read-only APFS LBA %llu blocks %llu; no md0 copy\n",sd_lba,sd_blocks);
    redwood_host_keep_add("G36 sd0 p2 verified; system demand read; reserved=0 MiB");
	return 0;
}

void
redwood_sd_devfs(void)
{
	if (sd_bmajor < 0 || sd_cmajor < 0) {
		return;
	}
	if (devfs_make_node(makedev(sd_bmajor, 0), DEVFS_BLOCK, UID_ROOT, GID_OPERATOR, 0400, "sd0") == NULL ||
	    devfs_make_node(makedev(sd_cmajor, 0), DEVFS_CHAR, UID_ROOT, GID_OPERATOR, 0400, "rsd0") == NULL) {
		printf("sd: no /dev nodes\n");
	}
}
void redwood_sdlog_putc(char c);
void redwood_sdlog_putc(__unused char c){}
bool gold_sd_active(void);
bool gold_sd_active(void){return false;}
