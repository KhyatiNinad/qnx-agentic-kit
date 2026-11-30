#include <stdint.h>
#include <sys/neutrino.h>

extern void ring_buf_push(uint32_t event_code);

void sensor_loop(int chid) {
    struct _pulse pulse;
    while (1) {
        int rc = MsgReceivePulse(chid, &pulse, sizeof(pulse), NULL);
        if (rc == 0) {
            /* Lock-free ring buffer; drained by low-priority logger thread */
            ring_buf_push((uint32_t)pulse.code);
        }
    }
}
