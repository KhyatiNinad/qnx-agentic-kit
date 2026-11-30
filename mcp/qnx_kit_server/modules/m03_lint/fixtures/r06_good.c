#include <pthread.h>
#include <errno.h>

int update_shared_state(pthread_mutex_t *mtx, int *state, int val) {
    int rc = pthread_mutex_lock(mtx);
    if (rc != EOK) {
        return rc;
    }
    *state = val;
    rc = pthread_mutex_unlock(mtx);
    return rc;
}
