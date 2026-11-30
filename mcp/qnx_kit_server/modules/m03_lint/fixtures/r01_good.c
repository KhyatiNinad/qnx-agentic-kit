#include <sys/neutrino.h>
#include <errno.h>

int init_server_channel(void) {
    /* Priority inheritance enabled by omitting _NTO_CHF_FIXED_PRIORITY */
    int chid = ChannelCreate(0);
    if (chid == -1) {
        return -errno;
    }
    return chid;
}
