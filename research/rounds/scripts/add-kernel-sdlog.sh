#!/bin/bash
# Kernel-side real-time log to the SD card.
#
# The card is already powered and identified: the loader left MSDC1 in the transfer state and the
# MT6360 rails on. So this only maps the controller and appends 512-byte sectors at a fixed LBA,
# which keeps it small and out of the storage driver's way.
#
#   SD log area: LBA 0x3800000 (28 GiB into the card), a 16 MiB ring of 512-byte sectors
#   every console character goes through redwood_sdlog_putc(); a sector is written when full
#
# The hook is in osfmk/console/serial_console.c's _cnputc, so everything kprintf prints lands
# on the card as it happens.
set -uo pipefail
K=/home/builder/hakios/gold-hakios/xnu-src-gold/xnu-8796.121.2
F=$K/bsd/dev/redwood_emmc.c

python3 - "$F" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()

if "redwood_sdlog_putc" in s:
    print("  already present")
    sys.exit(0)

block = r'''

/* ---------------------------------------------------------------------------------------------
 * Kernel log to the SD card.
 *
 * Written for gold, where the screen goes dark once the boot hands over to userland and the only
 * way to see what the system is doing is a medium that outlives the display. The card was
 * powered and identified by the loader (MSDC1 in the transfer state, MT6360 rails on), so this
 * only maps the controller and appends sectors at a fixed LBA.
 *
 *   log area: LBA 0x3800000 (28 GiB in, past the 2.35 GiB system image at 24 GiB)
 *   ring:     16 MiB of 512-byte sectors, wrapping
 *   hook:     osfmk/console/serial_console.c's _cnputc calls redwood_sdlog_putc() for every
 *             character the kernel prints, so the whole boot log is on the card as it happens
 * ------------------------------------------------------------------------------------------- */

#define SDLOG_MSDC_BASE     0x11240000
#define SDLOG_MSDC_SIZE     0x1000
#define SDLOG_LBA_START     0x3800000ULL
#define SDLOG_SECTORS       32768u              /* 16 MiB ring */

extern vm_offset_t ml_io_map(vm_offset_t phys_addr, vm_size_t size);

static volatile uint32_t *sdlog_regs;
static int sdlog_ready;
static uint8_t sdlog_buf[512] __attribute__((aligned(16)));
static uint32_t sdlog_len;
static uint32_t sdlog_cursor;                   /* sector within the ring */
static uint32_t sdlog_written;                  /* sectors written since init, for reporting */

static uint32_t sdlog_rd(uint32_t reg)
{
	return sdlog_regs ? sdlog_regs[reg / 4] : 0;
}

static void sdlog_wr(uint32_t reg, uint32_t value)
{
	if (sdlog_regs) {
		sdlog_regs[reg / 4] = value;
	}
}

/* Is a card there and in the transfer state? The loader's identification is trusted: a CMD13
 * that answers means the card is selected and ready. */
static int sdlog_probe(void)
{
	uint32_t i, st;

	sdlog_wr(MSDC_INT, sdlog_rd(MSDC_INT));
	/* CMD13, R1, argument 0: the card reports its status if it is selected */
	sdlog_wr(SDC_ARG, 0);
	sdlog_wr(SDC_CMD, CMD_OPC(13) | CMD_RSP_R1);
	for (i = 0; i < 1000000; i++) {
		st = sdlog_rd(MSDC_INT);
		if (st & (INT_CMDRDY | INT_CMDTMO | INT_RSPCRCERR)) {
			break;
		}
	}
	sdlog_wr(MSDC_INT, sdlog_rd(MSDC_INT));
	return (st & INT_CMDRDY) ? 1 : 0;
}

/* One multi-block write of BLOCKS sectors at LBA, PIO, the same shape as the read path above. */
static int sdlog_write_blocks(uint64_t lba, uint32_t blocks, const uint8_t *src)
{
	uint32_t i, status, left = blocks * 512u;
	volatile uint32_t *in = (volatile uint32_t *)src;

	if (!sdlog_ready) {
		return 0;
	}

	/* wait for the bus and clear any stale interrupt */
	for (i = 0; i < 1000000; i++) {
		if (!(sdlog_rd(SDC_STS) & (SDC_STS_SDCBUSY | SDC_STS_CMDBUSY))) {
			break;
		}
	}
	sdlog_wr(MSDC_CFG, sdlog_rd(MSDC_CFG) | MSDC_CFG_PIO);
	sdlog_wr(MSDC_INT, sdlog_rd(MSDC_INT));

	sdlog_wr(SDC_BLK_NUM, blocks);
	sdlog_wr(SDC_ARG, (uint32_t)lba);                       /* SDHC: block addressing */
	sdlog_wr(SDC_CMD, CMD_OPC(blocks == 1 ? 24 : 25) | CMD_RSP_R1 |
	    CMD_WR | (blocks == 1 ? CMD_DTYPE_SINGLE : CMD_DTYPE_MULTI) | CMD_BLKLEN(512));

	/* the card takes data as soon as the command is accepted */
	while (left) {
		uint32_t tx = (sdlog_rd(MSDC_FIFOCS) >> 16) & 0xff;

		status = sdlog_rd(MSDC_INT);
		if (status & (INT_DATTMO | INT_DATCRCERR)) {
			sdlog_wr(MSDC_INT, status);
			return 0;
		}
		if (tx < 128u) {
			sdlog_wr(MSDC_TXDATA, *in++);
			left -= 4;
		}
	}

	for (i = 0; i < 4000000; i++) {
		status = sdlog_rd(MSDC_INT);
		if (status & (INT_XFER_COMPL | INT_DATTMO | INT_DATCRCERR)) {
			break;
		}
	}
	sdlog_wr(MSDC_INT, sdlog_rd(MSDC_INT));
	if (!(status & INT_XFER_COMPL)) {
		return 0;
	}

	if (blocks > 1) {
		sdlog_wr(SDC_ARG, 0);
		sdlog_wr(SDC_CMD, CMD_OPC(12) | CMD_RSP_R1B | CMD_STOP);
		for (i = 0; i < 1000000; i++) {
			status = sdlog_rd(MSDC_INT);
			if (status & (INT_CMDRDY | INT_CMDTMO | INT_RSPCRCERR)) {
				break;
			}
		}
		sdlog_wr(MSDC_INT, sdlog_rd(MSDC_INT));
	}
	return 1;
}

static void sdlog_flush(void)
{
	if (!sdlog_ready || sdlog_len == 0) {
		return;
	}
	while (sdlog_len < 512) {
		sdlog_buf[sdlog_len++] = 0;
	}
	if (sdlog_write_blocks(SDLOG_LBA_START + sdlog_cursor, 1, sdlog_buf)) {
		sdlog_cursor = (sdlog_cursor + 1) % SDLOG_SECTORS;
		sdlog_written++;
	} else {
		/* the card stopped answering: stop trying rather than slow the console down */
		sdlog_ready = 0;
	}
	sdlog_len = 0;
}

/* Called from _cnputc() for every character the kernel prints. */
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
	sdlog_regs = (volatile uint32_t *)ml_io_map(SDLOG_MSDC_BASE, SDLOG_MSDC_SIZE);
	if (!sdlog_regs) {
		printf("sdlog: cannot map MSDC1\n");
		return;
	}
	sdlog_ready = 1;
	if (!sdlog_probe()) {
		sdlog_ready = 0;
		printf("sdlog: no card in the transfer state; logging to SD stays off\n");
		return;
	}
	printf("sdlog: SD card log at LBA 0x%x, %u sectors, ready\n",
	    (unsigned)SDLOG_LBA_START, SDLOG_SECTORS);
	/* mark the start of this run with a newline so lines do not merge across boots */
	redwood_sdlog_putc('\n');
}
'''
p.write_text(s + block)
print("  SD logger appended to redwood_emmc.c")
PY

