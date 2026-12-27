#!/bin/bash
# Add the SD card as a read-only block device, so XNU mounts APFS straight from it instead of the
# loader copying 2.35 GiB into DRAM every boot (xaga's redwood_emmc.c does exactly this for eMMC).
set -uo pipefail
K=/home/builder/hakios/gold-hakios/xnu-src-gold/xnu-8796.121.2
F=$K/bsd/dev/redwood_emmc.c
H=$K/bsd/sys/redwood_emmc.h

python3 - "$F" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()
if "redwood_sd_root" in s:
    print("  already present"); sys.exit(0)

block = r'''

/* ---------------------------------------------------------------------------------------------
 * The SD card as a block device (gold).
 *
 * This is the eMMC path above applied to MSDC1: the iOS system image is at LBA 0x3000000 of the
 * card (written there from Android), and XNU mounts APFS from it on demand instead of the loader
 * copying 2.35 GiB into DRAM -- which cost minutes per boot and a third of the RAM.
 *
 * The loader only has to power the slot's rails and mux the pads (mt6360_pwr.h + sd.h there); the
 * controller bring-up and the card's identification happen here, because the controller state
 * does not survive everything a boot does.
 * ------------------------------------------------------------------------------------------- */

#define SD_MSDC_PHYS        0x11240000u
#define SD_IMAGE_LBA        0x3000000ull        /* 24 GiB into the card */
#define SD_IMAGE_BYTES      2527547392ull
#define SD_MAX_BLOCKS       256u                /* 128 KB a command */

/* MSDC_CFG bits this file does not have yet */
#define SD_CFG_CKPDN        (1u << 1)
#define SD_CFG_RST          (1u << 2)
#define SD_CFG_CKSTB        (1u << 7)
#define SD_CFG_CKMOD_EXT    (0x3u << 20)
#define SD_CFG_CKDIV_EXT    (0xfffu << 8)
/* response types */
#define SD_RSP_R2           (2u << 7)
#define SD_RSP_R3           (3u << 7)

static vm_offset_t sd_msdc;
static uint64_t sd_lba = SD_IMAGE_LBA;
static uint64_t sd_blocks = SD_IMAGE_BYTES / 512;
static int sd_bmajor = -1, sd_cmajor = -1;
static uint32_t sd_int_seen;
static const char *sd_failed;
static uint64_t sd_reads, sd_read_blocks;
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

/* Program the card clock: MODE = 0 (divide), CKDIV_EXT, then wait for the clock to be stable. */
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

	/* reset the controller, PIO mode */
	sdwr(MSDC_CFG, sdrd(MSDC_CFG) | SD_CFG_RST);
	for (uint32_t i = 0; i < 1000000; i++) {
		if (!(sdrd(MSDC_CFG) & SD_CFG_RST)) {
			break;
		}
	}
	sdwr(MSDC_CFG, sdrd(MSDC_CFG) | MSDC_CFG_PIO);
	sdwr(MSDC_INT, sdrd(MSDC_INT));

	for (uint32_t d = 0; d < sizeof(divs) / sizeof(divs[0]) && !found; d++) {
		if (!sd_set_div(divs[d])) {
			continue;
		}
		if (!sd_cmd(0, 0, 0, NULL)) {
			continue;
		}
		/* CMD8: SEND_IF_COND, R7 -- the 0xAA echo says the card is there and v2.0+ */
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

	/* ACMD41 until the card is powered up; bit 30 (CCS) says block or byte addressing */
	for (uint32_t i = 0; i < 200; i++) {
		if (!sd_cmd(55, 0, CMD_RSP_R1, NULL) ||
		    !sd_cmd(41, 0x40000000u | 0x00FF8000u, SD_RSP_R3, &resp)) {
			return sd_fail("ACMD41");
		}
		if (resp & 0x80000000u) {
			break;
		}
		IOSleep(10);
	}
	if (!(resp & 0x80000000u)) {
		return sd_fail("card never became ready");
	}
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

		if (!sd_cmd(9, rca << 16, SD_RSP_R2, NULL)) {
			return sd_fail("CMD9");
		}
		if (!sd_cmd(7, rca << 16, CMD_RSP_R1B, NULL)) {
			return sd_fail("CMD7");
		}
		if (!sd_cmd(16, 512, CMD_RSP_R1, NULL)) {
			return sd_fail("CMD16");
		}
	}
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
		for (uint32_t i = 0; i < words; i++) {
			*dst++ = sdrd(MSDC_RXDATA);
		}
		left -= words;
	}
	if (!sd_wait_int(INT_XFER_COMPL, INT_DATTMO | INT_DATCRCERR)) {
		return false;
	}
	if (blocks > 1) {
		sdwr(SDC_ARG, 0);
		sdwr(SDC_CMD, 12 | CMD_RSP_R1B | CMD_STOP);
		(void)sd_wait_int(INT_CMDRDY, INT_CMDTMO | INT_RSPCRCERR);
		(void)sd_wait_idle();
	}
	return true;
}

static bool
sd_read_retrying(uint64_t lba, uint32_t blocks, uint32_t *dst)
{
	for (int attempt = 0; attempt < 3; attempt++) {
		if (sd_read_blocks(lba, blocks, dst)) {
			return true;
		}
		(void)sd_identify();
	}
	return false;
}

/* ---- the devices ---- */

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
	if (block >= sd_blocks) {
		buf_setresid(bp, count);
		error = block == sd_blocks ? 0 : EINVAL;
		goto out;
	}
	if (count > (sd_blocks - block) * 512) {
		count = (uint32_t)((sd_blocks - block) * 512);
	}
	lck_mtx_lock(&sd_lock);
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
		if (!sd_read_retrying(sd_lba + block + done / 512, blocks,
		    (uint32_t *)(void *)(data + done))) {
			error = EIO;
			break;
		}
		sd_reads++;
		sd_read_blocks += blocks;
		done += blocks * 512;
	}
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
	if (!sd_identify()) {
		printf("sd: %s\n", sd_failed ? sd_failed : "cannot identify the card");
		return ENXIO;
	}
	sd_bmajor = bdevsw_add(-1, &sd_bdevsw);
	if (sd_bmajor < 0 || (sd_cmajor = cdevsw_add_with_bdev(-1, &sd_cdevsw, sd_bmajor)) < 0) {
		printf("sd: no room among the devices (%d, %d)\n", sd_bmajor, sd_cmajor);
		return ENXIO;
	}
	*root = makedev(sd_bmajor, 0);
	return 0;
}

void
redwood_sd_devfs(void)
{
	if (sd_bmajor < 0 || sd_cmajor < 0) {
		return;
	}
	if (devfs_make_node(makedev(sd_bmajor, 0), DEVFS_BLOCK, UID_ROOT, GID_OPERATOR, 0640, "sd0") == NULL ||
	    devfs_make_node(makedev(sd_cmajor, 0), DEVFS_CHAR, UID_ROOT, GID_OPERATOR, 0640, "rsd0") == NULL) {
		printf("sd: no /dev nodes\n");
	}
}
'''
p.write_text(s + block)
print("  SD block device appended to redwood_emmc.c")
PY

