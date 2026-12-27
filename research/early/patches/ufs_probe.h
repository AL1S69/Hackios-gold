/*
 * mtkloader: is the UFS controller reachable, and has LK already brought the
 * link up? This is the probe that decides whether a READ(10) path is worth
 * building in the loader or whether the state has to be re-established.
 *
 * Build with -DUFS_PROBE=1 to get it in front of Android(); it prints one line
 * per register and then chains Android as usual.
 */
#ifndef UFS_PROBE_BODY_H
#define UFS_PROBE_BODY_H

#include <stdint.h>

#define UFS_HBA          HAKIOS_SOC_UFS          /* gold: 0x11270000 */
#define UFS_UNIPRO_BASE  0x1127FC00u             /* vendor unipro view */

/* UFSHCI 3.0 host registers */
#define R_CAP    0x000
#define R_VER    0x008
#define R_HCPID  0x010
#define R_HCMID  0x014
#define R_INTF   0x020
#define R_INTS   0x024
#define R_HCS    0x030
#define R_HCE    0x034
#define R_UECPA  0x038
#define R_UECDL  0x03c
#define R_UTRLBA 0x050
#define R_UTRLDBR 0x058
#define R_UTRLRSR 0x060
#define R_UICCMD 0x090
#define R_UICARG1 0x094
#define R_UICARG2 0x098
#define R_UICARG3 0x09c

/* MTK private */
#define R_XOUFS_CTRL     0x140
#define R_REFCLK_CTRL    0x144
#define R_MPHYCTRL       0x2200
#define R_HW_VER         0x2240
#define R_UFS_PROBE_REG  0x22C8

static uint32_t ufs_r32(uint32_t base, uint32_t off)
{
	return *(volatile uint32_t *)(base + off);
}

static void ufs_w32(uint32_t base, uint32_t off, uint32_t v)
{
	*(volatile uint32_t *)(base + off) = v;
}

static void ufs_probe_run(void)
{
	uint32_t cap = ufs_r32(UFS_HBA, R_CAP);
	uint32_t ver = ufs_r32(UFS_HBA, R_VER);
	uint32_t hcs = ufs_r32(UFS_HBA, R_HCS);
	uint32_t hce = ufs_r32(UFS_HBA, R_HCE);

	out("== UFS probe (controller at ");
	out_hex(UFS_HBA);
	out(") ==\n");
	out("CAP   ");
	out_hex(cap);
	out("  VER ");
	out_hex(ver);
	out("  HCS ");
	out_hex(hcs);
	out("  HCE ");
	out_hex(hce);
	out("\n");
	out("DP(device present) ");
	out_dec((hcs & 0x1u) ? 1 : 0);
	out("  UTRLRDY ");
	out_dec((hcs & 0x800u) ? 1 : 0);
	out("  UTMRLRDY ");
	out_dec((hcs & 0x400u) ? 1 : 0);
	out("  UCRDY ");
	out_dec((hcs & 0x1000u) ? 1 : 0);
	out("\n");

	/* MTK private block: if it answers, the controller is powered and clocked */
	out("MTK   XOUFS ");
	out_hex(ufs_r32(UFS_HBA, R_XOUFS_CTRL));
	out("  REFCLK ");
	out_hex(ufs_r32(UFS_HBA, R_REFCLK_CTRL));
	out("  HWVER ");
	out_hex(ufs_r32(UFS_HBA, R_HW_VER));
	out("  MPHY ");
	out_hex(ufs_r32(UFS_HBA, R_MPHYCTRL));
	out("\n");

	out("UTRLBA ");
	out_hex(ufs_r32(UFS_HBA, R_UTRLBA));
	out("  UTRLDBR ");
	out_hex(ufs_r32(UFS_HBA, R_UTRLDBR));
	out("  UTRLRSR ");
	out_hex(ufs_r32(UFS_HBA, R_UTRLRSR));
	out("\n");

	/* a DME_GET of a well-known attribute: answers only if the link is up.
	 * bRefClkFreq is attribute selector 0x0a; if the link were down the UIC
	 * command would never complete and the result register stays 0xff. */
	ufs_w32(UFS_HBA, R_UICARG1, (0x0au << 16) | 0x0000u);   /* MIB attribute 0x0a */
	ufs_w32(UFS_HBA, R_UICARG2, 0x00000000u);
	ufs_w32(UFS_HBA, R_UICARG3, 0x00000000u);
	ufs_w32(UFS_HBA, R_UICCMD, 0x01u);                      /* DME_GET */
	uint32_t res = ufs_r32(UFS_HBA, R_UICCMD + 8);
	out("DME_GET(bRefClkFreq) result ");
	out_hex(res);
	out("  value ");
	out_hex(ufs_r32(UFS_HBA, R_UICARG3));
	out("\n");
	out("== end UFS probe ==\n");
}

#endif /* UFS_PROBE_BODY_H */
