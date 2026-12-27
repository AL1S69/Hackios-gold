/*
 * The touch screen of the Redmi Note 13 5G (gold): a Goodix GT9916R on SPI4 of the MT6833, as a
 * source of touches for /dev/redwood-touch (sys/redwood_input.h). Boot-arg touchscreen=4.
 *
 * Two things are borrowed from the drivers beside this one, since neither phone's code works here
 * as a whole:
 *
 *   transport  redwood_tcm.c talks to its OmniVision chip over the same MediaTek SPI controller --
 *              mapped here directly, FIFO only, polled, no clock or pin framework in this kernel.
 *              The register layout is Linux's drivers/spi/spi-mt65xx.c for "mediatek,mt6765-spi",
 *              which is what gold's own device tree calls this controller too.
 *   chip       redwood_goodix.c carries the Goodix protocol: an address read with 0xf1 and a write
 *              with 0xf0, a 16-bit sum at the end of every block, and the report whose header says
 *              how many fingers follow. Its bus half is Qualcomm's (GENI, RPMh, TLMM) and is not
 *              used here at all.
 *
 * The one thing that needs care is that the controller's FIFO holds 32 bytes while a Goodix read is
 * command-first and must reach the chip's answer in the same chip-select cycle. Gold's chip is
 * addressed, though, so a long read is taken in slices of 24 bytes, each its own read command at a
 * later address: the chip has no opinion about where a read stops, and the block's checksum is over
 * the bytes, which come back the same either way.
 *
 * Power: avdd is LDO2 ("vtp", 3.3 V) of the MT6360, the charger PMIC on I2C5 -- not one of the main
 * PMIC's PWRAP regulators, and its register write is not a plain one: the frame is [reg(6 bits)]
 * [value] [crc8] [dummy], the checksum over address, register and value, as mt6360_pwr.h in the
 * loader does it for the SD card's rails. iovdd is GPIO138 and the chip's reset is GPIO15; the
 * interrupt line, low while a report waits, is GPIO14.
 *
 * The chip keeps its firmware in RAM, so a reset leaves it in its ROM bootloader, which says nothing
 * about touches until somebody sends it an image. That is the loader's job (as it is for the
 * OmniVision in redwood_tcm.c): by the time this runs the chip is expected to be up and reporting.
 * When it is not, the first read here says so and names what the chip did answer, and this driver
 * stays out of the way rather than reading a chip that has nothing to say.
 */
#include <kern/clock.h>
#include <kern/thread.h>
#include <libkern/libkern.h>
#include <mach/mach_types.h>
#include <pexpert/pexpert.h>
#include <sys/redwood_input.h>
#include <sys/systm.h>
#include <vm/vm_kern.h>

extern vm_offset_t ml_io_map(vm_offset_t phys_addr, vm_size_t size);

/* ---- the pieces of gold this driver reaches --------------------------------------------------- */

#define SPI4_PHYS       0x11018000
#define I2C5_PHYS       0x11e01000
#define GPIO_PHYS       0x10005000

static vm_offset_t spi, i2c, gpio;

static inline uint32_t
rd(vm_offset_t base, uint32_t at)
{
	return *(volatile uint32_t *)(base + at);
}

static inline void
wr(vm_offset_t base, uint32_t at, uint32_t value)
{
	*(volatile uint32_t *)(base + at) = value;
}

/* ---- GPIO: banks of 32 pins, four bits of function each in MODE<n> ----------------------------- */

#define GPIO_DIR_SET(bank)       (0x000u + 0x10u * (bank) + 0x4u)
#define GPIO_DIR_CLR(bank)       (0x000u + 0x10u * (bank) + 0x8u)
#define GPIO_DOUT_SET(bank)      (0x100u + 0x10u * (bank) + 0x4u)
#define GPIO_DOUT_CLR(bank)      (0x100u + 0x10u * (bank) + 0x8u)
#define GPIO_DIN(bank)           (0x200u + 0x10u * (bank))
#define GPIO_MODE(pin)           (0x300u + 0x10u * ((pin) / 8))
#define GPIO_MODE_SHIFT(pin)     (((pin) % 8) * 4)

#define PIN_IRQ         14              /* low while the chip has a report */
#define PIN_RESET       15              /* low holds the chip in reset */
#define PIN_IOVDD       138             /* the chip's I/O supply, an always-on regulator behind a switch */

