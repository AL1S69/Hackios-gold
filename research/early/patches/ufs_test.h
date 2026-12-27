/*
 * mtkloader: read the flash over UFS and show what came back.
 *
 * Build with -DUFS_TEST=1. It reads slot 0 and 1 of the LUN (the GPT header and
 * its first entries) through ufs.h and prints the signature plus a fingerprint of
 * each sector, then chains Android. Nothing is written to the phone.
 */
#ifndef UFS_TEST_BODY_H
#define UFS_TEST_BODY_H

#include "ufs.h"

static void ufs_dump_sector(const char *label, const uint8_t *b)
{
	out(label);
	out(": ");
	for (int i = 0; i < 8; i++) {
		out_hex(b[i]);
		out(i == 7 ? "\n" : " ");
	}
}

static void ufs_test_run(void)
{
	/* two sectors of 512, into a static buffer (MMU off: no stack arrays) */
	static uint8_t sec[2][512] __attribute__((aligned(4096)));

	out("== UFS read test (controller at ");
	out_hex(UFS_HBA_ADDR);
	out(") ==\n");

	out("HCE ");
	out_hex(ufs_rd(UFS_HCE));
	out("  HCS ");
	out_hex(ufs_rd(UFS_HCS));
	out("  UTRLBA ");
	out_hex(ufs_rd(UFS_UTRLBA));
	out("\n");

	/* LBA 0: protective MBR + what an eMMC would call the first sector */
	if (!ufs_read(0, 1, sec[0])) {
		out("read LBA 0 FAILED: ");
		out(ufs_last.what);
		out(" status ");
		out_hex(ufs_last.status);
		out("\n");
		chain_android();
	}
	ufs_dump_sector("LBA 0", sec[0]);
	out("  (protective MBR boot signature at 510: ");
	out_hex(sec[0][510]);
	out_hex(sec[0][511]);
	out(")\n");

	/* LBA 1: the GPT header, which starts with "EFI PART" */
	if (!ufs_read(1, 1, sec[1])) {
		out("read LBA 1 FAILED: ");
		out(ufs_last.what);
		out(" status ");
		out_hex(ufs_last.status);
		out("\n");
		chain_android();
	}
	ufs_dump_sector("LBA 1", sec[1]);
	out("  signature ");
	for (int i = 0; i < 8; i++) {
		char c = (char)sec[1][i];
		out(c >= 0x20 && c < 0x7f ? (const char[]){ c, 0 } : ".");
	}
	out(sec[1][0] == 'E' && sec[1][1] == 'F' && sec[1][2] == 'I' &&
	    sec[1][3] == ' ' && sec[1][4] == 'P' && sec[1][5] == 'A' &&
	    sec[1][6] == 'R' && sec[1][7] == 'T' ? "  -> GPT FOUND\n" : "  -> not a GPT header\n");

	/* entries LBA from header bytes 72..79 (little endian) */
	uint64_t ent = 0;
	for (int i = 7; i >= 0; i--) {
		ent = (ent << 8) | sec[1][72 + i];
	}
	out("GPT entries at LBA ");
	out_hex(ent);
	out(", count ");
	uint32_t cnt = 0;
	for (int i = 3; i >= 0; i--) {
		cnt = (cnt << 8) | sec[1][80 + i];
	}
	out_dec(cnt);
	out(", entry size ");
	uint32_t esz = 0;
	for (int i = 3; i >= 0; i--) {
		esz = (esz << 8) | sec[1][84 + i];
	}
	out_dec(esz);
	out("\n");

	out("== end UFS read test ==\n");
	chain_android();
}

#endif /* UFS_TEST_BODY_H */
