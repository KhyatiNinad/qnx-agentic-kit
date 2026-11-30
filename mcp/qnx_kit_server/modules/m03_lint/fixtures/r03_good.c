#include <stdlib.h>
#include <stdint.h>
#include <sys/neutrino.h>

void control_loop(int chid) {
    /* Pre-allocate buffer before entering real-time loop */
    uint8_t *frame = (uint8_t *)malloc(256);
    if (frame == NULL) {
        return;
    }

    struct _pulse pulse;
    while (1) {
        int rcvid = MsgReceivePulse(chid, &pulse, sizeof(pulse), NULL);
        if (rcvid == 0) {
            frame[0] = (uint8_t)pulse.code;
        }
    }
}
