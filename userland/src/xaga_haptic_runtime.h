/* Canonical Darwin ABI for the opt-in Xaga finite RAM-tap backend.
 * bsd/sys/xaga_haptic_runtime.h and userland/src/xaga_haptic_runtime.h
 * are identical copies, checked by the runtime tests and packer.
 * These are queue/capability operations, NOT proof of motor motion.
 */
#ifndef XAGA_HAPTIC_RUNTIME_H
#define XAGA_HAPTIC_RUNTIME_H
#include <stdint.h>
#define XAGA_HAPTIC_ABI_VERSION 1U
#define XAGA_HAPTIC_GET_CAPS 0x40204871UL /* Darwin _IOR('H', 0x71, 32 bytes) */
#define XAGA_HAPTIC_SUBMIT 0xc0104872UL   /* Darwin _IOWR('H', 0x72, 16 bytes) */
#define XAGA_HAPTIC_CAP_ASYNC 0x01U
#define XAGA_HAPTIC_CAP_FINITE_RAM 0x02U
#define XAGA_HAPTIC_CAP_VENDOR_FW 0x04U
#define XAGA_HAPTIC_CAP_NO_BOOST 0x08U
#define XAGA_HAPTIC_CAP_DIAGNOSTICS 0x10U
#define XAGA_HAPTIC_REQUIRED_CAPS 0x1fU
struct xaga_haptic_caps {
    uint32_t abi_version, flags, max_frame_bytes, peak_threshold;
    uint32_t requested_pulse_ms, cooldown_ms, gain, wave_index;
};
struct xaga_haptic_request {
    uint32_t abi_version, peak, sequence, reserved;
    /* Caller supplies sequence=reserved=0. A nonzero sequence is returned
     * only after a worker was queued. Busy/rate/validation errors stay errno.
     * A queued worker may subsequently fail; inspect its sequence-tagged log.
     */
};
#endif
