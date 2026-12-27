/*
 * The SD card in gold's slot (MSDC1 at 0x11240000), ported from U-Boot's
 * drivers/mmc/mtk-sd.c (MediaTek's own driver) with its structure kept:
 *
 *    msdc_init_hw()        controller bring-up: MMC/SD mode, PIO, reset, interrupts, patch bits
 *    msdc_set_mclk()       clock divider (mode 0, CKDIV_EXT, 12-bit divider on this family)
 *    msdc_cmd_is_ready()   wait CMD not busy, and DAT0 free after an R1b
 *    msdc_start_command()  build SDC_CMD, start it, poll MSDC_INT for CMD_INTS_MASK
 *    msdc_cmd_done()       read the response; on failure reset the controller
 *    msdc_pio_read()       drain the FIFO with the data-interrupt checks
 *
 * The card side (CMD0/CMD8/ACMD41/CMD2/CMD3/CMD9/CMD7/CMD16) is U-Boot's mmc core order.
 * The rails come from mt6360_pwr.h and the pads are muxed here, because LK never uses the
 * SD slot: without power and pad function the card cannot answer at all.
 */
#ifndef MTK_SD_H
#define MTK_SD_H

#include <stdint.h>

/* ---- MSDC registers (U-Boot's struct mtk_sd_regs) ---- */
#define MSDC_CFG          0x00
#define MSDC_IOCON        0x04
#define MSDC_PS           0x08
#define MSDC_INT          0x0c
#define MSDC_INTEN        0x10
#define MSDC_FIFOCS       0x14
#define MSDC_TXDATA       0x18
#define MSDC_RXDATA       0x1c
#define SDC_CFG           0x30
#define SDC_CMD           0x34
#define SDC_ARG           0x38
#define SDC_STS           0x3c
#define SDC_RESP0         0x40
#define SDC_RESP1         0x44
#define SDC_RESP2         0x48
#define SDC_RESP3         0x4c
#define SDC_BLK_NUM       0x50
#define MSDC_PATCH_BIT0   0xb0
#define MSDC_PATCH_BIT1   0xb4
#define MSDC_PATCH_BIT2   0xb8

/* MSDC_CFG (U-Boot) */
#define MSDC_CFG_MODE        (1u << 0)
#define MSDC_CFG_CKPDN       (1u << 1)
#define MSDC_CFG_RST         (1u << 2)
#define MSDC_CFG_PIO         (1u << 3)
#define MSDC_CFG_CKSTB       (1u << 7)
#define MSDC_CFG_CKMOD       (0x3u << 16)
#define MSDC_CFG_CKMOD_EXT   (0x3u << 20)
#define MSDC_CFG_CKDIV       (0xffu << 8)
#define MSDC_CFG_CKDIV_EXT   (0xfffu << 8)

/* MSDC_PS */
#define MSDC_PS_DAT0         (1u << 16)

/* MSDC_FIFOCS */
#define MSDC_FIFOCS_CLR      (1u << 31)
#define MSDC_FIFOCS_RXCNT    0xffu

/* MSDC_INT */
#define MSDC_INT_CMDRDY      (1u << 8)
#define MSDC_INT_CMDTMO      (1u << 9)
#define MSDC_INT_RSPCRCERR   (1u << 10)
#define MSDC_INT_XFER_COMPL  (1u << 12)
#define MSDC_INT_DATTMO      (1u << 14)
#define MSDC_INT_DATCRCERR   (1u << 15)

#define CMD_INTS_MASK        (MSDC_INT_CMDRDY | MSDC_INT_RSPCRCERR | MSDC_INT_CMDTMO)
#define DATA_INTS_MASK       (MSDC_INT_XFER_COMPL | MSDC_INT_DATTMO | MSDC_INT_DATCRCERR)

/* SDC_CFG */
#define SDC_CFG_SDIO         (1u << 19)
#define SDC_CFG_SDIOIDE      (1u << 20)
#define SDC_CFG_BUSWIDTH     (0x3u << 16)
#define SDC_CFG_DTOC         0x3u          /* bits [31:24], the field U-Boot sets to 0 */

/* SDC_CMD */
#define SDC_CMD_CMD(c)       ((c) & 0x3f)
#define SDC_CMD_RSPTYP(t)    (((t) & 0x7) << 7)
#define SDC_CMD_DTYPE(t)     (((t) & 0x3) << 11)
#define SDC_CMD_WR           (1u << 13)
#define SDC_CMD_STOP         (1u << 14)
#define SDC_CMD_BLK_LEN(n)   (((n) & 0xfff) << 16)

