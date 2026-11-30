#include <sys/neutrino.h>
#include <stdint.h>
#include <time.h>

int send_telemetry(int coid, const void *msg, size_t len) {
    uint64_t timeout_ns = 5000000ULL;
    TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_SEND | _NTO_TIMEOUT_REPLY,
                 NULL, &timeout_ns, NULL);
    int rc = MsgSend(coid, msg, len, NULL, 0);
    return rc;
}
