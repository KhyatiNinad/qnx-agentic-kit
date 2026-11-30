#ifdef __QNXNTO__
#include <sys/iofunc.h>
#include <sys/dispatch.h>
#endif
#include <stddef.h>

int start_resmgr_stub(const char *mount_path) {
#ifdef __QNXNTO__
    dispatch_t *dpp = dispatch_create();
    if (!dpp) return -1;
    resmgr_attr_t attr = {0};
    static resmgr_connect_funcs_t cfuncs;
    static resmgr_io_funcs_t ifuncs;
    static iofunc_attr_t io_attr;
    iofunc_func_init(_RESMGR_CONNECT_NFUNCS, &cfuncs, _RESMGR_IO_NFUNCS, &ifuncs);
    iofunc_attr_init(&io_attr, S_IFCHR | 0660, NULL, NULL);
    int id = resmgr_attach(dpp, &attr, mount_path, _FTYPE_ANY, 0, &cfuncs, &ifuncs, &io_attr);
    return (id >= 0) ? 0 : -1;
#else
    (void)mount_path;
    return 0;
#endif
}