/* SDC_STS */
#define SDC_STS_SDCBUSY      (1u << 0)
#define SDC_STS_CMDBUSY      (1u << 1)

/* response types, as U-Boot's msdc_cmd_find_resp() numbers them */
#define RSP_NONE             0
#define RSP_R1               1        /* also R5, R6, R7 */
#define RSP_R2               2        /* 136-bit */
#define RSP_R3               3        /* also R4 */
#define RSP_R1B              7

/* command indices */
#define MMC_GO_IDLE_STATE    0
#define SD_SEND_IF_COND      8
#define MMC_ALL_SEND_CID     2
#define SD_SEND_RELATIVE_ADDR 3
#define MMC_SEND_CSD         9
#define MMC_SELECT_CARD      7
#define MMC_SET_BLOCKLEN     16
#define SD_APP_CMD           55
#define SD_APP_SEND_OP_COND  41
#define MMC_READ_SINGLE_BLOCK 17
#define MMC_READ_MULTIPLE_BLOCK 18
#define MMC_STOP_TRANSMISSION 12

#define SD_CMD8_ARG          0x1AAu
#define SD_ACMD41_HCS        0x40000000u
#define SD_ACMD41_VWIN       0x00FF8000u
#define SD_OCR_BUSY          0x80000000u
#define SD_OCR_CCS           0x40000000u

/* ---- pads: MTK pin function is four bits per pin at GPIO_BASE + 0x300 + 0x10 * (pin / 8),
 * the layout mtkspi.h already uses. gold's mmc1default: CLK 125, CMD 126, DAT0..3 127..130,
 * all function 1 (MSDC1). ---- */
#define SD_GPIO_BASE         0x10005000ULL
#define SD_GPIO_MODE_OFF     0x300u
#define SD_PIN_CLK           125u
#define SD_PIN_CMD           126u
#define SD_PIN_DAT0          127u
#define SD_PIN_DAT1          128u
#define SD_PIN_DAT2          129u
#define SD_PIN_DAT3          130u
#define SD_PIN_FUNC_MSDC1    1u

struct sd_host {
	int inited;
	int block_addressed;
	uint32_t rca;
	uint32_t capacity_sectors;
	uint32_t last_resp_type;
	int last_data_write;
	uint32_t mclk;
};

static struct sd_host sdh;

/* ---- small helpers over the loader's register accessors ---- */
static void sd_wr(uint32_t off, uint32_t v) { wr32(msdc_base + off, v); }
static uint32_t sd_rd(uint32_t off) { return rd32(msdc_base + off); }

static int sd_poll_cfg_clear(uint32_t mask, uint32_t limit)
{
	for (uint32_t i = 0; i < limit; i++) {
		if (!(sd_rd(MSDC_CFG) & mask)) {
			return 0;
		}
	}
	return -1;
}

/* U-Boot msdc_reset_hw() */
static void sd_reset_hw(void)
{
	sd_wr(MSDC_CFG, sd_rd(MSDC_CFG) | MSDC_CFG_RST);
	(void)sd_poll_cfg_clear(MSDC_CFG_RST, 1000000);
}

/* U-Boot msdc_fifo_clr() */
static void sd_fifo_clr(void)
{
	sd_wr(MSDC_FIFOCS, sd_rd(MSDC_FIFOCS) | MSDC_FIFOCS_CLR);
	for (uint32_t i = 0; i < 1000000; i++) {
		if (!(sd_rd(MSDC_FIFOCS) & MSDC_FIFOCS_CLR)) {
			break;
		}
	}
}

/*
 * U-Boot msdc_set_mclk(), non-DDR branch: MODE = 0 (use the divider), and for parts with a
 * 12-bit divider the value goes in CKDIV_EXT; the clock is stopped while it is programmed and
 * CKSTB says when the new clock is stable.
 */