echo
echo "=== header ==="
python3 - "$H" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()
if "redwood_sd_root" not in s:
    s = s.replace("void redwood_emmc_devfs(void);             /* /dev/emmc0, /dev/remmc0 once devfs is up */",
                  "void redwood_emmc_devfs(void);             /* /dev/emmc0, /dev/remmc0 once devfs is up */\n"
                  "int redwood_sd_root(dev_t *root);         /* sd_root=1: the SD card's image area as the root */\n"
                  "void redwood_sd_devfs(void);              /* /dev/sd0, /dev/rsd0 */", 1)
    p.write_text(s)
    print("  declared")
else:
    print("  already declared")
PY

echo
echo "=== IOKitBSDInit: sd_root=1 ==="
python3 - "$K/iokit/bsddev/IOKitBSDInit.cpp" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()
if "redwood_sd_root" in s:
    print("  already hooked"); sys.exit(0)
old = """	uint32_t emmcRoot = 0;
	if (PE_parse_boot_argn("emmc_root", &emmcRoot, sizeof(emmcRoot)) && emmcRoot) {"""
new = """	extern int redwood_sd_root(dev_t * root);
	uint32_t sdRoot = 0;
	if (PE_parse_boot_argn("sd_root", &sdRoot, sizeof(sdRoot)) && sdRoot) {
		OSSafeReleaseNULL(matching);
		if (redwood_sd_root(root) != 0) {
			panic("IOFindBSDRoot: sd_root=1, but the SD card's image area could not be read");
		}
		strlcpy(rootName, "sd0", rootNameSize);
		IOLog("BSD root: %s, major %d, minor %d\\n", rootName, major(*root), minor(*root));
		*oflags = 0;
		goto iofrootx;
	}

	uint32_t emmcRoot = 0;
	if (PE_parse_boot_argn("emmc_root", &emmcRoot, sizeof(emmcRoot)) && emmcRoot) {"""
assert old in s, "emmc_root anchor"
p.write_text(s.replace(old, new, 1))
print("  sd_root branch added")
PY
