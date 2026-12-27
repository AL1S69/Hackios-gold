/*
 * Powering the SD slot on gold: the card's rails are two MT6360 LDOs (vmmc = LDO5,
 * vqmmc = LDO3), and MT6360 is an I2C part on I2C5 -- not one of the main PMIC's PWRAP
 * regulators. LK must talk to MT6360 (it is the charger PMIC), so I2C5 and its pins are
 * already set up when this runs; all that is missing is the two rails being switched on.
 *
 * MT6360's register write is not a plain I2C register write: the frame is
 *     [reg(6 bits)] [value] [crc8] [0x00 dummy]
 * with CRC-8, MSB first, polynomial 0x07, initial value 0 over the first three bytes
 * (address<<1 included). This follows the vendor driver:
 *   drivers/regulator/mt6360-regulator.c  (mt6360_regulator_reg_write / _reg_read)
 *   drivers/i2c/busses/i2c-mt65xx.c       (mt6873 register map, "v2")
 */
#ifndef MT6360_PWR_H
#define MT6360_PWR_H

#include <stdint.h>

/* ---- I2C5 (mediatek,mt6873-i2c), register map v2 ---- */
#define I2C5_BASE            0x11e01000ULL
#define I2C_DATA_PORT        0x00
#define I2C_SLAVE_ADDR       0x04
#define I2C_INTR_MASK        0x08
#define I2C_INTR_STAT        0x0c
#define I2C_CONTROL          0x10
#define I2C_TRANSFER_LEN     0x14
#define I2C_TRANSAC_LEN      0x18
#define I2C_DELAY_LEN        0x1c
#define I2C_TIMING           0x20
#define I2C_START            0x24
#define I2C_EXT_CONF         0x28
#define I2C_IO_CONFIG        0x34
#define I2C_FIFO_ADDR_CLR    0x38
#define I2C_TRANSFER_LEN_AUX 0x44
#define I2C_CLOCK_DIV        0x48
#define I2C_SOFTRESET        0x50
#define I2C_FIFO_STAT        0xf4

#define I2C_CONTROL_RS              (1u << 1)
#define I2C_CONTROL_DMA_EN          (1u << 2)
#define I2C_CONTROL_DIR_CHANGE      (1u << 4)
#define I2C_CONTROL_ACKERR_DET_EN   (1u << 5)
#define I2C_CONTROL_TRANSFER_LEN_CHANGE (1u << 6)
#define I2C_START_TRANSAC           (1u << 0)
#define I2C_INTR_TRANSAC_COMP       (1u << 0)
#define I2C_INTR_HS_NACKERR         (1u << 2)

/* ---- MT6360 ---- */
#define MT6360_LDO_ADDR      0x64          /* 7-bit: the LDO block */
#define MT6360_LDO3_EN       0x05
#define MT6360_LDO3_CTRL3    0x09
#define MT6360_LDO5_EN       0x0b
#define MT6360_LDO5_CTRL0    0x0c
#define MT6360_LDO5_CTRL3    0x0f
#define MT6360_EN_BIT        0x40          /* EN_CTRL2 bit 6 */
#define MT6360_SDCARD_DET    (1u << 6)     /* LDO5_CTRL0 bit 6 */

/* vsel from the vendor's linear ranges */
#define MT6360_VSEL_1800MV   0x3a          /* LDO3 ranges1: (1800000, 0x3a..0x40) */
#define MT6360_VSEL_3300MV3  0xd0          /* LDO3 ranges1: (3300000, 0xd0..0xd9) */
#define MT6360_VSEL_3300MV5  0x50          /* LDO5 ranges2: (3300000, 0x50..0x59) */

/* What the rails read back as, for the caller to print (this header is included before the
 * loader's print helpers are defined, so it cannot print by itself). */
static uint8_t mt6360_ldo5_en, mt6360_ldo5_vsel, mt6360_ldo3_en, mt6360_ldo3_vsel;

struct mt6360_err {
	const char *what;
	uint32_t status;
};

