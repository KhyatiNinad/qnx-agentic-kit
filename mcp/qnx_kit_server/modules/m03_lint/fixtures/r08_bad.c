#include <pthread.h>
#include <sched.h>

extern void *rt_worker(void *arg);

int main(void) {
    /* Missing mlockall(MCL_CURRENT | MCL_FUTURE) */
    pthread_attr_t attr;
    pthread_attr_init(&attr);
    pthread_attr_setschedpolicy(&attr, SCHED_FIFO);

    pthread_t tid;
    int rc = pthread_create(&tid, &attr, rt_worker, NULL);
    if (rc != 0) {
        return 1;
    }
    pthread_join(tid, NULL);
    return 0;
}