static int sd_set_mclk(uint32_t src_hz, uint32_t hz)
{
	uint32_t div, cfg, i;

	if (hz >= (src_hz >> 1)) {
		div = 0;                                    /* sclk = src / 2 */
	} else {
		div = (src_hz + ((hz << 2) - 1)) / (hz << 2);
	}
	if (div > 0xfffu) {
		div = 0xfffu;
	}

	sd_wr(MSDC_CFG, sd_rd(MSDC_CFG) & ~MSDC_CFG_CKPDN);
	cfg = sd_rd(MSDC_CFG);
	cfg &= ~(MSDC_CFG_CKMOD_EXT | MSDC_CFG_CKDIV_EXT);
	cfg |= (div & 0xfffu) << 8;
	sd_wr(MSDC_CFG, cfg);

	for (i = 0; i < 1000000; i++) {
		if (sd_rd(MSDC_CFG) & MSDC_CFG_CKSTB) {
			break;
		}
	}
	sd_wr(MSDC_CFG, sd_rd(MSDC_CFG) | MSDC_CFG_CKPDN);
	sdh.mclk = hz;
	return i < 1000000 ? 0 : -1;
}

/* U-Boot msdc_set_timeout(): just the data-timeout field of SDC_CFG. */
static void sd_set_timeout(void)
{
	uint32_t cfg = sd_rd(SDC_CFG);

	cfg = (cfg & ~(0xffu << 24)) | (0u << 24);
	sd_wr(SDC_CFG, cfg);
}

/* U-Boot msdc_cmd_is_ready() */
static int sd_cmd_is_ready(void)
{
	uint32_t i, reg;

	for (i = 0; i < 20000; i++) {
		if (!(sd_rd(SDC_STS) & SDC_STS_CMDBUSY)) {
			break;
		}
	}
	if (i >= 20000) {
		sd_reset_hw();
		return 0;
	}

	if (sdh.last_resp_type == RSP_R1B || sdh.last_data_write) {
		for (i = 0; i < 1000000; i++) {
			reg = sd_rd(MSDC_PS);
			if (reg & MSDC_PS_DAT0) {
				break;
			}
		}
		if (i >= 1000000) {
			sd_reset_hw();
			return 0;
		}
	}
	return 1;
}

/* U-Boot msdc_cmd_prepare_raw_cmd(), minus the tuning/ACMD special cases on this IP. */
static uint32_t sd_raw_cmd(uint32_t opcode, uint32_t arg, uint32_t rsptyp,
    uint32_t blocks, uint32_t blocksize)
{
	uint32_t dtype = 0, rawcmd = 0;

	/* U-Boot: a data command carries DTYPE 1 (single block) or 2 (multiple). Leaving it 0
	 * means "no data", and a read then waits forever for a FIFO that never fills. */
	if (blocks) {
		dtype = (blocks > 1) ? 2u : 1u;
	}
	rawcmd |= SDC_CMD_CMD(opcode) | SDC_CMD_RSPTYP(rsptyp) |
	    SDC_CMD_BLK_LEN(blocksize) | SDC_CMD_DTYPE(dtype);
	if (opcode == MMC_STOP_TRANSMISSION) {
		rawcmd |= SDC_CMD_STOP;
	}
	(void)arg;
	return rawcmd;
}

/* U-Boot msdc_cmd_done(): read the response, and on a non-CMDRDY event reset the controller. */
static int sd_cmd_done(uint32_t events, uint32_t *resp)
{
	int ret = 0;

	if (!(events & MSDC_INT_CMDRDY)) {
		sd_reset_hw();
		ret = (events & MSDC_INT_CMDTMO) ? -1 : -2;
	}
	sd_wr(MSDC_INT, events & CMD_INTS_MASK);
	return ret;
}

/*
 * U-Boot msdc_start_command(): wait ready, build and start, poll MSDC_INT for the command
 * interrupts, then hand over to msdc_cmd_done(). Returns 0 on success.
 */