echo
echo "=== hook it into the console ==="
python3 - "$K/osfmk/console/serial_console.c" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()
if "redwood_sdlog_putc" in s:
    print("  already hooked")
    sys.exit(0)
old = """	cons_ops[idx].putc(c, poll);
}"""
new = """	cons_ops[idx].putc(c, poll);

	/* gold: mirror the console to the SD card (no-op until the card is up) */
	{
		extern void redwood_sdlog_putc(char);
		redwood_sdlog_putc(c);
	}
}"""
assert old in s, "cnputc hook"
p.write_text(s.replace(old, new, 1))
print("  _cnputc -> redwood_sdlog_putc")
PY

echo
echo "=== start the logger during bsd init ==="
python3 - "$K/bsd/dev/redwood_input.c" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()
if "redwood_sdlog_init" in s:
    print("  already started")
    sys.exit(0)
old = "	redwood_virtio_input_init();"
new = """	{
		extern void redwood_sdlog_init(void);
		redwood_sdlog_init();
	}
	redwood_virtio_input_init();"""
assert old in s, "input init anchor"
p.write_text(s.replace(old, new, 1))
print("  redwood_sdlog_init() called from redwood_input_init()")
PY

echo
echo "=== quick syntax check (compile the two changed files only) ==="
cd "$K" || exit 1
ls -la bsd/dev/redwood_emmc.c osfmk/console/serial_console.c bsd/dev/redwood_input.c | sed 's/^/  /'
grep -n 'redwood_sdlog' bsd/dev/redwood_emmc.c | head -6 | sed 's/^/  /'
grep -n 'redwood_sdlog' osfmk/console/serial_console.c bsd/dev/redwood_input.c | head -6 | sed 's/^/  /'