static void
gpio_output(uint32_t pin, bool high)
{
	uint32_t bank = pin / 32, bit = 1u << (pin % 32);

	wr(gpio, GPIO_MODE(pin), (rd(gpio, GPIO_MODE(pin)) & ~(0xfu << GPIO_MODE_SHIFT(pin))) |
	    (0u << GPIO_MODE_SHIFT(pin)));
	wr(gpio, GPIO_DIR_SET(bank), bit);
	wr(gpio, high ? GPIO_DOUT_SET(bank) : GPIO_DOUT_CLR(bank), bit);
	__asm__ volatile ("dsb sy");
}

static void
gpio_input(uint32_t pin)
{
	uint32_t bank = pin / 32, bit = 1u << (pin % 32);

	wr(gpio, GPIO_MODE(pin), rd(gpio, GPIO_MODE(pin)) & ~(0xfu << GPIO_MODE_SHIFT(pin)));
	wr(gpio, GPIO_DIR_CLR(bank), bit);
	__asm__ volatile ("dsb sy");
}

static inline bool
pin_get(uint32_t pin)
{
	return (rd(gpio, GPIO_DIN(pin / 32)) >> (pin % 32)) & 1u;
}

/* ---- the MT6360's LDO2, the panel's avdd ------------------------------------------------------ */

#define MT6360_LDO_ADDR     0x64
#define MT6360_LDO2_EN      0x11        /* 0x211 with the page bit masked off, as the frame allows */
#define MT6360_LDO2_VSEL    0x15        /* 0x215 */
#define MT6360_EN_BIT       0x40        /* EN_CTRL2 bit 6 */
#define MT6360_VSEL_3300MV  0xd0        /* ranges2: (3300000, 0xd0..0xd9) -- gold's device tree says 3.3 V */

#define I2C_DATA_PORT        0x00
#define I2C_SLAVE_ADDR       0x04
#define I2C_INTR_STAT        0x0c
#define I2C_CONTROL          0x10
#define I2C_TRANSFER_LEN     0x14
#define I2C_TRANSAC_LEN      0x18
#define I2C_DELAY_LEN        0x1c
#define I2C_START            0x24
#define I2C_EXT_CONF         0x28
#define I2C_IO_CONFIG        0x34
#define I2C_FIFO_ADDR_CLR    0x38
#define I2C_TRANSFER_LEN_AUX 0x44
#define I2C_FIFO_STAT        0xf4

#define I2C_CONTROL_RS              (1u << 1)
#define I2C_CONTROL_DIR_CHANGE      (1u << 4)
#define I2C_CONTROL_ACKERR_DET_EN   (1u << 5)
#define I2C_CONTROL_TRANSFER_LEN_CHANGE (1u << 6)
#define I2C_START_TRANSAC           (1u << 0)
#define I2C_INTR_TRANSAC_COMP       (1u << 0)
#define I2C_INTR_HS_NACKERR         (1u << 2)

static uint8_t
mt6360_crc8(const uint8_t *p, uint32_t n)
{
	uint8_t crc = 0;

	for (uint32_t i = 0; i < n; i++) {
		crc ^= p[i];
		for (int b = 0; b < 8; b++) {
			crc = (uint8_t)((crc & 0x80) ? (crc << 1) ^ 0x07 : (crc << 1));
		}
	}
	return crc;
}

static bool
i2c5_xfer(uint8_t addr7, const uint8_t *tx, uint32_t tx_len, uint8_t *rx, uint32_t rx_len)
{
	uint32_t spin;

	wr(i2c, I2C_CONTROL, 0);
	wr(i2c, I2C_EXT_CONF, 0);
	wr(i2c, I2C_IO_CONFIG, 0);
	wr(i2c, I2C_FIFO_ADDR_CLR, 1);
	wr(i2c, I2C_INTR_STAT, rd(i2c, I2C_INTR_STAT));

	wr(i2c, I2C_DELAY_LEN, 0x02);
	wr(i2c, I2C_TRANSAC_LEN, rx_len ? 2 : 1);
	wr(i2c, I2C_TRANSFER_LEN, tx_len);
	wr(i2c, I2C_TRANSFER_LEN_AUX, rx_len);
	wr(i2c, I2C_CONTROL, rx_len ?
	    (I2C_CONTROL_RS | I2C_CONTROL_DIR_CHANGE | I2C_CONTROL_TRANSFER_LEN_CHANGE |
	    I2C_CONTROL_ACKERR_DET_EN) : I2C_CONTROL_ACKERR_DET_EN);
	wr(i2c, I2C_SLAVE_ADDR, (uint32_t)addr7 << 1);
	for (uint32_t i = 0; i < tx_len; i++) {
		wr(i2c, I2C_DATA_PORT, tx[i]);
	}
	wr(i2c, I2C_START, I2C_START_TRANSAC);

	for (spin = 0; spin < 2000000; spin++) {
		uint32_t st = rd(i2c, I2C_INTR_STAT);

		if (st & I2C_INTR_HS_NACKERR) {
			wr(i2c, I2C_INTR_STAT, st);
			return false;
		}
		if (st & I2C_INTR_TRANSAC_COMP) {
			break;
		}
	}
	if (spin >= 2000000) {
		return false;
	}
	wr(i2c, I2C_INTR_STAT, rd(i2c, I2C_INTR_STAT));
	for (uint32_t i = 0; i < rx_len; i++) {
		for (spin = 0; spin < 2000000 && (rd(i2c, I2C_FIFO_STAT) & 0xff) == 0; spin++) {
		}
		if (spin >= 2000000) {
			return false;
		}
		rx[i] = (uint8_t)rd(i2c, I2C_DATA_PORT);
	}
	wr(i2c, I2C_FIFO_ADDR_CLR, 1);
	return true;
}

