#include <pthread.h>
#include <errno.h>

int init_rt_mutex(pthread_mutex_t *mtx) {
    pthread_mutexattr_t attr;
    int rc = pthread_mutexattr_init(&attr);
    if (rc != EOK) {
        return rc;
    }
    rc = pthread_mutexattr_setprotocol(&attr, PTHREAD_PRIO_INHERIT);
    if (rc != EOK) {
        return rc;
    }
    return pthread_mutex_init(mtx, &attr);
}