static int sd_start_command(uint32_t opcode, uint32_t arg, uint32_t rsptyp,
    uint32_t blocks, uint32_t blocksize, uint32_t *resp)
{
	uint32_t rawcmd, status = 0, i;
	int ret;

	if (!sd_cmd_is_ready()) {
		return -3;
	}
	if ((sd_rd(MSDC_FIFOCS) & MSDC_FIFOCS_RXCNT) ||
	    ((sd_rd(MSDC_FIFOCS) >> 16) & 0xff)) {
		sd_reset_hw();
		sd_fifo_clr();
	}

	sdh.last_resp_type = rsptyp;
	sdh.last_data_write = 0;

	rawcmd = sd_raw_cmd(opcode, arg, rsptyp, blocks, blocksize);

	sd_wr(SDC_BLK_NUM, blocks);
	sd_wr(SDC_ARG, arg);
	sd_wr(SDC_CMD, rawcmd);

	for (i = 0; i < 1000000; i++) {
		status = sd_rd(MSDC_INT);
		if (status & CMD_INTS_MASK) {
			break;
		}
	}
	if (i >= 1000000) {
		status = MSDC_INT_CMDTMO;
	}

	ret = sd_cmd_done(status, NULL);
	if (ret) {
		return ret;
	}

	if (resp) {
		if (rsptyp == RSP_R2) {
			/* 136-bit: U-Boot reads resp[3], [2], [1], [0] in this order */
			resp[0] = sd_rd(SDC_RESP3);
			resp[1] = sd_rd(SDC_RESP2);
			resp[2] = sd_rd(SDC_RESP1);
			resp[3] = sd_rd(SDC_RESP0);
		} else if (rsptyp != RSP_NONE) {
			resp[0] = sd_rd(SDC_RESP0);
		}
	}
	return 0;
}

/* ACMD<n>: CMD55 with the card's RCA, then CMD<n>. */
static int sd_app_cmd(uint32_t acmd, uint32_t arg, uint32_t rsptyp, uint32_t *resp)
{
	int ret = sd_start_command(SD_APP_CMD, sdh.rca << 16, RSP_R1, 0, 0, NULL);

	if (ret) {
		return ret;
	}
	return sd_start_command(acmd, arg, rsptyp, 0, 0, resp);
}

/* U-Boot msdc_set_buswidth() for 4-bit, and nothing else (this bring-up runs 1-bit PIO). */

/* U-Boot msdc_pio_read(), kept as it is there: MSDC_FIFOCS's RXCNT counts 32-bit words,
 * the chunk is capped at the FIFO size (128 entries) and the transfer ends on XFER_COMPL. */
#define SD_FIFO_SIZE    128u
static const char *sd_err;
static unsigned sd_burst;
/* Never widen an RXDATA MMIO access. Combine adjacent words only at the
 * naturally aligned DRAM destination (arm64 little endian, MMU off). */
static inline void sd_drain8(volatile uint32_t *outp)
{
    uint32_t a=sd_rd(MSDC_RXDATA), b=sd_rd(MSDC_RXDATA);
    uint32_t c=sd_rd(MSDC_RXDATA), d=sd_rd(MSDC_RXDATA);
    uint32_t e=sd_rd(MSDC_RXDATA), f=sd_rd(MSDC_RXDATA);
    uint32_t g=sd_rd(MSDC_RXDATA), h=sd_rd(MSDC_RXDATA);
    volatile uint64_t *q=(volatile uint64_t *)(uintptr_t)outp;
    q[0]=a|((uint64_t)b<<32); q[1]=c|((uint64_t)d<<32);
    q[2]=e|((uint64_t)f<<32); q[3]=g|((uint64_t)h<<32);
}

static int sd_pio_read(uint8_t *ptr, uint32_t size)
{
    uint32_t left = size / 4, complete = 0, idle = 0;
    volatile uint32_t *dest = (volatile uint32_t *)ptr;
    if (!size || (size & 3)) return -1;
    for (;;) {
        uint32_t events = sd_rd(MSDC_INT) & DATA_INTS_MASK;
        if (events) sd_wr(MSDC_INT, events);
        if (events & (MSDC_INT_DATCRCERR | MSDC_INT_DATTMO)) {
            sd_err = "CRC or timeout"; return -1;
        }
        complete |= events & MSDC_INT_XFER_COMPL;
        if (left && (sd_rd(MSDC_FIFOCS) & MSDC_FIFOCS_RXCNT) >= SD_FIFO_SIZE) {
            unsigned words = left < 32 ? left : 32;
            if (sd_burst && words==32 && !((uintptr_t)dest&7)) {
                sd_drain8(dest); sd_drain8(dest+8); sd_drain8(dest+16); sd_drain8(dest+24);
                dest+=32;
            } else {
                for (unsigned i=0; i<words; i++) *dest++ = sd_rd(MSDC_RXDATA);
            }
            left -= words; idle = 0;
        } else if (++idle > 2000000u) {
            sd_err = "FIFO/completion stalled"; return -1;
        }
        if (complete && !left) return 0;
    }
}

