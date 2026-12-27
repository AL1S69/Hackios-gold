/*
 * Reading the phone's flash from mtkloader on a UFS board (gold / MT6833).
 *
 * The probe on this phone showed the link is already up and the queue is handed
 * over by LK, so this file only has to build SCSI READ(10) requests in the queue
 * LK left behind:
 *
 *   CAP       0x3587071f   HCE 0x1 (enabled)     DP 1 (device present)
 *   UTRLRSR   0x1 (queue ready)                  UTRLBA 0x48489400
 *   DME_GET(bRefClkFreq) result 0x0 value 0xa2   (UNIPRO link up)
 *
 * The interface is the one msdc.h offers -- msdc_read(lba, blocks, dst) -- so the
 * GPT reader, load_system_image() and the diagnostics in mtkloader.c work
 * unchanged on this board.
 *
 * Descriptor and PRDT layout follow UFSHCI 2.0 (ufshci.h in the vendor kernel):
 * a UTP Transfer Request Descriptor of 32 bytes, followed by its UPIU (32 bytes
 * of SCSI command UPIU), followed by a Physical Region Description Table of
 * (2 + 2 * n) dwords. Everything is 32-bit accessed: the MMU is off.
 */
#ifndef MTK_UFS_H
#define MTK_UFS_H

#include <stdint.h>

/* ---- controller (gold: /sys/devices/platform/11270000.ufshci) ---- */
#ifndef UFS_HBA_ADDR
#define UFS_HBA_ADDR        0x11270000u
#endif
#define UFS_HBA             ((uintptr_t)UFS_HBA_ADDR)

/* UFSHCI registers used here */
#define UFS_CAP         0x000
#define UFS_VER         0x008
#define UFS_HCS         0x030
#define UFS_HCE         0x034
#define UFS_UTRLBA      0x050
#define UFS_UTRLBAU     0x054
#define UFS_UTRLDBR     0x058
#define UFS_UTRLCLR     0x05c
#define UFS_UTRLRSR     0x060
#define UFS_UTP_TRD_LBA 0x044          /* REG_UTP_TRANSFER_REQ_LIST_BASE_L (2.0) */
#define UFS_UTP_TRD_UA  0x048
#define UFS_UTP_TRD          0x050     /* 3.0 name */
#define UFS_UIC_CMD     0x090
#define UFS_UIC_ARG1    0x094
#define UFS_UIC_ARG2    0x098
#define UFS_UIC_ARG3    0x09c
#define UFS_UTP_TRD_DBR 0x058          /* 3.0: request doorbell */

/* HCS / HCE bits */
#define UFS_HCS_DP      0x1u
#define UFS_HCS_UTRLRDY 0x800u
#define UFS_HCE_EN      0x1u

/* Descriptor word 0 */
#define TRD_OPC_UTP_CMD    0x21u
#define TRD_OPC_NOP_IN     0x20u
#define TRD_OPC_NOP_OUT    0x22u
#define TRD_OPC_SCSI_IN    0x23u       /* SCSI command to the device, data in */
#define TRD_OPC_SCSI_OUT   0x24u
#define TRD_UPIU(x)        (((uint32_t)(x) & 0x3ffu) << 16)
#define TRD_OVERALL(x)     (((uint32_t)(x) & 0x1u) << 31)

/* SCSI */
#define SCSI_READ10        0x28u
#define SCSI_READ16        0x88u
#define UFS_MAX_BLOCK      512u        /* CDB block length field grows in 512s */

/* one transfer request slot: descriptor 32 B + UPIU 32 B + PRDT 8 B */
#define UFS_SLOT_SIZE      128u
#define UFS_SLOTS          4u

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

/*
 * Command UPIU for a READ: 32 bytes. Bytes 0-11 are the transaction type and
 * flags, byte 12 is the CDB length, 16-31 the CDB itself.
 */
