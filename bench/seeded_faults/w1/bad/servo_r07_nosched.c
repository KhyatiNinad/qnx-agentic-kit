#include <pthread.h>

extern void *servo_worker(void *arg);

int spawn_servo(pthread_t *tid) {
    int rc = pthread_create(tid, NULL, servo_worker, NULL);
    return rc;
}
