/*
 * qnx_rt_probe.c - Standalone C cyclic latency & jitter probe for QNX 8.0 / POSIX.
 * QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
 * TIMING_CAVEAT: QEMU timing is relative only — not hardware-grade.
 */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

static uint64_t ts_ns(const struct timespec *ts) {
    return (uint64_t)ts->tv_sec * 1000000000ULL + (uint64_t)ts->tv_nsec;
}

static int cmp_u64(const void *a, const void *b) {
    const uint64_t x = *(const uint64_t *)a;
    const uint64_t y = *(const uint64_t *)b;
    return (x > y) - (x < y);
}

int main(int argc, char *argv[]) {
    long period_us = 1000;
    long samples = 100;
    if (argc >= 2) period_us = strtol(argv[1], NULL, 10);
    if (argc >= 3) samples = strtol(argv[2], NULL, 10);
    if (period_us <= 0 || samples <= 0 || samples > 10000) {
        fprintf(stderr, "Usage: %s [period_us] [samples<=10000]\n", argv[0]);
        return 2;
    }

    uint64_t *jitter_ns = (uint64_t *)calloc((size_t)samples, sizeof(uint64_t));
    if (!jitter_ns) return 1;

    struct timespec next;
    clock_gettime(CLOCK_MONOTONIC, &next);
    const uint64_t step_ns = (uint64_t)period_us * 1000ULL;

    for (long i = 0; i < samples; ++i) {
        uint64_t target = ts_ns(&next) + step_ns;
        next.tv_sec = (time_t)(target / 1000000000ULL);
        next.tv_nsec = (long)(target % 1000000000ULL);
        while (clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &next, NULL) == EINTR) {}
        struct timespec actual;
        clock_gettime(CLOCK_MONOTONIC, &actual);
        const uint64_t now = ts_ns(&actual);
        jitter_ns[i] = (now > target) ? (now - target) : 0ULL;
    }

    qsort(jitter_ns, (size_t)samples, sizeof(uint64_t), cmp_u64);
    const uint64_t p50 = jitter_ns[(size_t)samples / 2];
    const uint64_t p99 = jitter_ns[((size_t)samples * 99) / 100];
    const uint64_t max = jitter_ns[(size_t)samples - 1];
    printf("{\"samples\":%ld,\"period_us\":%ld,\"p50_us\":%.2f,\"p99_us\":%.2f,\"max_us\":%.2f}\n",
           samples, period_us, (double)p50 / 1000.0, (double)p99 / 1000.0, (double)max / 1000.0);
    free(jitter_ns);
    return 0;
}
