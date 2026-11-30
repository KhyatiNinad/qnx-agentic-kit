#include <stdlib.h>
#include <stdint.h>
#include <sys/neutrino.h>

void control_loop(int chid) {
    struct _pulse pulse;
    while (1) {
        int rcvid = MsgReceivePulse(chid, &pulse, sizeof(pulse), NULL);
        if (rcvid == 0) {
            uint8_t *frame = (uint8_t *)malloc(256);
            if (frame != NULL) {
                frame[0] = (uint8_t)pulse.code;
                free(frame);
            }
        }
    }
}
