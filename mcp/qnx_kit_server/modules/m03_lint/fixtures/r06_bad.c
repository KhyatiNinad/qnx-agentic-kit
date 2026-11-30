#include <pthread.h>

void update_shared_state(pthread_mutex_t *mtx, int *state, int val) {
    /* Return value ignored — silent failure if mutex is corrupted/abandoned */
    pthread_mutex_lock(mtx);
    *state = val;
    pthread_mutex_unlock(mtx);
}
