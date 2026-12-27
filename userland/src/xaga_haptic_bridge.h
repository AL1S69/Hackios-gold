/* Nonblocking, allocation-free mapping of an iOS Actuator PCM burst to one
 * finite RAM tap. Caller serializes this state; no waveform/RTP fidelity claim.
 */
#ifndef XAGA_HAPTIC_BRIDGE_H
#define XAGA_HAPTIC_BRIDGE_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <errno.h>
#include "xaga_haptic_runtime.h"
#define XAGA_BRIDGE_MAX_FRAMES 16384U
#define XAGA_BRIDGE_REOPEN_NS 1000000000ULL
#define XAGA_BRIDGE_COOLDOWN_NS 250000000ULL
struct xaga_bridge_ops {
    void *context;
    int (*open)(void *, int *); /* errno, not a negative POSIX result */
    int (*caps)(void *, int, struct xaga_haptic_caps *);
    int (*submit)(void *, int, struct xaga_haptic_request *);
    void (*close)(void *, int);
};
struct xaga_bridge_state {
    int fd;
    bool in_burst, handled, have_clock, have_open_attempt, have_submission;
    uint64_t last_clock_ns, last_open_ns, last_submission_ns;
    uint64_t queued, dropped, errors;
};
#define XAGA_BRIDGE_STATE_INIT { .fd = -1 }
enum xaga_bridge_event { XAGA_BRIDGE_QUIET, XAGA_BRIDGE_HELD,
    XAGA_BRIDGE_QUEUED, XAGA_BRIDGE_DROPPED, XAGA_BRIDGE_UNAVAILABLE,
    XAGA_BRIDGE_ERROR };
struct xaga_bridge_result { enum xaga_bridge_event event; uint32_t peak, sequence; int error; };
static inline void xaga_bridge_end_burst(struct xaga_bridge_state *s)
{
    s->in_burst = s->handled = false;
    /* Never reset cooldown or an outstanding kernel worker here. */
}
static inline bool xaga_bridge_caps_match(const struct xaga_haptic_caps *c)
{
    return c->abi_version == XAGA_HAPTIC_ABI_VERSION &&
        (c->flags & XAGA_HAPTIC_REQUIRED_CAPS) == XAGA_HAPTIC_REQUIRED_CAPS &&
        c->max_frame_bytes == 4096 && c->peak_threshold == 256 &&
        c->requested_pulse_ms == 30 && c->cooldown_ms == 250 &&
        c->gain == 0x40 && c->wave_index == 1;
}
static inline struct xaga_bridge_result
xaga_bridge_process(struct xaga_bridge_state *s, const struct xaga_bridge_ops *ops,
    const int16_t *samples, uint32_t frames, uint64_t now_ns)
{
    struct xaga_bridge_result r = { .event = XAGA_BRIDGE_QUIET };
    if (!s || !ops || !ops->open || !ops->caps || !ops->submit || !ops->close ||
        frames > XAGA_BRIDGE_MAX_FRAMES || (frames && !samples)) {
        r.event = XAGA_BRIDGE_ERROR; r.error = EINVAL; return r;
    }
    if (!frames) return r;
    for (uint32_t i = 0; i < frames; ++i) {
        int32_t value = samples[i]; if (value < 0) value = -value;
        if ((uint32_t)value > r.peak) r.peak = (uint32_t)value;
    }
    if (s->have_clock && now_ns < s->last_clock_ns) {
        if (r.peak > 256) s->in_burst = s->handled = true;
        else xaga_bridge_end_burst(s);
        ++s->dropped;
        r.event = XAGA_BRIDGE_DROPPED; r.error = EAGAIN; return r;
    }
    s->last_clock_ns = now_ns; s->have_clock = true;
    if (r.peak <= 256) { xaga_bridge_end_burst(s); return r; }
    if (!s->in_burst) { s->in_burst = true; s->handled = false; }
    if (s->handled) { r.event = XAGA_BRIDGE_HELD; return r; }
    /* An event is consumed before open/submit, including errors. Never replay
     * a held waveform after a busy, failed, or interrupted request. */
    s->handled = true;
    if (s->have_submission && (now_ns < s->last_submission_ns ||
        now_ns - s->last_submission_ns < XAGA_BRIDGE_COOLDOWN_NS)) {
        ++s->dropped; r.event = XAGA_BRIDGE_DROPPED; r.error = EAGAIN; return r;
    }
    if (s->fd < 0) {
        if (s->have_open_attempt && (now_ns < s->last_open_ns ||
            now_ns - s->last_open_ns < XAGA_BRIDGE_REOPEN_NS)) {
            ++s->dropped; r.event = XAGA_BRIDGE_UNAVAILABLE; r.error = EAGAIN; return r;
        }
        s->last_open_ns = now_ns; s->have_open_attempt = true;
        int fd = -1; int error = ops->open(ops->context, &fd);
        if (error || fd < 0) {
            ++s->errors; r.event = XAGA_BRIDGE_UNAVAILABLE; r.error = error ? error : EIO; return r;
        }
        struct xaga_haptic_caps caps = {0};
        error = ops->caps(ops->context, fd, &caps);
        if (error || !xaga_bridge_caps_match(&caps)) {
            ops->close(ops->context, fd); ++s->errors;
            r.event = XAGA_BRIDGE_ERROR; r.error = error ? error : EPROTO; return r;
        }
        s->fd = fd;
    }
    struct xaga_haptic_request request = {
        .abi_version = XAGA_HAPTIC_ABI_VERSION, .peak = r.peak, .sequence = 0, .reserved = 0
    };
    int error = ops->submit(ops->context, s->fd, &request);
    if (error) {
        if (error == EBADF || error == ENXIO) {
            ops->close(ops->context, s->fd); s->fd = -1;
        }
        if (error == EBUSY || error == EAGAIN) {
            ++s->dropped; r.event = XAGA_BRIDGE_DROPPED;
        } else { ++s->errors; r.event = XAGA_BRIDGE_ERROR; }
        r.error = error; return r;
    }
    if (!request.sequence) {
        ++s->errors; r.event = XAGA_BRIDGE_ERROR; r.error = EPROTO;
        /* Ambiguous ACK is not retried: it might already have moved hardware. */
        return r;
    }
    r.event = XAGA_BRIDGE_QUEUED; r.sequence = request.sequence;
    s->last_submission_ns = now_ns; s->have_submission = true; ++s->queued;
    return r;
}
#endif
