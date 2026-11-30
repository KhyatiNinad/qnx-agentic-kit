#include <unistd.h>

void run_periodic_task(void) {
    while (1) {
        /* Relative sleep drifts over time */
        usleep(10000);
    }
}