static struct mt6360_err mt6360_last;

static int mt6360_fail(const char *what, uint32_t status)
{
	mt6360_last.what = what;
	mt6360_last.status = status;
	return 0;
}

static uint32_t i2c5_rd(uint32_t off) { return *(volatile uint32_t *)((uintptr_t)I2C5_BASE + off); }
static void i2c5_wr(uint32_t off, uint32_t v) { *(volatile uint32_t *)((uintptr_t)I2C5_BASE + off) = v; }

/* CRC-8, MSB first, polynomial 0x07, init 0 -- what crc8_populate_msb(table, 0x7) computes. */
static uint8_t mt6360_crc8(const uint8_t *p, uint32_t n)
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

/*
 * One transfer on I2C5: write WR_LEN bytes, then (if RD_LEN) a repeated start and RD_LEN bytes
 * back. Returns 1 on success. Uses the FIFO; interrupts are polled, since none are wired here.
 */
static int i2c5_xfer(uint8_t addr7, const uint8_t *wr, uint32_t wr_len,
    uint8_t *rd, uint32_t rd_len)
{
	uint32_t st, spin;

	/* FIFO mode, push-pull pads, no HS, no direction change unless asked for */
	i2c5_wr(I2C_CONTROL, 0);
	i2c5_wr(I2C_EXT_CONF, 0);
	i2c5_wr(I2C_IO_CONFIG, 0);                 /* gold's bus is push-pull */
	i2c5_wr(I2C_FIFO_ADDR_CLR, 1);
	i2c5_wr(I2C_INTR_STAT, i2c5_rd(I2C_INTR_STAT));   /* clear stale */

	i2c5_wr(I2C_DELAY_LEN, 0x02);
	i2c5_wr(I2C_TRANSAC_LEN, rd_len ? 2 : 1);
	i2c5_wr(I2C_TRANSFER_LEN, wr_len);
	i2c5_wr(I2C_TRANSFER_LEN_AUX, rd_len);
	if (rd_len) {
		i2c5_wr(I2C_CONTROL, I2C_CONTROL_RS | I2C_CONTROL_DIR_CHANGE |
		    I2C_CONTROL_TRANSFER_LEN_CHANGE | I2C_CONTROL_ACKERR_DET_EN);
	} else {
		i2c5_wr(I2C_CONTROL, I2C_CONTROL_ACKERR_DET_EN);
	}
	i2c5_wr(I2C_SLAVE_ADDR, (uint32_t)addr7 << 1);

	for (uint32_t i = 0; i < wr_len; i++) {
		i2c5_wr(I2C_DATA_PORT, wr[i]);
	}

	i2c5_wr(I2C_START, I2C_START_TRANSAC);

	for (spin = 0; spin < 2000000; spin++) {
		st = i2c5_rd(I2C_INTR_STAT);
		if (st & I2C_INTR_HS_NACKERR) {
			i2c5_wr(I2C_INTR_STAT, st);
			return mt6360_fail("no acknowledge", st);
		}
		if (st & I2C_INTR_TRANSAC_COMP) {
			break;
		}
	}
	if (spin >= 2000000) {
		return mt6360_fail("transfer timed out", i2c5_rd(I2C_INTR_STAT));
	}
	i2c5_wr(I2C_INTR_STAT, i2c5_rd(I2C_INTR_STAT));

	for (uint32_t i = 0; i < rd_len; i++) {
		for (spin = 0; spin < 2000000 && (i2c5_rd(I2C_FIFO_STAT) & 0xff) == 0; spin++) {
		}
		if (spin >= 2000000) {
			return mt6360_fail("read fifo empty", i2c5_rd(I2C_FIFO_STAT));
		}
		rd[i] = (uint8_t)i2c5_rd(I2C_DATA_PORT);
	}
	i2c5_wr(I2C_FIFO_ADDR_CLR, 1);
	return 1;
}

