/* Direct H14 ABI test: bypass CoreAudio/CoreHaptics/SystemSound and submit
 * exactly one finite RAM tap to /dev/redwood-haptic. */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>
#include "xaga_haptic_runtime.h"

int
main(void)
{
	int fd = open("/dev/redwood-haptic", O_RDWR);
	if (fd < 0) {
		printf("haptic_direct: open: %s\n", strerror(errno));
		return 1;
	}
	struct xaga_haptic_caps caps;
	memset(&caps, 0, sizeof(caps));
	int rc = ioctl(fd, XAGA_HAPTIC_GET_CAPS, &caps);
	printf("haptic_direct: caps rc=%d errno=%d abi=%u flags=%#x pulse=%u cooldown=%u gain=%#x wave=%u\n",
	    rc, errno, caps.abi_version, caps.flags, caps.requested_pulse_ms,
	    caps.cooldown_ms, caps.gain, caps.wave_index);
	if (rc != 0) {
		close(fd);
		return 1;
	}
	struct xaga_haptic_request request;
	memset(&request, 0, sizeof(request));
	request.abi_version = XAGA_HAPTIC_ABI_VERSION;
	request.peak = 4096;
	request.sequence = 0;
	request.reserved = 0;
	errno = 0;
	rc = ioctl(fd, XAGA_HAPTIC_SUBMIT, &request);
	printf("haptic_direct: submit rc=%d errno=%d seq=%u peak=%u\n",
	    rc, errno, request.sequence, request.peak);
	close(fd);
	return rc ? 1 : 0;
}
