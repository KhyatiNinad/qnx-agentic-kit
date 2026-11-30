#include <sys/neutrino.h>
#include <stddef.h>

int send_telemetry(int coid, const void *msg, size_t len) {
    /* Missing TimerTimeout() guard before MsgSend() */
    int rc = MsgSend(coid, msg, len, NULL, 0);
    return rc;
}
