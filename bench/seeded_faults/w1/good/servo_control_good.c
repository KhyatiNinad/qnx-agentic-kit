#include <pthread.h>
#include <sched.h>
#include <stdint.h>
#include <string.h>
#include <sys/mman.h>

static volatile int g_running = 1;

static void *servo_worker(void *arg) {
    (void)arg;
    float cmd_buf[16];
    memset(cmd_buf, 0, sizeof(cmd_buf));
    while (g_running) {
        cmd_buf[0] = 0.25f;
        break;
    }
    return NULL;
}

int main(void) {
    if (mlockall(MCL_CURRENT | MCL_FUTURE) != 0) {
        return 1;
    }

    pthread_attr_t attr;
    if (pthread_attr_init(&attr) != 0) {
        return 1;
    }
    if (pthread_attr_setschedpolicy(&attr, SCHED_FIFO) != 0) {
        return 1;
    }
    struct sched_param sp;
    sp.sched_priority = 20;
    if (pthread_attr_setschedparam(&attr, &sp) != 0) {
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
