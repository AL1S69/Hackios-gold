#!/usr/bin/env python3
"""Reject SD write/status errors and distinguish I/O errors from invalid/blank headers."""
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text()

# SD R1 error bits: protocol, address, write protect, ECC, CC, generic, CSD/WP and AKE errors.
if '#define SDLOG_R1_ERROR_MASK' not in s:
    needle='#define SDLOG_NO_TAIL'
    pos=s.index(needle)
    line_end=s.index('\n',pos)
    s=s[:line_end+1]+'#define SDLOG_R1_ERROR_MASK    0xfff98008u\n'+s[line_end+1:]

# Check the CMD24 response as well as CMD13; a card can reject the write and still return to TRAN.
old='''	if (!sd_wait_int(INT_CMDRDY, INT_CMDTMO | INT_RSPCRCERR)) return false;
	while (words_left) {'''
new='''	if (!sd_wait_int(INT_CMDRDY, INT_CMDTMO | INT_RSPCRCERR)) return false;
	/* CMD24 R1 itself must be clean; CMD13-ready alone doesn't prove acceptance. */
	if (sdrd(SDC_RESP0) & SDLOG_R1_ERROR_MASK) return false;
	while (words_left) {'''
assert old in s
s=s.replace(old,new,1)
old='''	for (uint32_t retry = 0; retry < 500; retry++) {
		if (!sd_cmd(13, sd_rca << 16, CMD_RSP_R1, &response)) return false;
		if (((response >> 9) & 0xfu) == 4u && (response & (1u << 8))) return true;
		delay(1000);
	}'''
new='''	for (uint32_t retry = 0; retry < 500; retry++) {
		if (!sd_cmd(13, sd_rca << 16, CMD_RSP_R1, &response)) return false;
		if (response & SDLOG_R1_ERROR_MASK) return false;
		if (((response >> 9) & 0xfu) == 4u && (response & (1u << 8))) return true;
		delay(1000);
	}'''
assert old in s
s=s.replace(old,new,1)

# Header reads: distinguish I/O failure (unsafe to choose/reuse a slot) from readable but invalid
# sectors (fresh card or torn headers). Fail closed on either read failure.
old='''	va = sdlog_read_sector_locked(SDLOG_LBA_START, sdlog_header_sector) && sdlog_header_valid(sdlog_header_sector, &a);
	vb = sdlog_read_sector_locked(SDLOG_LBA_START + 1, sdlog_header_sector) && sdlog_header_valid(sdlog_header_sector, &b);
	if (va || vb) {'''
new='''	if (!sdlog_read_sector_locked(SDLOG_LBA_START, sdlog_header_sector)) return false;
	va = sdlog_header_valid(sdlog_header_sector, &a);
	if (!sdlog_read_sector_locked(SDLOG_LBA_START + 1, sdlog_header_sector)) return false;
	vb = sdlog_header_valid(sdlog_header_sector, &b);
	if (va || vb) {'''
assert old in s
s=s.replace(old,new,1)

p.write_text(s)
print('added CMD24/CMD13 R1 error checks and fail-closed header I/O handling')
