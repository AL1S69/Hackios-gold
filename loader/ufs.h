/*
 * Reading the phone's flash from mtkloader on a UFS board (gold / MT6833).
 *
 * The layout follows the kernel driver that really does read APFS on this same UFS IP
 * (bsd/dev/redwood_ufshc.c): a UTRL slot holds a 32-byte descriptor that POINTS at a
 * separate command descriptor block (UCD); it does not inline the UPIU. Inside the UCD:
 *
 *    +0     command UPIU (32 bytes; byte 12..15 = expected transfer length, big endian)
 *    +512   response UPIU (written by the device)
 *    +1024  PRDT: 16 bytes per entry, {base low, base high, 0, byte count - 1}
 *
 * The PRDT carries 64-bit addresses (gold's CAP has CAP_64AS set), so a read transfers
 * straight into the destination -- no bounce buffer.
 *
 * The link and the request list are inherited from LK, which already read the boot image
 * through them; this file only puts commands in slot 0 of that list.
 */
#ifndef MTK_UFS_H
#define MTK_UFS_H

#include <stdint.h>

#ifndef UFS_HBA_ADDR
#define UFS_HBA_ADDR        0x11270000u
#endif
#define UFS_HBA             ((uintptr_t)UFS_HBA_ADDR)

/* UFSHCI registers */
#define UFS_CAP             0x000
#define UFS_HCS             0x030
#define UFS_HCE             0x034
#define UFS_UTRLBA          0x050
#define UFS_UTRLBAU         0x054
#define UFS_UTRLDBR         0x058
#define UFS_UTRLCLR         0x05c
#define UFS_UTRLRSR         0x060

/* HCS / HCE bits */
#define UFS_HCS_DP          0x1u
#define UFS_HCE_EN          0x1u

/* request descriptor word 0 */
#define UTRD_CT_UFS         (1u << 28)
#define UTRD_DD_IN          (2u << 25)

#define OCS_INVALID         0xfu
#define UPIU_COMMAND        0x01u
#define UPIU_FLAG_READ      0x40u

/* the UCD this file keeps in low DRAM (MMU off: these are physical addresses) */
#define UFS_UCD_PA          0x60000000ULL
#define UFS_UCD_RESPONSE    512u
#define UFS_UCD_PRDT        1024u
#define UFS_PRD_MAX         (256u << 10)      /* the most one PRD entry describes */
#define UFS_PRD_ENTRIES     8u

/* the device's logical block, as LK left the link (512-byte units work on this phone) */
/* the device's logical block: the proven kernel driver for this IP uses 4096,
 * and gold's GPT sector size is 4096 as well */
#define UFS_LBA_UNIT        4096u

struct ufs_err {
	const char *what;
	uint32_t status;
};

static struct ufs_err ufs_last;

static int ufs_fail(const char *what, uint32_t status)
{
	ufs_last.what = what;
	ufs_last.status = status;
	return 0;
}

static uint32_t ufs_rd(uint32_t off) { return *(volatile uint32_t *)(UFS_HBA + off); }
static void ufs_wr(uint32_t off, uint32_t v) { *(volatile uint32_t *)(UFS_HBA + off) = v; }

static void ufs_dsb(void) { __asm__ volatile("dsb sy" ::: "memory"); }