static void ufs_build_read_upiu(uint8_t *p, uint32_t lba, uint32_t blocks, int use16)
{
	for (int i = 0; i < 32; i++) {
		p[i] = 0;
	}
	p[0] = 0x01;                   /* transaction type: COMMAND */
	p[1] = 0x00;                   /* flags */
	p[3] = 0x00;                   /* lun: 0 is the main LUN on this phone */
	p[4] = 0x01;                   /* task tag: 1 */
	p[5] = 0x00;                   /* initiator id */
	p[8] = use16 ? 0x10 : 0x0a;    /* CDB length: 16 or 10 */
	uint8_t *cdb = p + 16;
	if (use16) {
		cdb[0] = SCSI_READ16;
		cdb[2] = (lba >> 24) & 0xff;
		cdb[3] = (lba >> 16) & 0xff;
		cdb[4] = (lba >> 8) & 0xff;
		cdb[5] = lba & 0xff;
		cdb[10] = (blocks >> 24) & 0xff;
		cdb[11] = (blocks >> 16) & 0xff;
		cdb[12] = (blocks >> 8) & 0xff;
		cdb[13] = blocks & 0xff;
	} else {
		cdb[0] = SCSI_READ10;
		cdb[2] = (lba >> 24) & 0xff;
		cdb[3] = (lba >> 16) & 0xff;
		cdb[4] = (lba >> 8) & 0xff;
		cdb[5] = lba & 0xff;
		cdb[7] = (blocks >> 8) & 0xff;
		cdb[8] = blocks & 0xff;
	}
}

/* Physical Region Description Table: length, then (base, size) per entry. */
static void ufs_build_prdt(uint8_t *p, uintptr_t buf, uint32_t len)
{
	uint32_t total = 8 * 1 + 4;                /* header + one entry */
	*(volatile uint32_t *)(p + 0) = total;
	*(volatile uint32_t *)(p + 4) = (uint32_t)(buf & 0xffffffffu);
	*(volatile uint32_t *)(p + 8) = len;
	*(volatile uint32_t *)(p + 12) = 0;
}

/* Wait for one request to complete; returns 1 on success. */
static int ufs_wait_slot(uint32_t *doorbell, uint32_t bit, int ms)
{
	while (ms-- > 0) {
		if ((*doorbell & bit) == 0) {
			return 1;
		}
		dbg_delay_ms(1);
	}
	return 0;
}

/*
 * Read BLOCKS blocks of 512 bytes at LBA into DST.
 *
 * The request runs in the queue LK handed over (base from UTRLBA). Each call
 * uses slot 0; the loader asks for one block or a few hundred at a time and is
 * strictly serial, so no ring bookkeeping is needed.
 */
static int ufs_read(uint64_t lba, uint32_t blocks, void *dst)
{
	uint32_t base_lo = ufs_rd(UFS_UTRLBA);
	uint32_t hcs = ufs_rd(UFS_HCS);

	if (!(ufs_rd(UFS_HCE) & UFS_HCE_EN)) {
		return ufs_fail("the UFS controller is not enabled", ufs_rd(UFS_HCE));
	}
	if (!(hcs & UFS_HCS_DP)) {
		return ufs_fail("the UFS device is not present", hcs);
	}
	if (base_lo == 0 || base_lo == 0xffffffffu) {
		return ufs_fail("no transfer request list from LK", base_lo);
	}

	uint8_t *slot = (uint8_t *)(uintptr_t)base_lo;
	uint8_t *upiu = slot + 32;
	uint8_t *prdt = slot + 64;

	ufs_build_read_upiu(upiu, (uint32_t)lba, blocks, 0);
	ufs_build_prdt(prdt, (uintptr_t)dst, blocks * UFS_MAX_BLOCK);

	/* descriptor word 0: opcode, UPIU length in 32-bit words, overall bit */
	*(volatile uint32_t *)(slot + 0) =
	    TRD_OPC_SCSI_IN | TRD_UPIU(32 / 4) | TRD_OVERALL(1);
	*(volatile uint32_t *)(slot + 4) = 0;
	*(volatile uint32_t *)(slot + 8) = 1;            /* expected data length in bytes */
	*(volatile uint32_t *)(slot + 12) = 1;           /* PRDT offset in dwords */
	*(volatile uint32_t *)(slot + 16) = 0;
	*(volatile uint32_t *)(slot + 20) = 0;

	/* ring the doorbell for slot 0 */
	volatile uint32_t *db = (volatile uint32_t *)(UFS_HBA + UFS_UTRLDBR);
	*db = 1u;

	if (!ufs_wait_slot(db, 1u, 5000)) {
		return ufs_fail("the read did not complete", *db);
	}

	/* the UPIU's response field says whether the device accepted it */
	uint8_t response = upiu[6];
	if (response != 0x00) {
		return ufs_fail("the device refused the read", response);
	}
	return 1;
}

#endif /* MTK_UFS_H */