static bool
mt6360_write(uint8_t reg, uint8_t value)
{
	uint8_t frame[4], seed[3];

	seed[0] = (uint8_t)(MT6360_LDO_ADDR << 1);
	seed[1] = (uint8_t)(reg & 0x3f);
	seed[2] = value;
	frame[0] = seed[1];
	frame[1] = seed[2];
	frame[2] = mt6360_crc8(seed, 3);
	frame[3] = 0;
	return i2c5_xfer(MT6360_LDO_ADDR, frame, sizeof(frame), NULL, 0);
}

static bool
mt6360_read(uint8_t reg, uint8_t *out)
{
	uint8_t f[1], r[2];

	f[0] = (uint8_t)(reg & 0x3f);
	if (!i2c5_xfer(MT6360_LDO_ADDR, f, 1, r, 2)) {
		return false;
	}
	*out = r[0];
	return true;
}

/* Only the masked bits change: a blind write here switches off bits it was not asked about. */
static bool
mt6360_rmw(uint8_t reg, uint8_t mask, uint8_t value)
{
	uint8_t current;

	if (!mt6360_read(reg, &current)) {
		return false;
	}
	return mt6360_write(reg, (uint8_t)((current & ~mask) | (value & mask)));
}

static void
touch_power_on(void)
{
	mt6360_rmw(MT6360_LDO2_EN, MT6360_EN_BIT, 0);
	delay(2000);
	mt6360_write(MT6360_LDO2_VSEL, MT6360_VSEL_3300MV);
	mt6360_rmw(MT6360_LDO2_EN, MT6360_EN_BIT, MT6360_EN_BIT);
	delay(2000);
	gpio_output(PIN_IOVDD, true);
	delay(2000);
	gpio_output(PIN_RESET, false);
	delay(10000);
	gpio_output(PIN_RESET, true);
	delay(100000);
}

/* ---- the SPI controller ----------------------------------------------------------------------- */

#define SPI_CFG0        0x00
#define SPI_CFG1        0x04
#define SPI_TX_DATA     0x10
#define SPI_RX_DATA     0x14
#define SPI_CMD         0x18
#define SPI_STATUS0     0x1c
#define SPI_PAD_SEL     0x24
#define SPI_CFG2        0x28

#define SPI_CMD_ACT     (1u << 0)
#define SPI_CMD_RST     (1u << 2)
#define SPI_CMD_CPHA    (1u << 8)
#define SPI_CMD_CPOL    (1u << 9)
#define SPI_CMD_TXMSBF  (1u << 12)
#define SPI_CMD_RXMSBF  (1u << 13)
#define SPI_STATUS0_DONE (1u << 0)
#define SPI_FIFO_BYTES  32

/*
 * The clock's halves live in CFG2 on this generation of the controller -- Linux calls it "enhance
 * timing" -- and each field is stored one less than the ticks it counts. Two ticks a half-period
 * off the 26 MHz crystal is 6.5 MHz, under the 8 the chip's device tree allows.
 */
#define SPI_TICKS       2

static void
spi_setup(void)
{
	wr(spi, SPI_CMD, SPI_CMD_RST);
	wr(spi, SPI_CMD, 0);
	wr(spi, SPI_CFG2, ((SPI_TICKS - 1) << 0) | ((SPI_TICKS - 1) << 16));
	wr(spi, SPI_CFG0, ((SPI_TICKS - 1) << 0) | ((SPI_TICKS - 1) << 16));
	wr(spi, SPI_PAD_SEL, 0);                /* pad group 0, as the device tree's pad-select says */
}