/* one READ(10) into DST (a physical address), LBAB/UNITS logical blocks of UFS_LBA_UNIT */
static int ufs_read_lun(uint8_t lun, uint64_t lba, uint32_t blocks, void *dst)
{
	uint32_t list = ufs_rd(UFS_UTRLBA);
	uint32_t hcs = ufs_rd(UFS_HCS);
	uint32_t bytes = blocks * UFS_LBA_UNIT;
	unsigned n = 0;

	if (!(ufs_rd(UFS_HCE) & UFS_HCE_EN)) {
		return ufs_fail("the UFS controller is not enabled", ufs_rd(UFS_HCE));
	}
	if (!(hcs & UFS_HCS_DP)) {
		return ufs_fail("the UFS device is not present", hcs);
	}
	if (list == 0 || list == 0xffffffffu) {
		return ufs_fail("no transfer request list from LK", list);
	}
	if (bytes == 0 || bytes > UFS_PRD_MAX * UFS_PRD_ENTRIES) {
		return ufs_fail("bad transfer length", bytes);
	}

	volatile uint8_t *ucd = (volatile uint8_t *)(uintptr_t)UFS_UCD_PA;
	volatile uint32_t *utrd = (volatile uint32_t *)(uintptr_t)list;   /* slot 0 */

	/* command UPIU */
	for (unsigned i = 0; i < 32; i++) {
		ucd[i] = 0;
	}
	ucd[0] = UPIU_COMMAND;
	ucd[1] = UPIU_FLAG_READ;                       /* simple task attribute */
	ucd[2] = lun;                                  /* logical unit selected by probe/table */
	ucd[3] = 1;                                    /* tag */
	ucd[12] = (uint8_t)(bytes >> 24);              /* expected transfer length */
	ucd[13] = (uint8_t)(bytes >> 16);
	ucd[14] = (uint8_t)(bytes >> 8);
	ucd[15] = (uint8_t)bytes;
	ucd[16] = 0x28;                                /* READ(10) */
	ucd[18] = (uint8_t)(lba >> 24);
	ucd[19] = (uint8_t)(lba >> 16);
	ucd[20] = (uint8_t)(lba >> 8);
	ucd[21] = (uint8_t)lba;
	ucd[23] = (uint8_t)(blocks >> 8);
	ucd[24] = (uint8_t)blocks;

	/* PRDT: 64-bit entries */
	{
		uint64_t pa = (uint64_t)(uintptr_t)dst;
		uint32_t left = bytes;

		while (left && n < UFS_PRD_ENTRIES) {
			volatile uint32_t *prd = (volatile uint32_t *)
			    (ucd + UFS_UCD_PRDT + 16 * n);
			uint32_t len = left < UFS_PRD_MAX ? left : UFS_PRD_MAX;

			prd[0] = (uint32_t)pa;
			prd[1] = (uint32_t)(pa >> 32);
			prd[2] = 0;
			prd[3] = len - 1;
			pa += len;
			left -= len;
			n++;
		}
		if (left) {
			return ufs_fail("transfer too large for the PRD table", left);
		}
	}

	/* the descriptor: word 0, then the UCD's address and its response/PRDT layout */
	utrd[0] = UTRD_CT_UFS | UTRD_DD_IN;
	utrd[1] = 0;
	utrd[2] = OCS_INVALID;
	utrd[3] = 0;
	utrd[4] = (uint32_t)UFS_UCD_PA;
	utrd[5] = (uint32_t)(UFS_UCD_PA >> 32);
	utrd[6] = ((UFS_UCD_RESPONSE / 4) << 16) | (UFS_UCD_RESPONSE / 4);
	utrd[7] = ((UFS_UCD_PRDT / 4) << 16) | n;
	ufs_dsb();

	/* ring slot 0 and wait for the controller to clear it */
	ufs_wr(UFS_UTRLDBR, 1u);
	for (int ms = 0; ms < 5000; ms++) {
		if ((ufs_rd(UFS_UTRLDBR) & 1u) == 0) {
			break;
		}
		if (ms == 4999) {
			return ufs_fail("the read did not complete", ufs_rd(UFS_UTRLDBR));
		}
		dbg_delay_ms(1);
	}
	ufs_dsb();

	/* the response UPIU says whether the device accepted it */
	if ((ucd[UFS_UCD_RESPONSE] & 0x3fu) != 0x21u ||
	    ucd[UFS_UCD_RESPONSE + 6] != 0x00 || ucd[UFS_UCD_RESPONSE + 7] != 0x00) {
		return ufs_fail("UFS response rejected READ(10)",
		    ((uint32_t)ucd[UFS_UCD_RESPONSE + 6] << 24) |
		    ((uint32_t)ucd[UFS_UCD_RESPONSE + 7] << 16) |
		    ((uint32_t)ucd[UFS_UCD_RESPONSE + 34] << 8) | ucd[UFS_UCD_RESPONSE + 35]);
	}
	return 1;
}

#endif /* MTK_UFS_H */

static int ufs_read(uint64_t lba, uint32_t blocks, void *dst)
{
	return ufs_read_lun(0, lba, blocks, dst);
}
