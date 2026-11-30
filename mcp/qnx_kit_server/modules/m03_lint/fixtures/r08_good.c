#include <pthread.h>
#include <sched.h>
#include <sys/mman.h>

extern void *rt_worker(void *arg);

int main(void) {
    if (mlockall(MCL_CURRENT | MCL_FUTURE) != 0) {
        return 1;
    }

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
