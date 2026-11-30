#include <stdlib.h>

void servo_step(int cycles) {
    int i = 0;
    while (1) {
        float *pkt = (float *)malloc(sizeof(float) * 8);
        if (pkt) {
            pkt[0] = 1.0f;
            free(pkt);
        }
        if (++i >= cycles) {
            break;
        }
    }
}