/* One chip-select cycle: `length` bytes out of tx (0xff where tx is NULL) and as many in. */
static bool
spi_xfer(const uint8_t *tx, uint8_t *rx, uint32_t length)
{
	uint32_t words = (length + 3) / 4;

	if (length == 0 || length > SPI_FIFO_BYTES) {
		return false;
	}
	spi_setup();
	wr(spi, SPI_CMD, SPI_CMD_CPHA | SPI_CMD_CPOL | SPI_CMD_TXMSBF | SPI_CMD_RXMSBF);
	wr(spi, SPI_CFG1, ((length - 1) << 16) | ((SPI_TICKS - 1) << 0));
	for (uint32_t word = 0; word < words; word++) {
		uint32_t value = 0;

		for (uint32_t byte = 0; byte < 4; byte++) {
			uint32_t at = word * 4 + byte;

			value |= (uint32_t)(tx && at < length ? tx[at] : 0xff) << (8 * byte);
		}
		wr(spi, SPI_TX_DATA, value);
	}
	wr(spi, SPI_CMD, rd(spi, SPI_CMD) | SPI_CMD_ACT);
	for (uint32_t spin = 0; !(rd(spi, SPI_STATUS0) & SPI_STATUS0_DONE); spin++) {
		if (spin > 2000000) {
			return false;
		}
	}
	for (uint32_t word = 0; word < words; word++) {
		uint32_t value = rd(spi, SPI_RX_DATA);

		for (uint32_t byte = 0; byte < 4; byte++) {
			uint32_t at = word * 4 + byte;

			if (rx && at < length) {
				rx[at] = (uint8_t)(value >> (8 * byte));
			}
		}
	}
	return true;
}

/* ---- the Goodix GT9916R ----------------------------------------------------------------------- */

/*
 * An address read is 0xf1, the address big-endian, three bytes of 0xff to clock the answer out, and
 * the answer; a write is 0xf0, the address, then the bytes. Every block ends in the 16-bit sum of
 * its bytes, least significant first.
 */
#define GOODIX_READ_CMD         0xf1
#define GOODIX_WRITE_CMD        0xf0
#define GOODIX_CMD_BYTES        8       /* the command, the address and the three bytes after it */
#define GOODIX_WRITE_HEAD       5       /* the command and the address */
#define GOODIX_SLICE_DATA       24      /* GOODIX_CMD_BYTES + 24 = the FIFO's 32 */
#define GOODIX_WRITE_SLICE      27      /* GOODIX_WRITE_HEAD + 27 = 32 */

#define GOODIX_FW_VERSION       0x10014         /* 28 bytes */
#define GOODIX_IC_INFO          0x10070         /* a 16-bit length, then that many bytes */
#define GOODIX_MAX_READ         1024
#define GOODIX_MAX_TOUCHES      10
#define GOODIX_STATUS_TOUCH     0x80
#define GOODIX_STATUS_REQUEST   0x40
#define GOODIX_REQUEST_RESET    3

static uint8_t scratch[GOODIX_CMD_BYTES + GOODIX_MAX_READ];
static uint32_t touch_address, command_address;
static uint32_t max_x = 1080, max_y = 2400;     /* gold: 1080 x 2400, the device tree in sixteenths */
static uint32_t flip;                           /* boot-arg touch_flip: 1 mirrors x, 2 mirrors y */
static uint32_t reports, touches, reads_failed, bad_reports;

static bool
goodix_read(uint32_t address, uint8_t *data, uint32_t length)
{
	uint32_t at = 0;

	while (at < length) {
		uint32_t want = length - at > GOODIX_SLICE_DATA ? GOODIX_SLICE_DATA : length - at;

		scratch[0] = GOODIX_READ_CMD;
		scratch[1] = (uint8_t)((address + at) >> 24);
		scratch[2] = (uint8_t)((address + at) >> 16);
		scratch[3] = (uint8_t)((address + at) >> 8);
		scratch[4] = (uint8_t)(address + at);
		scratch[5] = scratch[6] = scratch[7] = 0xff;
		memset(scratch + GOODIX_CMD_BYTES, 0, want);
		if (!spi_xfer(scratch, scratch, GOODIX_CMD_BYTES + want)) {
			reads_failed++;
			return false;
		}
		memcpy(data + at, scratch + GOODIX_CMD_BYTES, want);
		at += want;
	}
	return true;
}

