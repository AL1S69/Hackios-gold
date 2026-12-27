#!/bin/bash
# Rewrite the SD logger section of redwood_emmc.c using the macros and helpers that file
# actually has (SDC_STS_BUSY, plain command numbers, its own rd/wr over `msdc` for MSDC0), and
# give the SD side its own base pointer so the eMMC driver keeps working.
set -uo pipefail
F=/home/builder/hakios/gold-hakios/xnu-src-gold/xnu-8796.121.2/bsd/dev/redwood_emmc.c

python3 - "$F" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()

start_marker = "/* ---------------------------------------------------------------------------------------------\n * Kernel log to the SD card."
fb_marker = "/* ---------------------------------------------------------------------------------------------\n * An on-screen text console of our own."
i = s.find(start_marker)
j = s.find(fb_marker)
assert i > 0 and j > i, "sdlog section bounds"

new = r'''/* ---------------------------------------------------------------------------------------------
 * Kernel log to the SD card (gold).
 *
 * The screen goes dark once the boot hands over to userland, so the log is mirrored to the card
 * the loader already brought up: MSDC1 in the transfer state, MT6360 rails on. This maps MSDC1
 * separately (the eMMC driver above owns MSDC0 through `msdc`) and appends 512-byte sectors.
 *
 *   log area: LBA 0x3800000 (28 GiB in, past the 2.35 GiB system image at 24 GiB)
 *   ring:     32768 sectors = 16 MiB, wrapping
 *   hook:     osfmk/console/serial_console.c's _cnputc() calls redwood_sdlog_putc() per character
 * ------------------------------------------------------------------------------------------- */

#define SDLOG_MSDC1_PHYS   0x11240000u
#define SDLOG_LBA_START    0x3800000ull
#define SDLOG_SECTORS      32768u
#define SDLOG_TXDATA       0x18
#define SDLOG_CMD_WR       (1u << 13)

static volatile uint8_t *sdlog_regs;
static int sdlog_ready;
static uint8_t sdlog_buf[512] __attribute__((aligned(16)));
static uint32_t sdlog_len;
static uint32_t sdlog_cursor;

static inline uint32_t
sdlog_rd(uint32_t reg)
{
	return *(volatile uint32_t *)((vm_offset_t)sdlog_regs + reg);
}

static inline void
sdlog_wr(uint32_t reg, uint32_t value)
{
	*(volatile uint32_t *)((vm_offset_t)sdlog_regs + reg) = value;
}

/* Is a card there and selected? CMD13 answers with R1 when it is. */
static int
sdlog_probe(void)
{
	uint32_t status = 0;

	sdlog_wr(MSDC_CFG, sdlog_rd(MSDC_CFG) | MSDC_CFG_PIO);
	sdlog_wr(MSDC_INT, sdlog_rd(MSDC_INT));
	for (uint32_t i = 0; i < 2000000; i++) {
		if (!(sdlog_rd(SDC_STS) & SDC_STS_BUSY)) {
			break;
		}
	}
	sdlog_wr(SDC_ARG, 0);
	sdlog_wr(SDC_CMD, 13 | CMD_RSP_R1);
	for (uint32_t i = 0; i < 2000000; i++) {
		status = sdlog_rd(MSDC_INT);
		if (status & (INT_CMDRDY | INT_CMDTMO | INT_RSPCRCERR)) {
			break;
		}
	}
	sdlog_wr(MSDC_INT, sdlog_rd(MSDC_INT));
	return (status & INT_CMDRDY) ? 1 : 0;
}

/* One block write at LBA, PIO: CMD24, data through the FIFO, wait for the transfer to end. */
static int
sdlog_write_block(uint64_t lba)
{
	uint32_t status = 0, left = 512 / 4, spin = 0;
	volatile const uint32_t *in = (volatile const uint32_t *)sdlog_buf;

	if (!sdlog_ready) {
		return 0;
	}
	for (uint32_t i = 0; i < 2000000; i++) {
		if (!(sdlog_rd(SDC_STS) & SDC_STS_BUSY)) {
			break;
		}
	}
	sdlog_wr(MSDC_CFG, sdlog_rd(MSDC_CFG) | MSDC_CFG_PIO);
	sdlog_wr(MSDC_FIFOCS, sdlog_rd(MSDC_FIFOCS) | MSDC_FIFOCS_CLR);
	sdlog_wr(MSDC_INT, sdlog_rd(MSDC_INT));

	sdlog_wr(SDC_BLK_NUM, 1);
	sdlog_wr(SDC_ARG, (uint32_t)lba);
	sdlog_wr(SDC_CMD, 24 | CMD_RSP_R1 | SDLOG_CMD_WR | CMD_DTYPE_SINGLE | CMD_BLKLEN(512));

	while (left) {
		uint32_t tx = (sdlog_rd(MSDC_FIFOCS) >> 16) & 0xff;

		status = sdlog_rd(MSDC_INT);
		if (status & (INT_DATTMO | INT_DATCRCERR)) {
			sdlog_wr(MSDC_INT, status);
			return 0;
		}
		if (tx < 128u) {
			sdlog_wr(SDLOG_TXDATA, *in++);
			left--;
		} else if (++spin > 20000000u) {
			return 0;
		}
	}

	for (uint32_t i = 0; i < 20000000; i++) {
		status = sdlog_rd(MSDC_INT);
		if (status & (INT_XFER_COMPL | INT_DATTMO | INT_DATCRCERR)) {
			break;
		}
	}
	sdlog_wr(MSDC_INT, sdlog_rd(MSDC_INT));
	if (!(status & INT_XFER_COMPL)) {
		return 0;
	}
	/* wait for the card to finish programming */
	for (uint32_t i = 0; i < 2000000; i++) {
		if (!(sdlog_rd(SDC_STS) & SDC_STS_BUSY)) {
			return 1;
		}
	}
	return 1;
}

static void
sdlog_flush(void)
{
	if (!sdlog_ready || sdlog_len == 0) {
		return;
	}
	while (sdlog_len < 512) {
		sdlog_buf[sdlog_len++] = 0;
	}
	if (sdlog_write_block(SDLOG_LBA_START + sdlog_cursor)) {
		sdlog_cursor = (sdlog_cursor + 1) % SDLOG_SECTORS;
	} else {
		sdlog_ready = 0;                /* card stopped answering: do not slow the console */
	}
	sdlog_len = 0;
}

void
redwood_sdlog_putc(char c)
{
	if (!sdlog_ready) {
		return;
	}
	sdlog_buf[sdlog_len++] = (uint8_t)c;
	if (sdlog_len == 512) {
		sdlog_flush();
	}
}

void
redwood_sdlog_init(void)
{
	if (sdlog_regs) {
		return;
	}
	sdlog_regs = (volatile uint8_t *)ml_io_map(SDLOG_MSDC1_PHYS, 0x1000);
	if (!sdlog_regs) {
		printf("sdlog: cannot map MSDC1\n");
		return;
	}
	sdlog_ready = 1;
	if (!sdlog_probe()) {
		sdlog_ready = 0;
		printf("sdlog: no card selected on MSDC1; SD logging off\n");
		return;
	}
	printf("sdlog: logging to SD at LBA 0x%x, %u sectors\n",
	    (unsigned)SDLOG_LBA_START, SDLOG_SECTORS);
	redwood_sdlog_putc('\n');
}

'''
p.write_text(s[:i] + new + s[j:])
print("  sdlog section rewritten with the file's own macros")
PY

echo
echo "=== build ==="
cd /home/builder/hakios/gold-hakios || exit 1
export XNU_SRC=/home/builder/hakios/gold-hakios/xnu-src-gold/xnu-8796.121.2
export LIBTOOL=/home/builder/hakios/libtool-shim/libtool
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
LOG=/home/builder/hakios/logs/kbuild-v2.log
: > "$LOG"
nohup bash -c "
cd /home/builder/hakios/gold-hakios
export XNU_SRC='$XNU_SRC'
export LIBTOOL='$LIBTOOL'
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
bash ./xnu-build.sh -j2
echo \"BUILD_RC=\$?\" >> '$LOG'
" >> "$LOG" 2>&1 &
sleep 45
echo "  errors: $(grep -c 'error:' "$LOG" 2>/dev/null || echo 0)"
grep -n 'error:' "$LOG" 2>/dev/null | head -6 | cut -c1-170 | sed 's/^/  /'
tail -3 "$LOG" | cut -c1-130 | sed 's/^/  /'