/* U-Boot msdc_init_hw(): MMC/SD mode, PIO, reset, interrupts, the patch bits it writes, SDIO
 * config and the default data timeout. */
static void sd_init_hw(void)
{
	uint32_t val;

	sd_wr(MSDC_CFG, sd_rd(MSDC_CFG) | MSDC_CFG_MODE);
	sd_wr(MSDC_CFG, sd_rd(MSDC_CFG) | MSDC_CFG_PIO);

	sd_reset_hw();

	/* no GPIO card detect here: LK's PS already says whether a card is in */
	val = sd_rd(MSDC_INT);
	sd_wr(MSDC_INT, val);
	sd_wr(MSDC_INTEN, CMD_INTS_MASK | DATA_INTS_MASK);

	/* U-Boot: MSDC_IOCON = 0, then RSPL per the board's r_smpl (0 here) */
	sd_wr(MSDC_IOCON, 0);
	sd_wr(MSDC_IOCON, sd_rd(MSDC_IOCON) & ~(1u << 0));

	sd_wr(MSDC_PATCH_BIT0, 0x403c0046u);
	sd_wr(MSDC_PATCH_BIT1, 0xffff4089u);

	sd_wr(SDC_CFG, (sd_rd(SDC_CFG) & ~SDC_CFG_BUSWIDTH) | SDC_CFG_SDIO);
	sd_wr(SDC_CFG, sd_rd(SDC_CFG) & ~SDC_CFG_SDIOIDE);
	sd_set_timeout();
}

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

/*
 * Identify the card and leave it selected in transfer state. The clock is not known to this
 * loader (LK's divider is whatever it left), so the identification runs over a small ladder of
 * dividers and stops at the first at which CMD8's 0xAA comes back.
 */