static bool
goodix_write(uint32_t address, const uint8_t *data, uint32_t length)
{
	uint32_t at = 0;

	while (at < length) {
		uint32_t want = length - at > GOODIX_WRITE_SLICE ? GOODIX_WRITE_SLICE : length - at;

		scratch[0] = GOODIX_WRITE_CMD;
		scratch[1] = (uint8_t)((address + at) >> 24);
		scratch[2] = (uint8_t)((address + at) >> 16);
		scratch[3] = (uint8_t)((address + at) >> 8);
		scratch[4] = (uint8_t)(address + at);
		memcpy(scratch + GOODIX_WRITE_HEAD, data + at, want);
		if (!spi_xfer(scratch, NULL, GOODIX_WRITE_HEAD + want)) {
			reads_failed++;
			return false;
		}
		at += want;
	}
	return true;
}

/* The chip's blocks end in the 16-bit sum of their bytes; all zeros or all ones is no answer. */
static bool
goodix_checksum_ok(const uint8_t *data, uint32_t length)
{
	uint32_t sum = 0;
	bool blank = true;

	if (length < 2) {
		return false;
	}
	for (uint32_t i = 0; i < length - 2; i++) {
		sum += data[i];
		blank &= data[i] == 0 || data[i] == 0xff;
	}
	return !blank && (uint16_t)sum == (uint16_t)(data[length - 2] | data[length - 1] << 8);
}

static uint16_t
le16(const uint8_t *p)
{
	return (uint16_t)(p[0] | p[1] << 8);
}

static uint32_t
le32(const uint8_t *p)
{
	return p[0] | p[1] << 8 | p[2] << 16 | (uint32_t)p[3] << 24;
}

/* Is the chip there and running its firmware? Finds where it keeps the touch report. */
static bool
goodix_probe(void)
{
	static uint8_t info[GOODIX_MAX_READ];
	uint8_t version[28];
	uint32_t length, offset;

	if (!goodix_read(GOODIX_FW_VERSION, version, sizeof(version))) {
		printf("goodix: the chip did not answer on SPI4 at all\n");
		return false;
	}
	if (!goodix_checksum_ok(version, sizeof(version))) {
		printf("goodix: no firmware version: %02x %02x %02x %02x %02x %02x %02x %02x ... %02x %02x\n",
		    version[0], version[1], version[2], version[3], version[4], version[5], version[6],
		    version[7], version[26], version[27]);
		printf("goodix: the chip has no image to run -- the loader must send it one before iOS "
		    "starts (as it does for the OmniVision in redwood_tcm.c)\n");
		return false;
	}
	printf("goodix: chip \"%.6s\", firmware \"%.8s\" %02x.%02x.%02x.%02x, sensor %u\n",
	    (const char *)version, (const char *)version + 10, version[18], version[19], version[20],
	    version[21], version[23]);

	if (!goodix_read(GOODIX_IC_INFO, info, 2)) {
		return false;
	}
	length = le16(info);
	if (length < 40 || length >= GOODIX_MAX_READ || !goodix_read(GOODIX_IC_INFO, info, length) ||
	    !goodix_checksum_ok(info, length)) {
		printf("goodix: bad chip description (length %u)\n", length);
		return false;
	}
	/* the length, a version, the features, four counts, then five counted lists of 16-bit numbers */
	offset = 2 + 16 + 10 + 4;
	for (int i = 0; i < 5; i++) {
		if (offset >= length) {
			return false;
		}
		offset += 1 + 2u * info[offset];
	}
	if (offset + 48 + 2 > length) {
		printf("goodix: chip description too short (%u, lists end at %u)\n", length, offset);
		return false;
	}
	touch_address = le32(info + offset + 44);
	command_address = le32(info + offset + 0);
	if (offset + 122 + 20 + 2 <= length) {
		uint16_t x = le16(info + offset + 122 + 16), y = le16(info + offset + 122 + 18);

		if (x && y) {
			/* the chip describes the panel in sixteenths of a pixel */
			max_x = x / 16 ? x / 16 : x;
			max_y = y / 16 ? y / 16 : y;
		}
	}
	printf("goodix: touch report at %#x, command buffer at %#x, coordinates up to %u x %u\n",
	    touch_address, command_address, max_x, max_y);
	return touch_address != 0;
}

/* Which fingers were down in the last report, and where. */
static struct {
	bool down, seen;
	uint32_t x, y;
} contact[GOODIX_MAX_TOUCHES];
static uint32_t shown;

