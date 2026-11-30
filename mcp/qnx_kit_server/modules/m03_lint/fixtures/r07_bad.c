#include <pthread.h>

extern void *rt_worker(void *arg);

int spawn_rt_thread(pthread_t *tid) {
    /* Missing pthread_attr_setschedpolicy — inherits caller policy */
    int rc = pthread_create(tid, NULL, rt_worker, NULL);
    return rc;
}
