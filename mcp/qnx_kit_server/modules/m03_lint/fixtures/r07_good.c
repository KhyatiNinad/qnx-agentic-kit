#include <pthread.h>
#include <sched.h>
#include <sys/mman.h>

extern void *rt_worker(void *arg);

int spawn_rt_thread(pthread_t *tid) {
    mlockall(MCL_CURRENT | MCL_FUTURE);

    pthread_attr_t attr;
    struct sched_param sp = { .sched_priority = 50 };

    pthread_attr_init(&attr);
    pthread_attr_setinheritsched(&attr, PTHREAD_EXPLICIT_SCHED);
    pthread_attr_setschedpolicy(&attr, SCHED_FIFO);
    pthread_attr_setschedparam(&attr, &sp);

    int rc = pthread_create(tid, &attr, rt_worker, NULL);
    pthread_attr_destroy(&attr);
    return rc;
}
