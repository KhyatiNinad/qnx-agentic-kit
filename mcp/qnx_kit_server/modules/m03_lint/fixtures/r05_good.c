#include <sys/mman.h>
#include <sys/neutrino.h>
#include <sys/siginfo.h>
#include <time.h>

#define PERIODIC_PULSE_CODE (_PULSE_CODE_MINAVAIL + 1)

void run_periodic_task(int chid, int coid) {
    mlockall(MCL_CURRENT | MCL_FUTURE);

    struct sigevent ev;
    SIGEV_PULSE_INIT(&ev, coid, SIGEV_PULSE_PRIO_INHERIT, PERIODIC_PULSE_CODE, 0);

    timer_t tid;
    timer_create(CLOCK_MONOTONIC, &ev, &tid);

    struct itimerspec its = {
        .it_value = { .tv_sec = 0, .tv_nsec = 10000000L },
        .it_interval = { .tv_sec = 0, .tv_nsec = 10000000L },
    };
    timer_settime(tid, 0, &its, NULL);

    struct _pulse pulse;
    while (1) {
        int rc = MsgReceivePulse(chid, &pulse, sizeof(pulse), NULL);
        if (rc == 0 && pulse.code == PERIODIC_PULSE_CODE) {
            /* deterministic 10 ms work */
        }
    }
}