static int sd_init(void)
{
	uint32_t resp[4] = { 0 }, i;
	int ret, found = 0;

	msdc_base = MSDC1_BASE;
	sdh.inited = 0;
	sdh.block_addressed = 0;
	sdh.rca = 0;
	sdh.last_resp_type = 0;
	sdh.last_data_write = 0;

	sd_pins_mux();
	sd_init_hw();

	out("  SD init: cfg ");
	out_hex(sd_rd(MSDC_CFG));
	out(" patch0 ");
	out_hex(sd_rd(MSDC_PATCH_BIT0));
	out("\n");

	/* U-Boot's mmc core order: CMD0, then CMD8 to learn the voltage/version. */
	for (uint32_t step = 0; step < 12 && !found; step++) {
		static const uint32_t divs[12] = { 1, 8, 32, 64, 128, 192, 255, 384, 512, 768, 896, 1023 };
		uint32_t div = divs[step];

		sd_wr(MSDC_CFG, sd_rd(MSDC_CFG) & ~(MSDC_CFG_CKMOD_EXT | MSDC_CFG_CKDIV_EXT));
		sd_wr(MSDC_CFG, sd_rd(MSDC_CFG) | ((div & 0xfffu) << 8));
		for (i = 0; i < 1000000; i++) {
			if (sd_rd(MSDC_CFG) & MSDC_CFG_CKSTB) {
				break;
			}
		}

		ret = sd_start_command(MMC_GO_IDLE_STATE, 0, RSP_NONE, 0, 0, NULL);
		dbg_delay_ms(2);
		ret = sd_start_command(SD_SEND_IF_COND, SD_CMD8_ARG, RSP_R1, 0, 0, resp);

		out("   div ");
		out_dec(div);
		out(" cfg ");
		out_hex(sd_rd(MSDC_CFG));
		out(" cmd8 ");
		if (ret == 0) {
			out_hex(resp[0]);
			if ((resp[0] & 0xfff) == SD_CMD8_ARG) {
				found = 1;
			}
		} else {
			out("err ");
			out_dec((uint32_t)(-ret));
			out(" int ");
			out_hex(sd_rd(MSDC_INT));
		}
		out("\n");
	}
	if (!found) {
		out("  SD: no divider made CMD8 answer with 0xAA\n");
		return 0;
	}
	out("  SD: CMD8 ok, interface condition learned\n");

	/* ACMD41 until the card reports power-up complete. */
	for (i = 0; i < 200; i++) {
		ret = sd_app_cmd(SD_APP_SEND_OP_COND, SD_ACMD41_VWIN | SD_ACMD41_HCS, RSP_R3, resp);
		if (ret) {
			out("  SD: ACMD41 failed, err ");
			out_dec((uint32_t)(-ret));
			out("\n");
			return 0;
		}
		if (resp[0] & SD_OCR_BUSY) {
			break;
		}
		dbg_delay_ms(10);
	}
	if (i >= 200) {
		out("  SD: ACMD41 timed out, OCR ");
		out_hex(resp[0]);
		out("\n");
		return 0;
	}
	sdh.block_addressed = (resp[0] & SD_OCR_CCS) ? 1 : 0;
	out("  SD: OCR ");
	out_hex(resp[0]);
	out(sdh.block_addressed ? " (SDHC)\n" : " (byte addressed)\n");

	/* CMD2 (CID), CMD3 (RCA), CMD9 (CSD), CMD7 (select), CMD16 (block length). */
	if (sd_start_command(MMC_ALL_SEND_CID, 0, RSP_R2, 0, 0, resp)) {
		out("  SD: CMD2 failed\n");
		return 0;
	}
	if (sd_start_command(SD_SEND_RELATIVE_ADDR, 0, RSP_R1, 0, 0, resp)) {
		out("  SD: CMD3 failed\n");
		return 0;
	}
	sdh.rca = resp[0] >> 16;
	out("  SD: rca ");
	out_hex(sdh.rca);
	out("\n");

	if (sd_start_command(MMC_SEND_CSD, sdh.rca << 16, RSP_R2, 0, 0, resp)) {
		out("  SD: CMD9 failed\n");
		return 0;
	}
	{
		uint32_t csd_structure = (resp[0] >> 30) & 0x3u;

		out("  SD: CSD_STRUCTURE ");
		out_dec(csd_structure);
		if (csd_structure == 1) {
			/* CSD v2 C_SIZE = bits [69:48]: resp[1] bits 5:0 are 69:64,
			 * resp[2] bits 31:16 are 63:48. */
			uint32_t c_size = ((resp[1] & 0x3fu) << 16) | ((resp[2] >> 16) & 0xffffu);

			sdh.capacity_sectors = ((uint64_t)c_size + 1) * 1024;
			out(", ");
			out_dec((uint32_t)(sdh.capacity_sectors / 2048));
			out(" MB");
		}
		out("\n");
	}

	if (sd_start_command(MMC_SELECT_CARD, sdh.rca << 16, RSP_R1B, 0, 0, resp)) {
		out("  SD: CMD7 failed\n");
		return 0;
	}
	if (sd_start_command(MMC_SET_BLOCKLEN, 512, RSP_R1, 0, 0, resp)) {
		out("  SD: CMD16 failed\n");
		return 0;
	}
	sdh.inited = 1;
	out("  SD: card selected, block length 512, ready\n");
	return 1;
}

/* Read BLOCKS blocks of 512 bytes into DST (a physical address), U-Boot's PIO path. */
static int sd_read(uint64_t lba, uint32_t blocks, void *dst)
{
	uint32_t arg, i, status;
	int ret;

	if (!sdh.inited || blocks == 0) {
		return 0;
	}
	arg = sdh.block_addressed ? (uint32_t)lba : (uint32_t)(lba * 512);

	sd_fifo_clr();
	if (blocks > 1) {
		ret = sd_start_command(MMC_READ_MULTIPLE_BLOCK, arg, RSP_R1, blocks, 512, NULL);
	} else {
		ret = sd_start_command(MMC_READ_SINGLE_BLOCK, arg, RSP_R1, blocks, 512, NULL);
	}
	if (ret) {
		sd_err = "command";
		return 0;
	}

	if (sd_pio_read((uint8_t *)dst, blocks * 512)) {
		if (blocks > 1) (void)sd_start_command(MMC_STOP_TRANSMISSION, 0, RSP_R1B, 0, 0, NULL);
		return 0;
	}

	/* multi-block reads end with an explicit CMD12, as U-Boot's core does */
	if (blocks > 1) {
		if (sd_start_command(MMC_STOP_TRANSMISSION, 0, RSP_R1B, 0, 0, NULL)) { sd_err="CMD12"; return 0; }
	}
	for (i = 0; i < 1000000; i++) {
		status = sd_rd(SDC_STS);
		if (!(status & SDC_STS_SDCBUSY)) {
			break;
		}
	}
	if (i == 1000000) { sd_err="busy"; return 0; }
	return 1;
}

#endif /* MTK_SD_H */