static void
goodix_report(const uint8_t *report, uint32_t count)
{
	for (uint32_t i = 0; i < GOODIX_MAX_TOUCHES; i++) {
		contact[i].seen = false;
	}
	for (uint32_t i = 0; i < count && i < GOODIX_MAX_TOUCHES; i++) {
		const uint8_t *t = report + 8 * i;
		uint32_t id = t[0] >> 4, kind = t[0] & 0xf;
		uint32_t x = le16(t + 2), y = le16(t + 4);
		uint32_t sx, sy;

		if (id >= GOODIX_MAX_TOUCHES || kind == 1 || kind == 3) {
			continue;               /* 1 and 3 are a stylus */
		}
		if (shown < 40) {
			shown++;
			printf("goodix: finger %u at %u, %u (of %u x %u)\n", id, x, y, max_x, max_y);
		}
		touches++;
		sx = x >= max_x ? 65535 : x * 65535 / max_x;
		sy = y >= max_y ? 65535 : y * 65535 / max_y;
		if (flip & 1) {
			sx = 65535 - sx;
		}
		if (flip & 2) {
			sy = 65535 - sy;
		}
		contact[id].seen = true;
		if (!contact[id].down) {
			redwood_touch_post(REDWOOD_TOUCH_DOWN, id, sx, sy);
		} else if (contact[id].x != sx || contact[id].y != sy) {
			redwood_touch_post(REDWOOD_TOUCH_MOVE, id, sx, sy);
		}
		contact[id].down = true;
		contact[id].x = sx;
		contact[id].y = sy;
	}
	/* a finger the report no longer mentions has lifted */
	for (uint32_t id = 0; id < GOODIX_MAX_TOUCHES; id++) {
		if (contact[id].down && !contact[id].seen) {
			contact[id].down = false;
			redwood_touch_post(REDWOOD_TOUCH_UP, id, contact[id].x, contact[id].y);
		}
	}
}

/*
 * Read the report if there is one, and tell the chip it has been read. The header comes first and
 * says how many fingers follow; the fingers are then taken 24 bytes at a time, since the FIFO holds
 * no more than that in one go.
 */
static uint8_t report_buffer[8 + 8 * GOODIX_MAX_TOUCHES + 2];

static void
goodix_poll(void)
{
	const uint8_t zero = 0;
	uint32_t count;

	if (!goodix_read(touch_address, report_buffer, 8) || report_buffer[0] == 0) {
		return;
	}
	reports++;
	count = report_buffer[2] & 0xf;
	if (count > GOODIX_MAX_TOUCHES) {
		count = GOODIX_MAX_TOUCHES;
	}
	if ((report_buffer[0] & GOODIX_STATUS_TOUCH) && count > 0 &&
	    !goodix_read(touch_address + 8, report_buffer + 8, 8 * count + 2)) {
		return;
	}
	goodix_write(touch_address, &zero, 1);
	if (!goodix_checksum_ok(report_buffer, 8)) {
		bad_reports++;
		return;
	}
	if (report_buffer[0] & GOODIX_STATUS_REQUEST) {
		printf("goodix: the chip asks to be reset (%u)\n", report_buffer[2]);
		return;
	}
	if (!(report_buffer[0] & GOODIX_STATUS_TOUCH)) {
		/* no finger of ours: the ones that were down have lifted */
		for (uint32_t id = 0; id < GOODIX_MAX_TOUCHES; id++) {
			if (contact[id].down) {
				contact[id].down = false;
				redwood_touch_post(REDWOOD_TOUCH_UP, id, contact[id].x, contact[id].y);
			}
		}
		return;
	}
	if (count && !goodix_checksum_ok(report_buffer + 8, count * 8 + 2)) {
		bad_reports++;
		return;
	}
	goodix_report(report_buffer, count);
}

/* ---- the thread that watches the interrupt line ----------------------------------------------- */

static void
goodix_thread(__unused void *parameter, __unused wait_result_t result)
{
	uint32_t poll_us = 8000, ticks = 0;

	PE_parse_boot_argn("touch_poll_us", &poll_us, sizeof(poll_us));
	PE_parse_boot_argn("touch_flip", &flip, sizeof(flip));
	if (poll_us < 250 || poll_us > 100000) {
		poll_us = 8000;
	}

	spi = ml_io_map(SPI4_PHYS, 0x1000);
	gpio = ml_io_map(GPIO_PHYS, 0x1000);
	i2c = ml_io_map(I2C5_PHYS, 0x1000);
	if (!spi || !gpio || !i2c) {
		printf("goodix: cannot map the SPI, GPIO or I2C registers\n");
		return;
	}
	gpio_input(PIN_IRQ);
	spi_setup();
	printf("goodix: the interrupt line is looked at every %u us\n", poll_us);

	if (!goodix_probe()) {
		printf("goodix: no touch screen; the driver stays out of the way\n");
		return;
	}

	for (;;) {
		/*
		 * Nothing is read unless the chip asks: reading one with nothing to say puts its side
		 * of the bus out of step, and then the next real report cannot be read either.
		 */
		while (!pin_get(PIN_IRQ)) {
			goodix_poll();
			if (pin_get(PIN_IRQ)) {
				break;
			}
		}
		if (++ticks % (60 * (1000000 / poll_us)) == 0) {
			printf("goodix: so far %u reports and %u finger positions, %u bad, %u reads that "
			    "went wrong; the interrupt line is %s\n", reports, touches, bad_reports,
			    reads_failed, pin_get(PIN_IRQ) ? "idle" : "asserted");
		}
		delay(poll_us);
	}
}

