#include <sys/neutrino.h>
#include <errno.h>

int init_server_channel(void) {
    /* Disables priority inheritance on the channel */
    int chid = ChannelCreate(_NTO_CHF_FIXED_PRIORITY);
    if (chid == -1) {
        return -errno;
    }
    return chid;
}
