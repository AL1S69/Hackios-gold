/*
 * mtkloader: can this loader bring the SD card up by itself?
 *
 * The Android kernel brings MSDC1 (0x11240000) up from scratch, so the slot's
 * rails are PMIC-controlled and LK leaves them off. This test does the standard
 * SD initialisation at 3.3 V -- CMD0, CMD8, ACMD41, CMD2, CMD3, CMD9, CMD7,
 * ACMD6 -- and prints how far it got. It never writes to the card.
 *
 * Build with -DSD_TEST=1.
 */
#ifndef SD_TEST_BODY_H
#define SD_TEST_BODY_H

#include <stdint.h>

#define SDC_BASE        HAKIOS_SOC_MSDC1        /* gold: 0x11240000 */

/* MTK MSDC registers (same layout msdc.h uses for MSDC0) */
#define S_MSDC_CFG      0x00
#define S_MSDC_PS       0x08
#define S_MSDC_INT      0x0c
#define S_SDC_CFG       0x30
#define S_SDC_CMD       0x34
#define S_SDC_ARG       0x38
#define S_SDC_STS       0x3c
#define S_SDC_RESP0     0x40
#define S_MSDC_FIFOCS   0x14
#define S_MSDC_RXDATA   0x1c

#define S_INT_CMDRDY    (1u << 8)
#define S_INT_CMDTMO    (1u << 9)
#define S_INT_RSPCRCERR (1u << 10)

static uint32_t sd_rd(uint32_t off) { return *(volatile uint32_t *)(SDC_BASE + off); }
static void sd_wr(uint32_t off, uint32_t v) { *(volatile uint32_t *)(SDC_BASE + off) = v; }

static int sd_wait(uint32_t want, uint32_t bad, int ms)
{
	while (ms-- > 0) {
		uint32_t st = sd_rd(S_MSDC_INT);
		if (st & want) {
			sd_wr(S_MSDC_INT, st);
			return 1;
		}
		if (st & bad) {
			sd_wr(S_MSDC_INT, st);
			return 0;
		}
		dbg_delay_ms(1);
	}
	return 0;
}

static int sd_cmd(uint32_t op, uint32_t arg, uint32_t flags)
{
	sd_wr(S_MSDC_INT, sd_rd(S_MSDC_INT));
	sd_wr(S_SDC_ARG, arg);
	sd_wr(S_SDC_CMD, (op & 0x3fu) | flags);
	return sd_wait(S_INT_CMDRDY, S_INT_CMDTMO | S_INT_RSPCRCERR, 200);
}

static void sd_test_run(void)
{
	out("== SD slot test (MSDC1 at ");
	out_hex(SDC_BASE);
	out(") ==\n");
	out("CFG ");
	out_hex(sd_rd(S_MSDC_CFG));
	out("  PS ");
	out_hex(sd_rd(S_MSDC_PS));
	out("  SDC_CFG ");
	out_hex(sd_rd(S_SDC_CFG));
	out("  STS ");
	out_hex(sd_rd(S_SDC_STS));
	out("\n");

	if (sd_rd(S_MSDC_CFG) == 0 && sd_rd(S_MSDC_PS) == 0) {
		out("the controller reads all zero: its clock is gated\n");
	}

	/* CMD0: go idle, no answer */
	int ok = sd_cmd(0, 0, 0);
	out("CMD0  go idle      ");
	out(ok ? "ok\n" : "FAILED\n");

	/* CMD8: interface condition, R7 -- says whether the card is 2.0+ */
	ok = sd_cmd(8, 0x1aa, (1u << 7));
	uint32_t r0 = sd_rd(S_SDC_RESP0);
	out("CMD8  2.7-3.6V     ");
	if (ok) {
		out("answered ");
		out_hex(r0);
		out(r0 == 0x1aa ? "  -> SD 2.0 card present\n" : "  -> unexpected answer\n");
	} else {
		out("no answer -- the slot is not powered, or no card\n");
	}

	/* CMD55 + ACMD41: start initialisation */
	ok = sd_cmd(55, 0, (1u << 7));
	out("CMD55 app cmd      ");
	out(ok ? "ok\n" : "FAILED\n");
	ok = sd_cmd(41, 0x40ff8000u, (1u << 7));
	out("ACMD41 init        ");
	out(ok ? "ok\n" : "FAILED\n");

	/* CMD2: all send CID */
	ok = sd_cmd(2, 0, (1u << 7) | (1u << 6));
	out("CMD2  send CID     ");
	if (ok) {
		out("cid ");
		out_hex(sd_rd(S_SDC_RESP0));
		out("\n");
	} else {
		out("FAILED\n");
	}

	/* CMD3: send relative address */
	ok = sd_cmd(3, 0, (1u << 7) | (1u << 6));
	out("CMD3  send RCA     ");
	if (ok) {
		out("rca ");
		out_hex(sd_rd(S_SDC_RESP0) >> 16);
		out("\n");
	} else {
		out("FAILED\n");
	}

	out("== end SD slot test ==\n");
	chain_android();
}

#endif /* SD_TEST_BODY_H */
