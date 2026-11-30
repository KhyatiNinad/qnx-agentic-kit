#include <errno.h>
#include <stdio.h>
#ifdef __QNXNTO__
#include <sys/dispatch.h>
#include <sys/neutrino.h>
#endif

int run_channel_server(const char *channel_name) {
#ifdef __QNXNTO__
    name_attach_t *att = name_attach(NULL, channel_name, 0);
    if (!att) return -1;
    struct _pulse pulse;
    struct _msg_info info;
    for (;;) {
        int rcvid = MsgReceive(att->chid, &pulse, sizeof(pulse), &info);
        if (rcvid == -1 && errno == EINTR) continue;
        if (rcvid == -1) break;
        if (rcvid == 0 && pulse.code == _PULSE_CODE_DISCONNECT) ConnectDetach(pulse.scoid);
        else if (rcvid > 0) MsgReply(rcvid, EOK, NULL, 0);
    }
    name_detach(att, 0);
    return 0;
#else
    (void)channel_name;
    return 0;
#endif
}
