#!/bin/bash
# MSDC1's pads were never muxed (LK does not use the SD slot), so the card's CMD line was
# floating: every CMD8 came back as RSPCRCERR at every clock divider. Mux pins 125..130 to
# function 1 (MSDC1) using the layout the loader already uses for the touch panel's SPI pads.
set -uo pipefail
G=/home/builder/hakios/gold-hakios
L=$G/mtkloader

python3 - "$L/sd.h" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()

anchor = "struct sd_state {"
add = '''/* ---- pinmux: MTK pads are four bits per pin at GPIO_BASE + 0x300 + 0x10 * (pin / 8) ----
 * (the same layout mtkspi.h uses for the touch pads). gold's SD slot: CLK = 125,
 * CMD = 126, DAT0..3 = 127..130, all function 1 = MSDC1, straight from the device tree's
 * mmc1default: pinmux = <0x8001 0x7f01 0x8101 0x8201 0x7e01>, pins_clk = <0x7d01>. */
#define SD_GPIO_BASE         0x10005000ULL
#define SD_GPIO_MODE_OFF     0x300u
#define SD_PIN_CLK           125u
#define SD_PIN_CMD           126u
#define SD_PIN_DAT0          127u
#define SD_PIN_DAT1          128u
#define SD_PIN_DAT2          129u
#define SD_PIN_DAT3          130u
#define SD_PIN_FUNC_MSDC1    1u

static void sd_pinmux(uint32_t pin, uint32_t func)
{
	uint32_t reg = SD_GPIO_MODE_OFF + 0x10u * (pin / 8u);
	uint32_t shift = (pin % 8u) * 4u;
	uint32_t v = rd32(SD_GPIO_BASE + reg);

	v = (v & ~(0xfu << shift)) | ((func & 0xfu) << shift);
	wr32(SD_GPIO_BASE + reg, v);
}

static void sd_pins_mux(void)
{
	sd_pinmux(SD_PIN_CLK, SD_PIN_FUNC_MSDC1);
	sd_pinmux(SD_PIN_CMD, SD_PIN_FUNC_MSDC1);
	sd_pinmux(SD_PIN_DAT0, SD_PIN_FUNC_MSDC1);
	sd_pinmux(SD_PIN_DAT1, SD_PIN_FUNC_MSDC1);
	sd_pinmux(SD_PIN_DAT2, SD_PIN_FUNC_MSDC1);
	sd_pinmux(SD_PIN_DAT3, SD_PIN_FUNC_MSDC1);
}

'''
assert anchor in s, "sd_state anchor"
s = s.replace(anchor, add + anchor, 1)

# call it at the top of sd_init, printing the mode registers before and after
old = """	/* the controller in PIO mode; the clock and pins come from LK */
	msdc_pio_mode();"""
new = """	/* the pads first: LK leaves the SD slot's pins unmuxed, and an unmuxed CMD line reads
	 * back as a bad-CRC "response" at every clock, which is exactly what the first sweep saw */
	{
		uint32_t r15 = SD_GPIO_BASE + SD_GPIO_MODE_OFF + 0x10u * 15u;   /* pins 120..127 */
		uint32_t r16 = SD_GPIO_BASE + SD_GPIO_MODE_OFF + 0x10u * 16u;   /* pins 128..135 */

		out("  SD pads: mode[120..127] ");
		out_hex(rd32(r15));
		out(" mode[128..135] ");
		out_hex(rd32(r16));
		sd_pins_mux();
		out(" -> ");
		out_hex(rd32(r15));
		out(" ");
		out_hex(rd32(r16));
		out("\\n");
	}

	/* the controller in PIO mode; the clock comes from LK */
	msdc_pio_mode();"""
assert old in s, "sd_init head"
s = s.replace(old, new, 1)
p.write_text(s)
print("  pinmux added to sd_init")
PY

echo
echo "=== build ==="
cd "$L" || exit 1
LD_LLD=$(command -v ld.lld) ./build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_CORES=1 -DMSDC_TEST=1 2>&1 | tail -4 | sed 's/^/  /'
ls -la mtkloader.bin | sed 's/^/  /'
