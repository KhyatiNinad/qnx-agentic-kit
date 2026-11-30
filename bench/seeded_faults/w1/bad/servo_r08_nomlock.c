#include <pthread.h>
#include <sched.h>

extern void *servo_worker(void *arg);

int main(void) {
    pthread_attr_t attr;
    if (pthread_attr_init(&attr) != 0) {
        return 1;
    }
    if (pthread_attr_setschedpolicy(&attr, SCHED_FIFO) != 0) {
        return 1;
    }
    pthread_t tid;
    int rc = pthread_create(&tid, &attr, servo_worker, NULL);
    if (rc != 0) {
        return 1;
    }
    pthread_join(tid, NULL);
    return 0;
}
