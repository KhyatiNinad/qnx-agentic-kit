#include <stdatomic.h>
#include <time.h>

static atomic_int g_wd_kicks = 0;

void watchdog_kick(void) {
    atomic_fetch_add(&g_wd_kicks, 1);
}

int watchdog_sample_kicks(void) {
    return atomic_load(&g_wd_kicks);
}