/* MT6833 gold / FT3683G CSOT. No controller firmware or flash writes. */
#define FT_LEN 84u
struct ft_sample { uint32_t active, x[10], y[10]; };
static uint16_t ft_crc(const uint8_t *p, unsigned n)
{
    uint16_t c=0xffff;
    while (n--) {
        c ^= *p++;
        for (unsigned i=0;i<8;i++) c=(c>>1)^((c&1)?0x8408u:0);
    }
    return c;
}
static bool ft_valid(const uint8_t *rx, unsigned n)
{
    return n && n<=FT_LEN && !(rx[3]&0xa0) && ft_crc(rx+7,n)==(rx[7+n]|(rx[8+n]<<8));
}
static bool ft_parse(const uint8_t *b, struct ft_sample *out)
{
    unsigned mode=b[1]>>4, count=b[1]&15, seen=0, active=0;
    struct ft_sample s={0};
    if ((mode!=0 && mode!=2) || count>10 || (mode==2 && !count)) return false;
    for (unsigned i=0;i<(mode==2?count:10u);i++) {
        const uint8_t *q=b+(mode==2?4+8*i:2+6*i);
        unsigned id=q[2]>>4, flag=q[0]>>6;
        if (!mode && id==15) break;
        if (id>=10 || (seen&(1u<<id)) || flag==3) return false;
        seen|=1u<<id;
        if (flag==1) continue;
        unsigned x=((q[0]&15)<<8)|q[1], y=((q[2]&15)<<8)|q[3];
        x=(x<<4)+(mode==2?q[4]>>4:0); y=(y<<4)+(mode==2?q[4]&15:0);
        if (x>17280 || y>38400) return false;
        s.x[id]=x*65535u/17280u; s.y[id]=y*65535u/38400u;
        s.active|=1u<<id; active++;
    }
    if (!seen || (!mode && count!=active)) return false;
    *out=s; return true;
}
#ifndef FT_TEST
extern void redwood_host_keep_add(const char *, ...) __printflike(1,2);
extern void IOSleep(unsigned int);
#define FT_MI 12u
#define FT_MO 13u
#define FT_CLK 97u
#define FT_CS 98u
static inline void ft_pin(unsigned p, bool v)
{
    wr(gpio,v?GPIO_DOUT_SET(p/32):GPIO_DOUT_CLR(p/32),1u<<(p%32));
}
/* Xaga-style mode 0 GPIO transfer: hold CS for the entire 93-byte frame. */
static uint8_t ft_byte(uint8_t tx)
{
    uint8_t rx=0;
    for (int i=7;i>=0;i--) {
        ft_pin(FT_MO,(tx>>i)&1); (void)pin_get(FT_MI);
        ft_pin(FT_CLK,true); (void)pin_get(FT_MI);
        rx=(uint8_t)((rx<<1)|pin_get(FT_MI)); ft_pin(FT_CLK,false);
    }
    return rx;
}
static unsigned ft_crc_errors, ft_status_errors;
static bool ft_read(unsigned reg, uint8_t *data, unsigned n)
{
    uint8_t rx[FT_LEN+9];
    if (!n || n>FT_LEN) return false;
    for (unsigned k=0;k<3;k++) {
        ft_pin(FT_CS,false); delay(1);
        for (unsigned j=0;j<n+9;j++) rx[j]=ft_byte(j==0?reg:j==1?0xa0:j==3?n:0);
        ft_pin(FT_CS,true);delay(150);
        if (ft_valid(rx,n)) {memcpy(data,rx+7,n);return true;}
        if (rx[3]&0xa0) ft_status_errors++; else ft_crc_errors++;
        if (reg==0xa3 && !k) redwood_host_keep_add("G15 ID response status=%02x data=%02x crc=%02x%02x",rx[3],rx[7],rx[9],rx[8]);
    }
    return false;
}
static struct ft_sample ft_last;
static unsigned ft_posted;
static void ft_post(const struct ft_sample *s)
{
    for (unsigned i=0;i<10;i++) {
        unsigned bit=1u<<i;
        if ((ft_last.active&bit) && !(s->active&bit)) {
            redwood_touch_post(REDWOOD_TOUCH_UP,i,ft_last.x[i],ft_last.y[i]);ft_posted++;
        }
    }
    for (unsigned i=0;i<10;i++) if (s->active&(1u<<i)) {
        bool move=(ft_last.active&(1u<<i))!=0;
        if (move && ft_last.x[i]==s->x[i] && ft_last.y[i]==s->y[i]) continue;
        redwood_touch_post(move?REDWOOD_TOUCH_MOVE:REDWOOD_TOUCH_DOWN,i,s->x[i],s->y[i]);
        if (!move && ft_posted<100) redwood_host_keep_add("G15 DOWN id=%u",i);
        ft_posted++;
    }
    ft_last=*s;
}
static void ft_thread(__unused void *param, __unused wait_result_t result)
{
    vm_offset_t bl=ml_io_map(0x11e60000,0x1000),lm=ml_io_map(0x11e20000,0x1000);
    gpio=ml_io_map(GPIO_PHYS,0x1000);
    if (!gpio || !bl || !lm) {redwood_host_keep_add("G15 gpio map failed");return;}
    /* Input enable: MT6833 IES table MI=BL+90 bit11, IRQ=LM+50 bit2. */
    wr(bl,0x94,1u<<11);wr(lm,0x54,1u<<2);
    gpio_input(FT_MI);gpio_input(PIN_IRQ);
    ft_pin(FT_CS,true);gpio_output(FT_CS,true);gpio_output(FT_CLK,false);gpio_output(FT_MO,false);
    ft_pin(PIN_IOVDD,true);gpio_output(PIN_IOVDD,true);IOSleep(2);
    ft_pin(PIN_RESET,true);gpio_output(PIN_RESET,true);IOSleep(120);
    uint8_t hi=0,lo=0,ver=0,b[FT_LEN]; bool found=false;
    for (unsigned t=0;t<6;t++) {
        if (ft_read(0xa3,&hi,1) && ft_read(0x9f,&lo,1) && hi==0x56 && lo==0x72) {found=true;break;}
        if (t==2) {ft_pin(PIN_RESET,false);IOSleep(2);ft_pin(PIN_RESET,true);IOSleep(150);}
        else IOSleep(60);
    }
    if (found) (void)ft_read(0xa6,&ver,1);
    redwood_host_keep_add("G15 FT3683G id=%02x%02x fw=%02x ready=%u irq=%u status=%u crc=%u",hi,lo,ver,found?1u:0u,pin_get(PIN_IRQ)?1u:0u,ft_status_errors,ft_crc_errors);
    if (!found) return;
    unsigned frames=0,bad=0,low=0,miss=0;
    for(unsigned t=1;;t++) {
        IOSleep(ft_last.active?4:5);
        bool irq=!pin_get(PIN_IRQ);
        if (irq) low++;
        if (irq || ft_last.active || t%4==0) {
            struct ft_sample s={0};
            if (ft_read(1,b,FT_LEN) && ft_parse(b,&s)) {ft_post(&s);frames++;miss=0;}
            else {
                bad++;
                if (ft_last.active && ++miss>=26) {struct ft_sample none={0};ft_post(&none);miss=0;}
            }
        }
        if (t==160 || t%5000==0) redwood_host_keep_add("G15 polls=%u irq_low=%u frames=%u bad=%u status=%u crc=%u posted=%u",t,low,frames,bad,ft_status_errors,ft_crc_errors,ft_posted);
    }
}
#endif

void
redwood_gt9916_init(void)
{
	uint32_t which = 0;
	thread_t thread;

	/* 4 is gold; 1 is the other phone's Goodix (Qualcomm bus), 2 its OmniVision, 3 xaga's Novatek. */
	if (!PE_parse_boot_argn("touchscreen", &which, sizeof(which)) || (which != 4 && which != 5)) {
		return;
	}
	if (kernel_thread_start(which == 5 ? ft_thread : goodix_thread, NULL, &thread) == KERN_SUCCESS) {
		thread_deallocate(thread);
	} else {
		printf("goodix: cannot start the thread that reads the touch screen\n");
	}
}