/*
 * MT6360 register write in its [reg][val][crc][dummy] frame.
 *
 * The CRC is over THREE bytes -- the chip's own address on the wire, then the register and
 * the value: the vendor driver builds chunk[0] = (addr & 0x7f) << 1, chunk[1] = reg,
 * chunk[2] = val and runs crc8 over all three. Leaving the address out (an earlier version
 * of this file did) makes every write fail the chip's check while I2C still ACKs it, which
 * is exactly what the first test showed: the register read back unchanged.
 */
static int mt6360_write(uint8_t reg, uint8_t val)
{
	uint8_t f[4], seed[3];

	seed[0] = (uint8_t)(MT6360_LDO_ADDR << 1);
	seed[1] = (uint8_t)(reg & 0x3f);
	seed[2] = val;
	f[0] = seed[1];
	f[1] = seed[2];
	f[2] = mt6360_crc8(seed, 3);
	f[3] = 0;
	return i2c5_xfer(MT6360_LDO_ADDR, f, 4, NULL, 0);
}

/* MT6360 register read: write the register, read value+crc back. */
static int mt6360_read(uint8_t reg, uint8_t *out)
{
	uint8_t f[1], r[2];
	int ok;

	f[0] = (uint8_t)(reg & 0x3f);
	ok = i2c5_xfer(MT6360_LDO_ADDR, f, 1, r, 2);
	if (ok) {
		*out = r[0];
	}
	return ok;
}

/* Read-modify-write, the way the vendor driver's regmap_update_bits does it: only the
 * masked bits change. A blind write here cleared an unrelated bit that was set (0x80 -> 0x40
 * in the first test), which may well have been the rail's real enable. */
static int mt6360_rmw(uint8_t reg, uint8_t mask, uint8_t val)
{
	uint8_t cur;

	if (!mt6360_read(reg, &cur)) {
		return 0;
	}
	return mt6360_write(reg, (uint8_t)((cur & ~mask) | (val & mask)));
}

/* Switch the SD slot's rails on: vmmc (LDO5) at 3.3 V, vqmmc (LDO3) at the given voltage. */
static int sd_rails_on(void)
{
	uint8_t e5 = 0, e3 = 0, v5 = 0, v3 = 0;

	/* power-cycle VDD first, but only by clearing the enable bit (read-modify-write) */
	mt6360_rmw(MT6360_LDO5_EN, MT6360_EN_BIT, 0);
	dbg_delay_ms(100);
	mt6360_rmw(MT6360_LDO3_EN, MT6360_EN_BIT, 0);
	dbg_delay_ms(20);

	/* vmmc = LDO5 at 3.3 V, then its enable bit, then SDCARD_DET */
	if (!mt6360_write(MT6360_LDO5_CTRL3, MT6360_VSEL_3300MV5)) {
		return 0;
	}
	if (!mt6360_rmw(MT6360_LDO5_EN, MT6360_EN_BIT, MT6360_EN_BIT)) {
		return 0;
	}
	if (!mt6360_rmw(MT6360_LDO5_CTRL0, MT6360_SDCARD_DET, MT6360_SDCARD_DET)) {
		return 0;
	}

	/* vqmmc = LDO3 at 3.3 V for identification */
	if (!mt6360_write(MT6360_LDO3_CTRL3, MT6360_VSEL_3300MV3)) {
		return 0;
	}
	if (!mt6360_rmw(MT6360_LDO3_EN, MT6360_EN_BIT, MT6360_EN_BIT)) {
		return 0;
	}

	dbg_delay_ms(10);

	mt6360_read(MT6360_LDO5_EN, &e5);
	mt6360_read(MT6360_LDO5_CTRL3, &v5);
	mt6360_read(MT6360_LDO3_EN, &e3);
	mt6360_read(MT6360_LDO3_CTRL3, &v3);
	mt6360_ldo5_en = e5;
	mt6360_ldo5_vsel = v5;
	mt6360_ldo3_en = e3;
	mt6360_ldo3_vsel = v3;
	return 1;
}

#endif /* MT6360_PWR_H */
