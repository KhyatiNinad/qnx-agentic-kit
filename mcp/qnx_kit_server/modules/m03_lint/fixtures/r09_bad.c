#include <stdio.h>
#include <sys/neutrino.h>

void sensor_loop(int chid) {
    struct _pulse pulse;
    while (1) {
        int rc = MsgReceivePulse(chid, &pulse, sizeof(pulse), NULL);
        if (rc == 0) {
            /* Blocking stdio I/O in hot path */
            printf("pulse code=%d\n", pulse.code);
        }
    }
}
