#!/bin/bash
# A: switch the card to 4-bit after identification (CMD55+ACMD6 arg 2, then SDC_CFG's bus-width
# field), and measure the read throughput so the log says what the path really does.
set -uo pipefail
F=/home/builder/hakios/gold-hakios/xnu-src-gold/xnu-8796.121.2/bsd/dev/redwood_emmc.c

python3 - "$F" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()

if "SD_CFG_BUSWIDTH" in s:
    print("  already patched"); sys.exit(0)

# --- constants
s = s.replace("#define SDC_CFG_SDIOIDE      (1u << 20)",
              "#define SDC_CFG_SDIOIDE      (1u << 20)\n"
              "#define SD_CFG_BUSWIDTH      (0x3u << 16)   /* 0 = 1-bit, 1 = 4-bit, 2 = 8-bit */", 1)

# --- throughput accounting
s = s.replace("static uint64_t sd_reads, sd_total_blocks;",
              "static uint64_t sd_reads, sd_total_blocks;\n"
              "static uint64_t sd_bytes_since, sd_ns_since, sd_report_ns;", 1)

old_cmd16 = """		if (!sd_cmd(16, 512, CMD_RSP_R1, NULL)) {
			return sd_fail("CMD16");
		}
	}"""
new_cmd16 = """		if (!sd_cmd(16, 512, CMD_RSP_R1, NULL)) {
			return sd_fail("CMD16");
		}
		/*
		 * The card has been answering on CMD alone, which is one bit wide. Wide is what makes
		 * a large read (the iOS shared cache is over a gigabyte) finish in a minute rather than
		 * ten: ACMD6 says "4 data lines", and the controller's own bus-width field follows.
		 */
		if (sd_cmd(55, rca << 16, CMD_RSP_R1, NULL) &&
		    sd_cmd(6, 2, CMD_RSP_R1, NULL)) {
			sdwr(SDC_CFG, (sdrd(SDC_CFG) & ~SD_CFG_BUSWIDTH) | (1u << 16));
			printf("sd: the bus is 4 bits wide\\n");
		} else {
			printf("sd: ACMD6 did not take; staying 1-bit\\n");
		}
	}"""
assert old_cmd16 in s, "CMD16 block"
s = s.replace(old_cmd16, new_cmd16, 1)

# --- measure: wrap the block read accounting inside sd_read_blocks' success path
old_read = """	if (blocks > 1) {
		sdwr(SDC_ARG, 0);
		sdwr(SDC_CMD, 12 | CMD_RSP_R1B | CMD_STOP);
		(void)sd_wait_int(INT_CMDRDY, INT_CMDTMO | INT_RSPCRCERR);
		(void)sd_wait_idle();
	}
	return true;
}"""
new_read = """	if (blocks > 1) {
		sdwr(SDC_ARG, 0);
		sdwr(SDC_CMD, 12 | CMD_RSP_R1B | CMD_STOP);
		(void)sd_wait_int(INT_CMDRDY, INT_CMDTMO | INT_RSPCRCERR);
		(void)sd_wait_idle();
	}
	/* what the path actually does, said every 32 MB so a slow boot can be told from a hang */
	{
		uint64_t now = mach_absolute_time(), ns = 0;

		absolutetime_to_nanoseconds(now, &ns);
		sd_bytes_since += (uint64_t)blocks * 512;
		if (sd_report_ns == 0) {
			sd_report_ns = ns;
		}
		if (sd_bytes_since >= (32ull << 20)) {
			uint64_t span = ns - sd_report_ns;

			if (span > 0) {
				printf("sd: %u MB in %u ms = %u KB/s\\n", (unsigned)(sd_bytes_since >> 20),
				    (unsigned)(span / 1000000),
				    (unsigned)((sd_bytes_since / 1024) * 1000000000ull / span));
			}
			sd_bytes_since = 0;
			sd_report_ns = ns;
		}
		sd_ns_since = ns;
	}
	return true;
}"""
assert old_read in s, "read tail"
s = s.replace(old_read, new_read, 1)
p.write_text(s)
print("  4-bit switch + throughput report added")
PY

echo
echo "=== the new code ==="
grep -n -A6 'the bus is 4 bits wide' "$F" | sed 's/^/  /'
grep -n -A4 'what the path actually does' "$F" | sed 's/^/  /'

echo
echo "=== check mach_absolute_time is available ==="
grep -n 'kern/clock.h\|mach_absolute_time\|absolutetime_to_nanoseconds' "$F" | head -5 | sed 's/^/  /'
