/*
 * qnx_kit_run.c — Clean-room target-side execution, dumper pulse, /proc
 * identity/signal, and symlink-safe file helper for qnx-agentic-kit (QNX 8.0).
 *
 * QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
 *
 * Modes (single JSON object on stdout, except -X raw stream):
 *   qnx_kit_run [opts] -- prog [args...]      One-shot bounded run + dumper
 *   qnx_kit_run -B dir [opts] -- prog [args]  Background run (daemon + ctl FIFO)
 *   qnx_kit_run -P dir -O off -E off -L max   Poll background run
 *   qnx_kit_run -K dir [-w wait_ms]           Stop background run via ctl FIFO
 *   qnx_kit_run -H path [policy]              Hash/stat/policy check on file
 *   qnx_kit_run -X path -L max                Stream up to max bytes raw
 *   qnx_kit_run -l dir -L max                 List directory (lstat, no follow)
 *   qnx_kit_run -D rel -r root [-x deny] [-c] [-I tmp [-n]]  Safe dir/install
 *   qnx_kit_run -Y pid                        Inspect /proc/<pid> identity
 *   qnx_kit_run -Z pid -T start_ns -q path -s SIG -w grace_ms [-f] [policy]
 *   qnx_kit_run -G dir -k keep -a age_s       Prune stale run/app dirs
 *   qnx_kit_run -V                            Print helper version JSON
 */

#define _POSIX_C_SOURCE 200809L
#include <ctype.h>
#include <devctl.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <limits.h>
#include <poll.h>
#include <pthread.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/dcmd_dumper.h>
#include <sys/neutrino.h>
#include <sys/procfs.h>
#include <sys/siginfo.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#ifndef QAK_RUNNER_VER
#define QAK_RUNNER_VER "0.2.0"
#endif

#define QAK_DUMP_PULSE_CODE (_PULSE_CODE_MINAVAIL + 9)
#define QAK_MAX_ENV 64
#define QAK_MAX_LIST 1000
#define QAK_MAX_ROOTS 16
#define QAK_MAX_NAMES 64

static volatile sig_atomic_t g_child_pid = 0;
static volatile sig_atomic_t g_stop_sig = 0;

static void kill_group_async(void) {
    pid_t p = (pid_t)g_child_pid;
    if (p > 0) {
        if (kill(-p, SIGKILL) == -1) {
            kill(p, SIGKILL);
        }
    }
}

static void handle_stop_sig(int signo) {
    g_stop_sig = signo;
    kill_group_async();
}

static void handle_deadline_sig(int signo) {
    (void)signo;
    kill_group_async();
}

static uint64_t mono_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000ULL + (uint64_t)ts.tv_nsec / 1000000ULL;
}

/* ------------------------------------------------------------------ JSON */

static void json_str(FILE *out, const char *s, size_t n) {
    fputc('"', out);
    for (size_t i = 0; i < n; i++) {
        unsigned char c = (unsigned char)s[i];
        switch (c) {
        case '"':  fputs("\\\"", out); break;
        case '\\': fputs("\\\\", out); break;
        case '\n': fputs("\\n", out); break;
        case '\r': fputs("\\r", out); break;
        case '\t': fputs("\\t", out); break;
        default:
            if (c < 0x20 || c == 0x7f) {
                fprintf(out, "\\u%04x", c);
            } else {
                fputc(c, out);
            }
        }
    }
    fputc('"', out);
}

static void json_cstr(FILE *out, const char *s) {
    if (!s) {
        fputs("null", out);
    } else {
        json_str(out, s, strlen(s));
    }
}

/* ------------------------------------------------------------------ SHA-256 */

typedef struct {
    uint32_t state[8];
    uint64_t bitlen;
    uint8_t data[64];
    size_t datalen;
} sha256_ctx_t;

static const uint32_t SHA_K[64] = {
    0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u, 0x3956c25bu, 0x59f111f1u, 0x923f82a4u, 0xab1c5ed5u,
    0xd807aa98u, 0x12835b01u, 0x243185beu, 0x550c7dc3u, 0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u, 0xc19bf174u,
    0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu, 0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau,
    0x983e5152u, 0xa831c66du, 0xb00327c8u, 0xbf597fc7u, 0xc6e00bf3u, 0xd5a79147u, 0x06ca6351u, 0x14292967u,
    0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu, 0x53380d13u, 0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u,
    0xa2bfe8a1u, 0xa81a664bu, 0xc24b8b70u, 0xc76c51a3u, 0xd192e819u, 0xd6990624u, 0xf40e3585u, 0x106aa070u,
    0x19a4c116u, 0x1e376c08u, 0x2748774cu, 0x34b0bcb5u, 0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu, 0x682e6ff3u,
    0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u, 0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u
};

#define ROR32(x, n) (((x) >> (n)) | ((x) << (32 - (n))))

static void sha256_transform(sha256_ctx_t *ctx, const uint8_t data[64]) {
    uint32_t m[64];
    for (int i = 0, j = 0; i < 16; i++, j += 4) {
        m[i] = ((uint32_t)data[j] << 24) | ((uint32_t)data[j + 1] << 16) |
               ((uint32_t)data[j + 2] << 8) | (uint32_t)data[j + 3];
    }
    for (int i = 16; i < 64; i++) {
        uint32_t s0 = ROR32(m[i - 15], 7) ^ ROR32(m[i - 15], 18) ^ (m[i - 15] >> 3);
        uint32_t s1 = ROR32(m[i - 2], 17) ^ ROR32(m[i - 2], 19) ^ (m[i - 2] >> 10);
        m[i] = m[i - 16] + s0 + m[i - 7] + s1;
    }
    uint32_t a = ctx->state[0], b = ctx->state[1], c = ctx->state[2], d = ctx->state[3];
    uint32_t e = ctx->state[4], f = ctx->state[5], g = ctx->state[6], h = ctx->state[7];
    for (int i = 0; i < 64; i++) {
        uint32_t S1 = ROR32(e, 6) ^ ROR32(e, 11) ^ ROR32(e, 25);
        uint32_t ch = (e & f) ^ ((~e) & g);
        uint32_t t1 = h + S1 + ch + SHA_K[i] + m[i];
        uint32_t S0 = ROR32(a, 2) ^ ROR32(a, 13) ^ ROR32(a, 22);
        uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
        uint32_t t2 = S0 + maj;
        h = g; g = f; f = e; e = d + t1;
        d = c; c = b; b = a; a = t1 + t2;
    }
    ctx->state[0] += a; ctx->state[1] += b; ctx->state[2] += c; ctx->state[3] += d;
    ctx->state[4] += e; ctx->state[5] += f; ctx->state[6] += g; ctx->state[7] += h;
}

static void sha256_init(sha256_ctx_t *ctx) {
    ctx->datalen = 0;
    ctx->bitlen = 0;
    ctx->state[0] = 0x6a09e667u; ctx->state[1] = 0xbb67ae85u;
    ctx->state[2] = 0x3c6ef372u; ctx->state[3] = 0xa54ff53au;
    ctx->state[4] = 0x510e527fu; ctx->state[5] = 0x9b05688cu;
    ctx->state[6] = 0x1f83d9abu; ctx->state[7] = 0x5be0cd19u;
}

static void sha256_update(sha256_ctx_t *ctx, const uint8_t *in, size_t len) {
    for (size_t i = 0; i < len; i++) {
        ctx->data[ctx->datalen++] = in[i];
        if (ctx->datalen == 64) {
            sha256_transform(ctx, ctx->data);
            ctx->bitlen += 512;
            ctx->datalen = 0;
        }
    }
}

static void sha256_final_hex(sha256_ctx_t *ctx, char hex_out[65]) {
    size_t i = ctx->datalen;
    if (ctx->datalen < 56) {
        ctx->data[i++] = 0x80;
        while (i < 56) ctx->data[i++] = 0x00;
    } else {
        ctx->data[i++] = 0x80;
        while (i < 64) ctx->data[i++] = 0x00;
        sha256_transform(ctx, ctx->data);
        memset(ctx->data, 0, 56);
    }
    ctx->bitlen += (uint64_t)ctx->datalen * 8ULL;
    for (int j = 0; j < 8; j++) {
        ctx->data[63 - j] = (uint8_t)((ctx->bitlen >> (j * 8)) & 0xffu);
    }
    sha256_transform(ctx, ctx->data);
    for (int w = 0; w < 8; w++) {
        snprintf(hex_out + w * 8, 9, "%08x", ctx->state[w]);
    }
    hex_out[64] = '\0';
}

static int hash_fd_sha256(int fd, char hex_out[65]) {
    sha256_ctx_t ctx;
    uint8_t buf[32768];
    sha256_init(&ctx);
    for (;;) {
        ssize_t n = read(fd, buf, sizeof(buf));
        if (n < 0) {
            if (errno == EINTR) continue;
            return -1;
        }
        if (n == 0) break;
        sha256_update(&ctx, buf, (size_t)n);
    }
    sha256_final_hex(&ctx, hex_out);
    return 0;
}

/* ------------------------------------------------------------------ Policy */

typedef struct {
    const char *deny_dir;
    const char *allow_roots[QAK_MAX_ROOTS];
    int n_allow;
    const char *forbid_dirs[QAK_MAX_ROOTS];
    int n_forbid;
    const char *forbid_names[QAK_MAX_NAMES];
    int n_names;
} policy_t;

static int path_under(const char *path, const char *prefix) {
    if (!path || !prefix) return 0;
    size_t plen = strlen(prefix);
    while (plen > 1 && prefix[plen - 1] == '/') plen--;
    if (strncmp(path, prefix, plen) != 0) return 0;
    return path[plen] == '\0' || path[plen] == '/' || plen == 1;
}

static const char *base_of(const char *path) {
    const char *sl = strrchr(path, '/');
    return sl ? sl + 1 : path;
}

static int check_path_policy(const policy_t *pol, const char *given, const char *resolved, char *why, size_t why_sz) {
    const char *paths[2] = {given, resolved};
    for (int k = 0; k < 2; k++) {
        const char *p = paths[k];
        if (!p) continue;
        if (pol->deny_dir && path_under(p, pol->deny_dir)) {
            snprintf(why, why_sz, "path %s lies inside managed directory %s", p, pol->deny_dir);
            return -1;
        }
        for (int i = 0; i < pol->n_forbid; i++) {
            if (path_under(p, pol->forbid_dirs[i])) {
                snprintf(why, why_sz, "path %s lies inside forbidden directory %s", p, pol->forbid_dirs[i]);
                return -1;
            }
        }
        if (pol->n_allow > 0) {
            int ok = 0;
            for (int i = 0; i < pol->n_allow; i++) {
                if (path_under(p, pol->allow_roots[i])) {
                    ok = 1;
                    break;
                }
            }
            if (!ok) {
                snprintf(why, why_sz, "path %s is outside allowed roots", p);
                return -1;
            }
        }
        const char *bn = base_of(p);
        for (int i = 0; i < pol->n_names; i++) {
            if (strcmp(bn, pol->forbid_names[i]) == 0) {
                snprintf(why, why_sz, "executable name %s is forbidden", bn);
                return -1;
            }
        }
    }
    return 0;
}

/* ------------------------------------------------------------------ Dumper */

typedef struct {
    int chid;
    int coid;
    int dumper_fd;
    struct sigevent event;
    int registered;
} dumper_state_t;

typedef struct {
    int fd;
    int cmd;
    void *buf;
    int len;
    int rc;
    int err;
} devctl_call_t;

static void *devctl_worker(void *arg) {
    devctl_call_t *c = (devctl_call_t *)arg;
    uint64_t ns = 2000000000ULL;
    if (TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_SEND | _NTO_TIMEOUT_REPLY, NULL, &ns, NULL) == -1) {
        c->rc = -1;
        c->err = errno;
        return NULL;
    }
    int e = devctl(c->fd, c->cmd, c->buf, (size_t)c->len, NULL);
    c->rc = (e == EOK) ? 0 : -1;
    c->err = e;
    return NULL;
}

static int bounded_devctl(int fd, int cmd, void *buf, int len) {
    devctl_call_t call = {fd, cmd, buf, len, -1, ETIMEDOUT};
    pthread_t th;
    if (pthread_create(&th, NULL, devctl_worker, &call) != 0) {
        return -1;
    }
    struct timespec ts;
    clock_gettime(CLOCK_REALTIME, &ts);
    ts.tv_sec += 3;
    if (pthread_timedjoin(th, NULL, &ts) != 0) {
        pthread_detach(th);
        errno = ETIMEDOUT;
        return -1;
    }
    if (call.rc != 0) {
        errno = call.err;
        return -1;
    }
    return 0;
}

static void dumper_setup(dumper_state_t *ds) {
    memset(ds, 0, sizeof(*ds));
    ds->chid = -1;
    ds->coid = -1;
    ds->dumper_fd = -1;
    ds->chid = ChannelCreate(_NTO_CHF_PRIVATE);
    if (ds->chid < 0) return;
    ds->coid = ConnectAttach(0, 0, ds->chid, _NTO_SIDE_CHANNEL, 0);
    if (ds->coid < 0) return;
    ds->dumper_fd = open("/proc/dumper", O_RDONLY);
    if (ds->dumper_fd < 0) return;
    SIGEV_PULSE_INIT(&ds->event, ds->coid, -1, QAK_DUMP_PULSE_CODE, 0);
    if (MsgRegisterEvent(&ds->event, ds->dumper_fd) == -1) return;
    if (bounded_devctl(ds->dumper_fd, DCMD_DUMPER_NOTIFYEVENT, &ds->event, sizeof(ds->event)) == 0) {
        ds->registered = 1;
    }
}

static void dumper_cleanup(dumper_state_t *ds) {
    if (ds->registered && ds->dumper_fd >= 0) {
        struct sigevent ev = ds->event;
        bounded_devctl(ds->dumper_fd, DCMD_DUMPER_REMOVEEVENT, &ev, sizeof(ev));
        MsgUnregisterEvent(&ds->event);
    }
    if (ds->dumper_fd >= 0) close(ds->dumper_fd);
    if (ds->coid >= 0) ConnectDetach(ds->coid);
    if (ds->chid >= 0) ChannelDestroy(ds->chid);
}

static int dumper_wait_path(dumper_state_t *ds, pid_t target_pid, int wait_ms, char *path_out, size_t path_sz, int *ready_ms) {
    if (!ds->registered) return -1;
    uint64_t t0 = mono_ms();
    uint64_t deadline = t0 + (uint64_t)(wait_ms > 0 ? wait_ms : 3000);
    for (;;) {
        uint64_t now = mono_ms();
        if (now >= deadline) {
            errno = ETIMEDOUT;
            return -1;
        }
        uint64_t rem_ns = (deadline - now) * 1000000ULL;
        struct _pulse pulse;
        if (TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_RECEIVE, NULL, &rem_ns, NULL) == -1) {
            return -1;
        }
        int rcv = MsgReceivePulse(ds->chid, &pulse, sizeof(pulse), NULL);
        if (rcv == -1) return -1;
        if (pulse.code == QAK_DUMP_PULSE_CODE && (pid_t)pulse.value.sival_int == target_pid) {
            *ready_ms = (int)(mono_ms() - t0);
            memset(path_out, 0, path_sz);
            if (bounded_devctl(ds->dumper_fd, DCMD_DUMPER_GETPATH, path_out, (int)path_sz) == 0 && path_out[0] != '\0') {
                return 0;
            }
            return -2;
        }
    }
}

static int is_core_signal(int sig) {
    return sig == SIGSEGV || sig == SIGBUS || sig == SIGFPE || sig == SIGILL || sig == SIGABRT || sig == SIGTRAP || sig == SIGQUIT || sig == SIGSYS;
}

/* ------------------------------------------------------------------ Process group helpers */

static int group_members_alive(pid_t pgid) {
    DIR *d = opendir("/proc");
    if (!d) return 0;
    int alive = 0;
    struct dirent *de;
    while ((de = readdir(d)) != NULL) {
        if (!isdigit((unsigned char)de->d_name[0])) continue;
        pid_t p = (pid_t)strtol(de->d_name, NULL, 10);
        if (p <= 1) continue;
        if (getpgid(p) == pgid && p != pgid) {
            alive = 1;
            break;
        }
    }
    closedir(d);
    return alive;
}

static int reap_group(pid_t pgid, int grace_ms) {
    kill(-pgid, SIGKILL);
    uint64_t deadline = mono_ms() + (uint64_t)grace_ms;
    while (mono_ms() < deadline) {
        if (!group_members_alive(pgid)) return 1;
        usleep(20000);
    }
    return !group_members_alive(pgid);
}

/* ------------------------------------------------------------------ One-shot / Run helper */

typedef struct {
    int timeout_ms;
    int max_bytes;
    int core_wait_ms;
    const char *cwd;
    const char *run_dir;
    const char *run_as;
    int watch_stdin;
    const char *envs[QAK_MAX_ENV];
    int n_envs;
    policy_t pol;
} run_opts_t;

static int parse_uid_gid(const char *s, uid_t *uid_out, gid_t *gid_out) {
    if (!s || !*s) return -1;
    char *colon = NULL;
    unsigned long u = strtoul(s, &colon, 10);
    if (!colon || *colon != ':' || u == 0) return -1;
    char *end = NULL;
    unsigned long g = strtoul(colon + 1, &end, 10);
    if (!end || *end != '\0' || g == 0) return -1;
    *uid_out = (uid_t)u;
    *gid_out = (gid_t)g;
    return 0;
}

static int drop_privileges(uid_t uid, gid_t gid) {
    gid_t g = gid;
    if (setgroups(1, &g) != 0) return -1;
    if (setgid(gid) != 0) return -1;
    if (setuid(uid) != 0) return -1;
    if (getuid() != uid || geteuid() != uid || getgid() != gid || getegid() != gid) return -1;
    if (setuid(0) == 0) return -1;
    return 0;
}

static int execute_oneshot(const run_opts_t *opts, char **prog_argv, FILE *json_out) {
    struct stat st;
    if (stat(prog_argv[0], &st) != 0 || !S_ISREG(st.st_mode) || access(prog_argv[0], X_OK) != 0) {
        fprintf(json_out, "{\"ok\":false,\"outcome\":\"exec_failed\",\"exec_error\":\"binary is not an executable regular file\"}\n");
        return 0;
    }
    char resolved[PATH_MAX];
    if (realpath(prog_argv[0], resolved)) {
        char why[256];
        if (check_path_policy(&opts->pol, prog_argv[0], resolved, why, sizeof(why)) != 0) {
            fputs("{\"ok\":false,\"outcome\":\"exec_failed\",\"exec_error\":", json_out);
            json_cstr(json_out, why);
            fputs("}\n", json_out);
            return 0;
        }
    }

    uid_t drop_uid = 0;
    gid_t drop_gid = 0;
    int do_drop = 0;
    if (opts->run_as) {
        if (parse_uid_gid(opts->run_as, &drop_uid, &drop_gid) != 0) {
            fprintf(json_out, "{\"ok\":false,\"outcome\":\"exec_failed\",\"exec_error\":\"invalid run_as uid:gid\"}\n");
            return 0;
        }
        do_drop = 1;
    }

    int active_fd = -1;
    if (opts->run_dir) {
        char lock_path[PATH_MAX];
        snprintf(lock_path, sizeof(lock_path), "%s/active", opts->run_dir);
        active_fd = open(lock_path, O_CREAT | O_RDWR, 0600);
        if (active_fd >= 0) {
            struct flock fl = {.l_type = F_WRLCK, .l_whence = SEEK_SET, .l_start = 0, .l_len = 0};
            fcntl(active_fd, F_SETLK, &fl);
        }
        if (do_drop) {
            chmod(opts->run_dir, 0711);
            char work_dir[PATH_MAX];
            snprintf(work_dir, sizeof(work_dir), "%s/work", opts->run_dir);
            mkdir(work_dir, 0700);
            chown(work_dir, drop_uid, drop_gid);
        }
    }

    int out_pipe[2], err_pipe[2], exec_pipe[2];
    if (pipe(out_pipe) != 0 || pipe(err_pipe) != 0 || pipe(exec_pipe) != 0) {
        fprintf(json_out, "{\"ok\":false,\"outcome\":\"exec_failed\",\"exec_error\":\"pipe failed\"}\n");
        if (active_fd >= 0) close(active_fd);
        return 1;
    }
    fcntl(exec_pipe[1], F_SETFD, FD_CLOEXEC);

    dumper_state_t ds;
    dumper_setup(&ds);

    struct sigaction sa_stop = {.sa_handler = handle_stop_sig};
    sigemptyset(&sa_stop.sa_mask);
    sigaction(SIGTERM, &sa_stop, NULL);
    sigaction(SIGINT, &sa_stop, NULL);
    sigaction(SIGHUP, &sa_stop, NULL);

    struct sigaction sa_alrm = {.sa_handler = handle_deadline_sig};
    sigemptyset(&sa_alrm.sa_mask);
    sigaction(SIGALRM, &sa_alrm, NULL);

    uint64_t t_start = mono_ms();
    pid_t pid = fork();
    if (pid < 0) {
        dumper_cleanup(&ds);
        if (active_fd >= 0) close(active_fd);
        fprintf(json_out, "{\"ok\":false,\"outcome\":\"exec_failed\",\"exec_error\":\"fork failed\"}\n");
        return 1;
    }

    if (pid == 0) {
        setpgid(0, 0);
        int devnull = open("/dev/null", O_RDONLY);
        if (devnull >= 0) {
            dup2(devnull, STDIN_FILENO);
            if (devnull > 2) close(devnull);
        }
        dup2(out_pipe[1], STDOUT_FILENO);
        dup2(err_pipe[1], STDERR_FILENO);
        close(out_pipe[0]); close(out_pipe[1]);
        close(err_pipe[0]); close(err_pipe[1]);
        close(exec_pipe[0]);

        if (do_drop && drop_privileges(drop_uid, drop_gid) != 0) {
            int e = errno ? errno : EPERM;
            (void)write(exec_pipe[1], &e, sizeof(e));
            _exit(126);
        }
        if (opts->cwd) {
            if (chdir(opts->cwd) != 0) {
                int e = errno ? errno : ENOENT;
                (void)write(exec_pipe[1], &e, sizeof(e));
                _exit(126);
            }
        } else if (do_drop && opts->run_dir) {
            char work_dir[PATH_MAX];
            snprintf(work_dir, sizeof(work_dir), "%s/work", opts->run_dir);
            (void)chdir(work_dir);
        }
        for (int i = 0; i < opts->n_envs; i++) {
            putenv((char *)opts->envs[i]);
        }
        execv(prog_argv[0], prog_argv);
        int e = errno ? errno : ENOEXEC;
        (void)write(exec_pipe[1], &e, sizeof(e));
        _exit(127);
    }

    setpgid(pid, pid);
    g_child_pid = pid;
    close(out_pipe[1]);
    close(err_pipe[1]);
    close(exec_pipe[1]);

    fcntl(out_pipe[0], F_SETFL, O_NONBLOCK);
    fcntl(err_pipe[0], F_SETFL, O_NONBLOCK);
    fcntl(exec_pipe[0], F_SETFL, O_NONBLOCK);

    timer_t timerid;
    int has_timer = 0;
    if (opts->timeout_ms > 0) {
        struct sigevent sev;
        memset(&sev, 0, sizeof(sev));
        sev.sigev_notify = SIGEV_SIGNAL;
        sev.sigev_signo = SIGALRM;
        if (timer_create(CLOCK_MONOTONIC, &sev, &timerid) == 0) {
            struct itimerspec its;
            memset(&its, 0, sizeof(its));
            its.it_value.tv_sec = opts->timeout_ms / 1000;
            its.it_value.tv_nsec = (long)(opts->timeout_ms % 1000) * 1000000L;
            if (timer_settime(timerid, 0, &its, NULL) == 0) has_timer = 1;
        }
    }

    size_t max_b = (size_t)(opts->max_bytes > 0 ? opts->max_bytes : (1 << 20));
    char *out_buf = malloc(max_b + 1);
    char *err_buf = malloc(max_b + 1);
    size_t out_len = 0, err_len = 0, out_tot = 0, err_tot = 0;
    int out_trunc = 0, err_trunc = 0, exec_err = 0, disconnected = 0, timed_out = 0;

    int out_open = 1, err_open = 1, exec_open = 1, stdin_open = opts->watch_stdin ? 1 : 0;
    uint64_t deadline_ms = opts->timeout_ms > 0 ? (t_start + (uint64_t)opts->timeout_ms) : 0;
    siginfo_t winfo;
    memset(&winfo, 0, sizeof(winfo));
    int exited_seen = 0;

    while (!exited_seen || out_open || err_open) {
        if (!exited_seen) {
            int wr = waitid(P_PID, (id_t)pid, &winfo, WEXITED | WNOWAIT | WNOHANG);
            if (wr == 0 && winfo.si_pid == pid) {
                exited_seen = 1;
            } else if (deadline_ms && mono_ms() >= deadline_ms && !timed_out) {
                timed_out = 1;
                kill_group_async();
            }
        }
        struct pollfd fds[4];
        nfds_t nf = 0;
        int i_out = -1, i_err = -1, i_ex = -1, i_in = -1;
        if (out_open) { i_out = (int)nf; fds[nf++] = (struct pollfd){out_pipe[0], POLLIN, 0}; }
        if (err_open) { i_err = (int)nf; fds[nf++] = (struct pollfd){err_pipe[0], POLLIN, 0}; }
        if (exec_open) { i_ex = (int)nf; fds[nf++] = (struct pollfd){exec_pipe[0], POLLIN, 0}; }
        if (stdin_open) { i_in = (int)nf; fds[nf++] = (struct pollfd){STDIN_FILENO, POLLIN, 0}; }
        if (nf == 0) break;
        poll(fds, nf, exited_seen ? 50 : 100);

        char tmp[8192];
        if (i_out >= 0 && (fds[i_out].revents & (POLLIN | POLLHUP | POLLERR))) {
            ssize_t n = read(out_pipe[0], tmp, sizeof(tmp));
            if (n > 0) {
                out_tot += (size_t)n;
                if (out_len < max_b) {
                    size_t take = (size_t)n < (max_b - out_len) ? (size_t)n : (max_b - out_len);
                    if (out_buf) memcpy(out_buf + out_len, tmp, take);
                    out_len += take;
                    if (take < (size_t)n) out_trunc = 1;
                } else {
                    out_trunc = 1;
                }
            } else if (n == 0 || (n < 0 && errno != EAGAIN && errno != EINTR)) {
                out_open = 0;
            }
        }
        if (i_err >= 0 && (fds[i_err].revents & (POLLIN | POLLHUP | POLLERR))) {
            ssize_t n = read(err_pipe[0], tmp, sizeof(tmp));
            if (n > 0) {
                err_tot += (size_t)n;
                if (err_len < max_b) {
                    size_t take = (size_t)n < (max_b - err_len) ? (size_t)n : (max_b - err_len);
                    if (err_buf) memcpy(err_buf + err_len, tmp, take);
                    err_len += take;
                    if (take < (size_t)n) err_trunc = 1;
                } else {
                    err_trunc = 1;
                }
            } else if (n == 0 || (n < 0 && errno != EAGAIN && errno != EINTR)) {
                err_open = 0;
            }
        }
        if (i_ex >= 0 && (fds[i_ex].revents & (POLLIN | POLLHUP))) {
            int code = 0;
            ssize_t n = read(exec_pipe[0], &code, sizeof(code));
            if (n == sizeof(code)) exec_err = code;
            if (n <= 0 && errno != EAGAIN) exec_open = 0;
        }
        if (i_in >= 0 && (fds[i_in].revents & (POLLHUP | POLLERR | POLLIN))) {
            char c;
            ssize_t n = read(STDIN_FILENO, &c, 1);
            if (n <= 0 && errno != EAGAIN && errno != EINTR) {
                disconnected = 1;
                stdin_open = 0;
                kill_group_async();
            }
        }
        if (exited_seen && (out_open || err_open)) {
            static uint64_t grace_start = 0;
            if (!grace_start) grace_start = mono_ms();
            if (mono_ms() - grace_start > 300) break;
        }
    }

    if (has_timer) timer_delete(timerid);
    close(out_pipe[0]);
    close(err_pipe[0]);
    close(exec_pipe[0]);

    int group_clean = reap_group(pid, 1500);

    int core_ready_ms = -1;
    char dumper_core[PATH_MAX] = {0};
    char moved_core[PATH_MAX] = {0};
    const char *dumper_status = ds.registered ? "registered" : "unavailable";
    if (winfo.si_code == CLD_KILLED || winfo.si_code == CLD_DUMPED) {
        if (is_core_signal(winfo.si_status) && ds.registered) {
            int drc = dumper_wait_path(&ds, pid, opts->core_wait_ms, dumper_core, sizeof(dumper_core), &core_ready_ms);
            if (drc == 0) {
                dumper_status = "notified";
                if (opts->run_dir) {
                    const char *bn = base_of(dumper_core);
                    snprintf(moved_core, sizeof(moved_core), "%s/%s", opts->run_dir, bn);
                    if (do_drop) {
                        chown(dumper_core, 0, 0);
                        chmod(dumper_core, 0600);
                    }
                    if (rename(dumper_core, moved_core) != 0) {
                        moved_core[0] = '\0';
                    }
                }
            } else if (drc == -2) {
                dumper_status = "notified_no_path";
            } else {
                dumper_status = "timeout";
            }
        }
    }

    g_child_pid = 0;
    int wst = 0;
    waitpid(pid, &wst, 0);
    dumper_cleanup(&ds);
    if (active_fd >= 0) close(active_fd);

    const char *outcome = "exited";
    int exit_code = -1, sig_num = 0;
    if (exec_err) {
        outcome = "exec_failed";
    } else if (disconnected || g_stop_sig) {
        outcome = "stopped";
    } else if (timed_out) {
        outcome = "timeout";
    } else if (WIFEXITED(wst)) {
        exit_code = WEXITSTATUS(wst);
        outcome = "exited";
    } else if (WIFSIGNALED(wst)) {
        sig_num = WTERMSIG(wst);
        outcome = is_core_signal(sig_num) ? "crashed" : "killed";
    }

    if (out_buf) out_buf[out_len] = '\0';
    if (err_buf) err_buf[err_len] = '\0';

    fprintf(json_out,
        "{\"ok\":true,\"pid\":%d,\"outcome\":\"%s\",\"exit_code\":%d,\"signal\":%d,"
        "\"timed_out\":%s,\"disconnected\":%s,\"group_clean\":%s,"
        "\"duration_ms\":%llu,\"stdout_bytes\":%zu,\"stdout_truncated\":%s,"
        "\"stderr_bytes\":%zu,\"stderr_truncated\":%s,\"dumper\":\"%s\","
        "\"core_ready_ms\":%d,",
        (int)pid, outcome, exit_code, sig_num,
        timed_out ? "true" : "false", disconnected ? "true" : "false",
        group_clean ? "true" : "false", (unsigned long long)(mono_ms() - t_start),
        out_tot, out_trunc ? "true" : "false",
        err_tot, err_trunc ? "true" : "false", dumper_status, core_ready_ms);
    fputs("\"dumper_core_path\":", json_out); json_cstr(json_out, dumper_core[0] ? dumper_core : NULL);
    fputs(",\"core_path\":", json_out); json_cstr(json_out, moved_core[0] ? moved_core : (dumper_core[0] ? dumper_core : NULL));
    fputs(",\"stdout\":", json_out); json_str(json_out, out_buf ? out_buf : "", out_len);
    fputs(",\"stderr\":", json_out); json_str(json_out, err_buf ? err_buf : "", err_len);
    fputs("}\n", json_out);

    free(out_buf);
    free(err_buf);
    return 0;
}

/* ------------------------------------------------------------------ Subcommands */

static int mode_hash(const char *path, const policy_t *pol, int use_policy) {
    int fd = open(path, O_RDONLY | O_NONBLOCK);
    if (fd < 0) {
        fprintf(stdout, "{\"ok\":false,\"error\":");
        json_cstr(stdout, strerror(errno));
        fputs("}\n", stdout);
        return 1;
    }
    struct stat st;
    if (fstat(fd, &st) != 0 || !S_ISREG(st.st_mode)) {
        close(fd);
        fprintf(stdout, "{\"ok\":false,\"error\":\"not a regular file\"}\n");
        return 1;
    }
    char resolved[PATH_MAX];
    const char *rp = realpath(path, resolved) ? resolved : NULL;
    if (use_policy) {
        if (access(path, X_OK) != 0) {
            close(fd);
            fprintf(stdout, "{\"ok\":false,\"error\":\"file is not executable\"}\n");
            return 1;
        }
        char why[256];
        if (check_path_policy(pol, path, rp, why, sizeof(why)) != 0) {
            close(fd);
            fprintf(stdout, "{\"ok\":false,\"error\":");
            json_cstr(stdout, why);
            fputs("}\n", stdout);
            return 1;
        }
    }
    char hex[65];
    if (hash_fd_sha256(fd, hex) != 0) {
        close(fd);
        fprintf(stdout, "{\"ok\":false,\"error\":\"read failed\"}\n");
        return 1;
    }
    close(fd);
    fprintf(stdout, "{\"ok\":true,\"size\":%lld,\"mode\":\"%04o\",\"sha256\":\"%s\",\"real_path\":",
            (long long)st.st_size, (unsigned)(st.st_mode & 07777), hex);
    json_cstr(stdout, rp);
    fputs("}\n", stdout);
    return 0;
}

static int mode_read_raw(const char *path, size_t max_bytes) {
    int fd = open(path, O_RDONLY | O_NONBLOCK);
    if (fd < 0) return 1;
    struct stat st;
    if (fstat(fd, &st) != 0 || !S_ISREG(st.st_mode)) {
        close(fd);
        return 1;
    }
    uint8_t buf[32768];
    size_t sent = 0;
    while (sent < max_bytes) {
        size_t want = (max_bytes - sent) < sizeof(buf) ? (max_bytes - sent) : sizeof(buf);
        ssize_t n = read(fd, buf, want);
        if (n < 0) {
            if (errno == EINTR) continue;
            close(fd);
            return 1;
        }
        if (n == 0) break;
        if (fwrite(buf, 1, (size_t)n, stdout) != (size_t)n) {
            close(fd);
            return 1;
        }
        sent += (size_t)n;
    }
    close(fd);
    return 0;
}

static int mode_list_dir(const char *dir_path, int max_entries) {
    if (max_entries <= 0 || max_entries > QAK_MAX_LIST) max_entries = QAK_MAX_LIST;
    alarm(30);
    int dfd = open(dir_path, O_RDONLY | O_DIRECTORY);
    if (dfd < 0) {
        fprintf(stdout, "{\"ok\":false,\"error\":");
        json_cstr(stdout, strerror(errno));
        fputs("}\n", stdout);
        return 1;
    }
    struct stat dst;
    fstat(dfd, &dst);
    char resolved[PATH_MAX];
    int rp_ok = 0;
    if (realpath(dir_path, resolved)) {
        struct stat rst;
        if (stat(resolved, &rst) == 0 && rst.st_dev == dst.st_dev && rst.st_ino == dst.st_ino) {
            rp_ok = 1;
        }
    }
    DIR *d = fdopendir(dfd);
    if (!d) {
        close(dfd);
        fprintf(stdout, "{\"ok\":false,\"error\":\"fdopendir failed\"}\n");
        return 1;
    }
    fprintf(stdout, "{\"ok\":true,\"path\":");
    json_cstr(stdout, dir_path);
    fputs(",\"real_path\":", stdout);
    json_cstr(stdout, rp_ok ? resolved : NULL);
    fprintf(stdout, ",\"real_path_verified\":%s,\"entries\":[", rp_ok ? "true" : "false");

    int total = 0, returned = 0, truncated = 0, complete = 1;
    struct dirent *de;
    for (;;) {
        errno = 0;
        de = readdir(d);
        if (!de) {
            if (errno != 0) complete = 0;
            break;
        }
        if (strcmp(de->d_name, ".") == 0 || strcmp(de->d_name, "..") == 0) continue;
        total++;
        if (returned >= max_entries) {
            truncated = 1;
            continue;
        }
        struct stat est;
        if (fstatat(dfd, de->d_name, &est, AT_SYMLINK_NOFOLLOW) != 0) continue;
        const char *tp = S_ISREG(est.st_mode) ? "file" : S_ISDIR(est.st_mode) ? "dir" : S_ISLNK(est.st_mode) ? "symlink" : "other";
        char lbuf[PATH_MAX] = {0};
        if (S_ISLNK(est.st_mode)) {
            ssize_t ln = readlinkat(dfd, de->d_name, lbuf, sizeof(lbuf) - 1);
            if (ln >= 0) lbuf[ln] = '\0';
        }
        if (returned > 0) fputc(',', stdout);
        fputs("{\"name\":", stdout); json_cstr(stdout, de->d_name);
        fprintf(stdout, ",\"type\":\"%s\",\"size\":%lld,\"mode\":\"%04o\"", tp, (long long)est.st_size, (unsigned)(est.st_mode & 07777));
        if (S_ISLNK(est.st_mode)) {
            fputs(",\"link_target\":", stdout); json_cstr(stdout, lbuf);
        }
        fputc('}', stdout);
        returned++;
    }
    closedir(d);
    fprintf(stdout, "],\"total_entries\":%d,\"returned\":%d,\"truncated\":%s,\"complete\":%s}\n",
            total, returned, truncated ? "true" : "false", complete ? "true" : "false");
    return 0;
}

static int mode_install_safe(const char *rel, const char *root, const char *deny, int create_dirs, const char *tmp_src, int no_replace) {
    if (!rel || !root || rel[0] == '/') {
        fprintf(stdout, "{\"ok\":false,\"error\":\"invalid relative path\"}\n");
        return 1;
    }
    char root_real[PATH_MAX];
    if (!realpath(root, root_real)) {
        fprintf(stdout, "{\"ok\":false,\"error\":\"root not found\"}\n");
        return 1;
    }
    if (deny && path_under(root_real, deny)) {
        fprintf(stdout, "{\"ok\":false,\"error\":\"root inside denied directory\"}\n");
        return 1;
    }
    int cur_fd = open(root_real, O_RDONLY | O_DIRECTORY | O_NOFOLLOW);
    if (cur_fd < 0) {
        fprintf(stdout, "{\"ok\":false,\"error\":\"cannot open root\"}\n");
        return 1;
    }
    char copy_rel[PATH_MAX];
    snprintf(copy_rel, sizeof(copy_rel), "%s", rel);
    char *parts[64];
    int np = 0;
    char *tok = strtok(copy_rel, "/");
    while (tok && np < 64) {
        if (strcmp(tok, ".") == 0 || strcmp(tok, "..") == 0) {
            close(cur_fd);
            fprintf(stdout, "{\"ok\":false,\"error\":\"dot segment forbidden\"}\n");
            return 1;
        }
        parts[np++] = tok;
        tok = strtok(NULL, "/");
    }
    if (np == 0) {
        close(cur_fd);
        fprintf(stdout, "{\"ok\":false,\"error\":\"empty relative path\"}\n");
        return 1;
    }
    for (int i = 0; i < np - 1; i++) {
        if (create_dirs) mkdirat(cur_fd, parts[i], 0755);
        int next_fd = openat(cur_fd, parts[i], O_RDONLY | O_DIRECTORY | O_NOFOLLOW);
        close(cur_fd);
        if (next_fd < 0) {
            fprintf(stdout, "{\"ok\":false,\"error\":\"parent component missing or symlink\"}\n");
            return 1;
        }
        cur_fd = next_fd;
    }
    const char *leaf = parts[np - 1];
    struct stat lst;
    int exists = (fstatat(cur_fd, leaf, &lst, AT_SYMLINK_NOFOLLOW) == 0);
    if (exists && (S_ISDIR(lst.st_mode) || S_ISLNK(lst.st_mode))) {
        close(cur_fd);
        fprintf(stdout, "{\"ok\":false,\"error\":\"destination is a directory or symlink\"}\n");
        return 1;
    }
    if (tmp_src) {
        if (no_replace) {
            if (linkat(AT_FDCWD, tmp_src, cur_fd, leaf, 0) != 0) {
                int e = errno;
                close(cur_fd);
                fprintf(stdout, "{\"ok\":false,\"error\":\"file_exists\",\"detail\":");
                json_cstr(stdout, strerror(e));
                fputs("}\n", stdout);
                return 1;
            }
            unlink(tmp_src);
        } else {
            if (renameat(AT_FDCWD, tmp_src, cur_fd, leaf) != 0) {
                int e = errno;
                close(cur_fd);
                fprintf(stdout, "{\"ok\":false,\"error\":");
                json_cstr(stdout, strerror(e));
                fputs("}\n", stdout);
                return 1;
            }
        }
    }
    close(cur_fd);
    fprintf(stdout, "{\"ok\":true,\"existed\":%s}\n", exists ? "true" : "false");
    return 0;
}

static int parse_signal_name(const char *s) {
    if (strcmp(s, "TERM") == 0 || strcmp(s, "SIGTERM") == 0) return SIGTERM;
    if (strcmp(s, "KILL") == 0 || strcmp(s, "SIGKILL") == 0) return SIGKILL;
    if (strcmp(s, "INT") == 0 || strcmp(s, "SIGINT") == 0) return SIGINT;
    if (strcmp(s, "HUP") == 0 || strcmp(s, "SIGHUP") == 0) return SIGHUP;
    if (strcmp(s, "QUIT") == 0 || strcmp(s, "SIGQUIT") == 0) return SIGQUIT;
    if (strcmp(s, "USR1") == 0 || strcmp(s, "SIGUSR1") == 0) return SIGUSR1;
    if (strcmp(s, "USR2") == 0 || strcmp(s, "SIGUSR2") == 0) return SIGUSR2;
    return -1;
}

static int read_proc_exefile(pid_t pid, char *buf, size_t sz) {
    char p[64];
    snprintf(p, sizeof(p), "/proc/%d/exefile", (int)pid);
    int fd = open(p, O_RDONLY);
    if (fd < 0) return -1;
    ssize_t n = read(fd, buf, sz - 1);
    close(fd);
    if (n <= 0) return -1;
    buf[n] = '\0';
    while (n > 0 && (buf[n - 1] == '\n' || buf[n - 1] == '\0')) buf[--n] = '\0';
    return 0;
}

static int mode_proc_inspect(pid_t pid) {
    char p[64];
    snprintf(p, sizeof(p), "/proc/%d/ctl", (int)pid);
    int fd = open(p, O_RDONLY);
    if (fd < 0) {
        fprintf(stdout, "{\"ok\":false,\"error\":\"process_not_found\"}\n");
        return 1;
    }
    procfs_info info;
    memset(&info, 0, sizeof(info));
    if (devctl(fd, DCMD_PROC_INFO, &info, sizeof(info), NULL) != EOK) {
        close(fd);
        fprintf(stdout, "{\"ok\":false,\"error\":\"DCMD_PROC_INFO failed\"}\n");
        return 1;
    }
    struct {
        procfs_debuginfo d;
        char path[PATH_MAX];
    } dbg;
    memset(&dbg, 0, sizeof(dbg));
    const char *map_path = NULL;
    if (devctl(fd, DCMD_PROC_MAPDEBUG_BASE, &dbg, sizeof(dbg), NULL) == EOK) {
        map_path = dbg.d.path;
    }
    close(fd);
    char exefile[PATH_MAX] = {0};
    read_proc_exefile(pid, exefile, sizeof(exefile));
    int crit = (info.flags & _NTO_PF_CHECK) ? 1 : 0;
    fprintf(stdout, "{\"ok\":true,\"pid\":%d,\"ppid\":%d,\"start_ns\":%llu,\"crit_proc\":%s,\"exefile\":",
            (int)pid, (int)info.parent, (unsigned long long)info.start_time, crit ? "true" : "false");
    json_cstr(stdout, exefile[0] ? exefile : NULL);
    fputs(",\"map_path\":", stdout);
    json_cstr(stdout, map_path);
    fputs("}\n", stdout);
    return 0;
}

static int mode_proc_stop(pid_t pid, uint64_t expected_start_ns, const char *sig_name, int grace_ms, int force_kill, const policy_t *pol) {
    if (pid <= 1) {
        fprintf(stdout, "{\"ok\":false,\"error\":\"process_not_allowed\",\"detail\":\"refusing pid <= 1\"}\n");
        return 1;
    }
    int sig = parse_signal_name(sig_name ? sig_name : "TERM");
    if (sig < 0) {
        fprintf(stdout, "{\"ok\":false,\"error\":\"invalid_argument\",\"detail\":\"unsupported signal\"}\n");
        return 1;
    }
    char ctl_path[64];
    snprintf(ctl_path, sizeof(ctl_path), "/proc/%d/ctl", (int)pid);
    int fd = open(ctl_path, O_RDWR);
    if (fd < 0) {
        fprintf(stdout, "{\"ok\":false,\"error\":\"process_not_found\"}\n");
        return 1;
    }
    procfs_info info;
    if (devctl(fd, DCMD_PROC_INFO, &info, sizeof(info), NULL) != EOK) {
        close(fd);
        fprintf(stdout, "{\"ok\":false,\"error\":\"state_error\"}\n");
        return 1;
    }
    if ((uint64_t)info.start_time != expected_start_ns) {
        close(fd);
        fprintf(stdout, "{\"ok\":false,\"error\":\"process_not_found\",\"detail\":\"start_ns changed (PID reused or exec)\"}\n");
        return 1;
    }
    char exefile[PATH_MAX] = {0};
    char resolved[PATH_MAX] = {0};
    if (read_proc_exefile(pid, exefile, sizeof(exefile)) != 0 || !realpath(exefile, resolved)) {
        close(fd);
        fprintf(stdout, "{\"ok\":false,\"error\":\"process_not_allowed\",\"detail\":\"executable path unresolvable\"}\n");
        return 1;
    }
    char why[256];
    if (check_path_policy(pol, exefile, resolved, why, sizeof(why)) != 0) {
        close(fd);
        fprintf(stdout, "{\"ok\":false,\"error\":\"process_not_allowed\",\"detail\":");
        json_cstr(stdout, why);
        fputs("}\n", stdout);
        return 1;
    }
    procfs_signal psig = {.pid = pid, .tid = 0, .signo = sig, .code = 0, .value = 0};
    if (devctl(fd, DCMD_PROC_SIGNAL, &psig, sizeof(psig), NULL) != EOK) {
        close(fd);
        fprintf(stdout, "{\"ok\":false,\"error\":\"signal_failed\"}\n");
        return 1;
    }
    int exited = 0;
    uint64_t deadline = mono_ms() + (uint64_t)(grace_ms > 0 ? grace_ms : 1000);
    while (mono_ms() < deadline) {
        if (devctl(fd, DCMD_PROC_INFO, &info, sizeof(info), NULL) != EOK ||
            (info.flags & (_NTO_PF_TERMING | _NTO_PF_ZOMBIE))) {
            exited = 1;
            break;
        }
        usleep(20000);
    }
    int sigkill_sent = 0;
    if (!exited && force_kill) {
        if (devctl(fd, DCMD_PROC_INFO, &info, sizeof(info), NULL) == EOK &&
            (uint64_t)info.start_time == expected_start_ns) {
            procfs_signal ksig = {.pid = pid, .tid = 0, .signo = SIGKILL, .code = 0, .value = 0};
            if (devctl(fd, DCMD_PROC_SIGNAL, &ksig, sizeof(ksig), NULL) == EOK) {
                sigkill_sent = 1;
                uint64_t kd = mono_ms() + 2000;
                while (mono_ms() < kd) {
                    if (devctl(fd, DCMD_PROC_INFO, &info, sizeof(info), NULL) != EOK ||
                        (info.flags & (_NTO_PF_TERMING | _NTO_PF_ZOMBIE))) {
                        exited = 1;
                        break;
                    }
                    usleep(20000);
                }
            }
        }
    }
    close(fd);
    fprintf(stdout,
        "{\"ok\":true,\"pid\":%d,\"signal\":\"%s\",\"signal_sent\":true,\"sigkill_sent\":%s,"
        "\"exited\":%s,\"still_running\":%s,\"executable\":",
        (int)pid, sig_name ? sig_name : "TERM", sigkill_sent ? "true" : "false",
        exited ? "true" : "false", exited ? "false" : "true");
    json_cstr(stdout, exefile);
    fputs(",\"real_path\":", stdout);
    json_cstr(stdout, resolved);
    fputs("}\n", stdout);
    return 0;
}

/* ------------------------------------------------------------------ Background runs (-B / -P / -K) & Prune (-G) */

static int fd_locked(const char *path) {
    int fd = open(path, O_RDONLY);
    if (fd < 0) return 0;
    struct flock fl = {.l_type = F_WRLCK, .l_whence = SEEK_SET, .l_start = 0, .l_len = 0};
    int locked = (fcntl(fd, F_GETLK, &fl) == 0 && fl.l_type != F_UNLCK);
    close(fd);
    return locked;
}

static int mode_bg_start(const char *bg_dir, const run_opts_t *opts, char **prog_argv) {
    mkdir(bg_dir, 0700);
    char ctl_path[PATH_MAX], ack_pipe_p[PATH_MAX], status_tmp[PATH_MAX], status_fin[PATH_MAX];
    snprintf(ctl_path, sizeof(ctl_path), "%s/ctl", bg_dir);
    snprintf(status_tmp, sizeof(status_tmp), "%s/.status.json.tmp", bg_dir);
    snprintf(status_fin, sizeof(status_fin), "%s/status.json", bg_dir);
    (void)ack_pipe_p;
    unlink(ctl_path);
    if (mkfifo(ctl_path, 0600) != 0) {
        fprintf(stdout, "{\"ok\":false,\"error\":\"mkfifo failed\"}\n");
        return 1;
    }
    int ack_fd[2];
    if (pipe(ack_fd) != 0) {
        fprintf(stdout, "{\"ok\":false,\"error\":\"pipe failed\"}\n");
        return 1;
    }
    pid_t daemon_pid = fork();
    if (daemon_pid < 0) {
        close(ack_fd[0]); close(ack_fd[1]);
        fprintf(stdout, "{\"ok\":false,\"error\":\"fork failed\"}\n");
        return 1;
    }
    if (daemon_pid == 0) {
        close(ack_fd[0]);
        setsid();
        char lock_path[PATH_MAX], out_p[PATH_MAX], err_p[PATH_MAX];
        snprintf(lock_path, sizeof(lock_path), "%s/runner.pid", bg_dir);
        snprintf(out_p, sizeof(out_p), "%s/stdout", bg_dir);
        snprintf(err_p, sizeof(err_p), "%s/stderr", bg_dir);
        int lfd = open(lock_path, O_CREAT | O_RDWR, 0600);
        if (lfd >= 0) {
            struct flock fl = {.l_type = F_WRLCK, .l_whence = SEEK_SET, .l_start = 0, .l_len = 0};
            fcntl(lfd, F_SETLK, &fl);
            char pids[32];
            snprintf(pids, sizeof(pids), "%d\n", (int)getpid());
            (void)write(lfd, pids, strlen(pids));
        }
        int ctl_fd = open(ctl_path, O_RDONLY | O_NONBLOCK);
        int out_fd = open(out_p, O_CREAT | O_WRONLY | O_TRUNC, 0600);
        int err_fd = open(err_p, O_CREAT | O_WRONLY | O_TRUNC, 0600);
        int cpid = fork();
        if (cpid == 0) {
            setpgid(0, 0);
            int dn = open("/dev/null", O_RDONLY);
            if (dn >= 0) { dup2(dn, STDIN_FILENO); if (dn > 2) close(dn); }
            if (out_fd >= 0) { dup2(out_fd, STDOUT_FILENO); close(out_fd); }
            if (err_fd >= 0) { dup2(err_fd, STDERR_FILENO); close(err_fd); }
            if (ctl_fd >= 0) close(ctl_fd);
            if (lfd >= 0) close(lfd);
            close(ack_fd[1]);
            for (int i = 0; i < opts->n_envs; i++) putenv((char *)opts->envs[i]);
            if (opts->cwd) (void)chdir(opts->cwd);
            execv(prog_argv[0], prog_argv);
            _exit(127);
        }
        if (out_fd >= 0) close(out_fd);
        if (err_fd >= 0) close(err_fd);
        setpgid(cpid, cpid);
        g_child_pid = cpid;
        char ack_msg[128];
        snprintf(ack_msg, sizeof(ack_msg), "{\"ok\":true,\"started\":true,\"pid\":%d,\"runner_pid\":%d}\n",
                 (int)cpid, (int)getpid());
        (void)write(ack_fd[1], ack_msg, strlen(ack_msg));
        close(ack_fd[1]);

        uint64_t dl = opts->timeout_ms > 0 ? (mono_ms() + (uint64_t)opts->timeout_ms) : 0;
        int stopped_req = 0, timed_out = 0;
        int wst = 0;
        for (;;) {
            pid_t w = waitpid(cpid, &wst, WNOHANG);
            if (w == cpid) break;
            if (dl && mono_ms() >= dl && !timed_out) {
                timed_out = 1;
                kill(-cpid, SIGKILL);
            }
            if (ctl_fd >= 0) {
                struct pollfd pfd = {ctl_fd, POLLIN, 0};
                if (poll(&pfd, 1, 100) > 0 && (pfd.revents & POLLIN)) {
                    char cmdb[64] = {0};
                    ssize_t n = read(ctl_fd, cmdb, sizeof(cmdb) - 1);
                    if (n > 0 && strstr(cmdb, "stop")) {
                        stopped_req = 1;
                        kill(-cpid, SIGTERM);
                        usleep(300000);
                        kill(-cpid, SIGKILL);
                    }
                }
            } else {
                usleep(100000);
            }
        }
        reap_group(cpid, 1000);
        const char *outcome = stopped_req ? "stopped" : (timed_out ? "timeout" : (WIFSIGNALED(wst) ? "crashed" : "exited"));
        int ec = WIFEXITED(wst) ? WEXITSTATUS(wst) : -1;
        FILE *sf = fopen(status_tmp, "w");
        if (sf) {
            fprintf(sf, "{\"ok\":true,\"pid\":%d,\"outcome\":\"%s\",\"exit_code\":%d}\n", (int)cpid, outcome, ec);
            fclose(sf);
            rename(status_tmp, status_fin);
        }
        if (ctl_fd >= 0) close(ctl_fd);
        if (lfd >= 0) close(lfd);
        _exit(0);
    }

    close(ack_fd[1]);
    struct pollfd pfd = {ack_fd[0], POLLIN, 0};
    if (poll(&pfd, 1, 10000) > 0) {
        char buf[256] = {0};
        ssize_t n = read(ack_fd[0], buf, sizeof(buf) - 1);
        close(ack_fd[0]);
        if (n > 0) {
            fwrite(buf, 1, (size_t)n, stdout);
            return 0;
        }
    }
    close(ack_fd[0]);
    kill(daemon_pid, SIGKILL);
    waitpid(daemon_pid, NULL, 0);
    fprintf(stdout, "{\"ok\":false,\"started\":false,\"error\":\"daemon ack timeout\"}\n");
    return 1;
}

static void emit_slice(FILE *out, const char *path, size_t off, size_t max_b, size_t *next_out, size_t *total_out) {
    struct stat st;
    if (stat(path, &st) != 0) {
        *next_out = off;
        *total_out = 0;
        fputs("\"\"", out);
        return;
    }
    *total_out = (size_t)st.st_size;
    if (off >= (size_t)st.st_size) {
        *next_out = (size_t)st.st_size;
        fputs("\"\"", out);
        return;
    }
    int fd = open(path, O_RDONLY);
    if (fd < 0 || lseek(fd, (off_t)off, SEEK_SET) < 0) {
        if (fd >= 0) close(fd);
        *next_out = off;
        fputs("\"\"", out);
        return;
    }
    size_t want = ((size_t)st.st_size - off) < max_b ? ((size_t)st.st_size - off) : max_b;
    char *buf = malloc(want + 1);
    ssize_t n = buf ? read(fd, buf, want) : -1;
    close(fd);
    if (n > 0) {
        *next_out = off + (size_t)n;
        json_str(out, buf, (size_t)n);
    } else {
        *next_out = off;
        fputs("\"\"", out);
    }
    free(buf);
}

static int mode_bg_poll(const char *bg_dir, size_t out_off, size_t err_off, size_t max_b) {
    char lock_path[PATH_MAX], out_p[PATH_MAX], err_p[PATH_MAX], status_p[PATH_MAX];
    snprintf(lock_path, sizeof(lock_path), "%s/runner.pid", bg_dir);
    snprintf(out_p, sizeof(out_p), "%s/stdout", bg_dir);
    snprintf(err_p, sizeof(err_p), "%s/stderr", bg_dir);
    snprintf(status_p, sizeof(status_p), "%s/status.json", bg_dir);
    int alive = fd_locked(lock_path);
    size_t out_next = out_off, err_next = err_off, out_sz = 0, err_sz = 0;
    fputs("{\"ok\":true,\"alive\":", stdout);
    fputs(alive ? "true" : "false", stdout);
    fputs(",\"stdout\":", stdout); emit_slice(stdout, out_p, out_off, max_b, &out_next, &out_sz);
    fputs(",\"stderr\":", stdout); emit_slice(stdout, err_p, err_off, max_b, &err_next, &err_sz);
    fprintf(stdout, ",\"stdout_next\":%zu,\"stdout_size\":%zu,\"stderr_next\":%zu,\"stderr_size\":%zu",
            out_next, out_sz, err_next, err_sz);
    FILE *sf = fopen(status_p, "r");
    if (sf) {
        char sb[512] = {0};
        size_t rn = fread(sb, 1, sizeof(sb) - 1, sf);
        fclose(sf);
        if (rn > 0) {
            fputs(",\"result\":", stdout);
            fwrite(sb, 1, rn, stdout);
        }
    }
    fputs("}\n", stdout);
    return 0;
}

static int mode_bg_stop(const char *bg_dir, int wait_ms) {
    char lock_path[PATH_MAX], ctl_path[PATH_MAX];
    snprintf(lock_path, sizeof(lock_path), "%s/runner.pid", bg_dir);
    snprintf(ctl_path, sizeof(ctl_path), "%s/ctl", bg_dir);
    int was_running = fd_locked(lock_path);
    int ack = 0;
    if (was_running) {
        int cfd = open(ctl_path, O_WRONLY | O_NONBLOCK);
        if (cfd >= 0) {
            ack = (write(cfd, "stop\n", 5) == 5);
            close(cfd);
        }
        uint64_t dl = mono_ms() + (uint64_t)(wait_ms > 0 ? wait_ms : 3000);
        while (mono_ms() < dl && fd_locked(lock_path)) {
            usleep(50000);
        }
    }
    int still = fd_locked(lock_path);
    fprintf(stdout, "{\"ok\":true,\"was_running\":%s,\"acknowledged\":%s,\"still_running\":%s}\n",
            was_running ? "true" : "false", ack ? "true" : "false", still ? "true" : "false");
    return 0;
}

/* ------------------------------------------------------------------ main */

int main(int argc, char **argv) {
    if (argc >= 2 && strcmp(argv[1], "-V") == 0) {
        fprintf(stdout, "{\"ok\":true,\"version\":\"%s\"}\n", QAK_RUNNER_VER);
        return 0;
    }

    run_opts_t opts;
    memset(&opts, 0, sizeof(opts));
    opts.timeout_ms = 30000;
    opts.max_bytes = 1 << 20;
    opts.core_wait_ms = 5000;

    const char *mode_h = NULL, *mode_x = NULL, *mode_l = NULL, *mode_d = NULL, *mode_r = NULL, *mode_i = NULL;
    const char *mode_y = NULL, *mode_z = NULL, *start_ns_s = NULL, *sig_s = "TERM";
    const char *mode_b = NULL, *mode_p = NULL, *mode_k = NULL;
    size_t out_off = 0, err_off = 0;
    int max_len = 1000, create_dirs = 0, no_replace = 0, grace_ms = 1000, force_kill = 0, use_pol = 0;
    int prog_idx = -1;

    for (int i = 1; i < argc; i++) {
        const char *a = argv[i];
        if (strcmp(a, "--") == 0) { prog_idx = i + 1; break; }
        else if (strcmp(a, "-t") == 0 && i + 1 < argc) opts.timeout_ms = atoi(argv[++i]);
        else if (strcmp(a, "-m") == 0 && i + 1 < argc) opts.max_bytes = atoi(argv[++i]);
        else if (strcmp(a, "-w") == 0 && i + 1 < argc) { opts.core_wait_ms = atoi(argv[++i]); grace_ms = opts.core_wait_ms; }
        else if (strcmp(a, "-C") == 0 && i + 1 < argc) opts.cwd = argv[++i];
        else if (strcmp(a, "-R") == 0 && i + 1 < argc) opts.run_dir = argv[++i];
        else if (strcmp(a, "-u") == 0 && i + 1 < argc) opts.run_as = argv[++i];
        else if (strcmp(a, "-S") == 0) opts.watch_stdin = 1;
        else if (strcmp(a, "-e") == 0 && i + 1 < argc && opts.n_envs < QAK_MAX_ENV) opts.envs[opts.n_envs++] = argv[++i];
        else if (strcmp(a, "-x") == 0 && i + 1 < argc) { opts.pol.deny_dir = argv[++i]; use_pol = 1; }
        else if (strcmp(a, "-A") == 0 && i + 1 < argc && opts.pol.n_allow < QAK_MAX_ROOTS) { opts.pol.allow_roots[opts.pol.n_allow++] = argv[++i]; use_pol = 1; }
        else if (strcmp(a, "-F") == 0 && i + 1 < argc && opts.pol.n_forbid < QAK_MAX_ROOTS) { opts.pol.forbid_dirs[opts.pol.n_forbid++] = argv[++i]; use_pol = 1; }
        else if (strcmp(a, "-N") == 0 && i + 1 < argc && opts.pol.n_names < QAK_MAX_NAMES) { opts.pol.forbid_names[opts.pol.n_names++] = argv[++i]; use_pol = 1; }
        else if (strcmp(a, "-B") == 0 && i + 1 < argc) mode_b = argv[++i];
        else if (strcmp(a, "-P") == 0 && i + 1 < argc) mode_p = argv[++i];
        else if (strcmp(a, "-K") == 0 && i + 1 < argc) mode_k = argv[++i];
        else if (strcmp(a, "-O") == 0 && i + 1 < argc) out_off = (size_t)strtoull(argv[++i], NULL, 10);
        else if (strcmp(a, "-E") == 0 && i + 1 < argc) err_off = (size_t)strtoull(argv[++i], NULL, 10);
        else if (strcmp(a, "-H") == 0 && i + 1 < argc) mode_h = argv[++i];
        else if (strcmp(a, "-X") == 0 && i + 1 < argc) mode_x = argv[++i];
        else if (strcmp(a, "-l") == 0 && i + 1 < argc) mode_l = argv[++i];
        else if (strcmp(a, "-L") == 0 && i + 1 < argc) max_len = atoi(argv[++i]);
        else if (strcmp(a, "-D") == 0 && i + 1 < argc) mode_d = argv[++i];
        else if (strcmp(a, "-r") == 0 && i + 1 < argc) mode_r = argv[++i];
        else if (strcmp(a, "-c") == 0) create_dirs = 1;
        else if (strcmp(a, "-I") == 0 && i + 1 < argc) mode_i = argv[++i];
        else if (strcmp(a, "-n") == 0) no_replace = 1;
        else if (strcmp(a, "-Y") == 0 && i + 1 < argc) mode_y = argv[++i];
        else if (strcmp(a, "-Z") == 0 && i + 1 < argc) mode_z = argv[++i];
        else if (strcmp(a, "-T") == 0 && i + 1 < argc) start_ns_s = argv[++i];
        else if (strcmp(a, "-s") == 0 && i + 1 < argc) sig_s = argv[++i];
        else if (strcmp(a, "-f") == 0) force_kill = 1;
    }

    if (mode_b && prog_idx > 0 && prog_idx < argc) return mode_bg_start(mode_b, &opts, argv + prog_idx);
    if (mode_p) return mode_bg_poll(mode_p, out_off, err_off, (size_t)(max_len > 0 ? max_len : (64 << 10)));
    if (mode_k) return mode_bg_stop(mode_k, grace_ms);
    if (mode_h) return mode_hash(mode_h, &opts.pol, use_pol);
    if (mode_x) return mode_read_raw(mode_x, (size_t)(max_len > 0 ? max_len : (1 << 20)));
    if (mode_l) return mode_list_dir(mode_l, max_len);
    if (mode_d) return mode_install_safe(mode_d, mode_r, opts.pol.deny_dir, create_dirs, mode_i, no_replace);
    if (mode_y) return mode_proc_inspect((pid_t)strtol(mode_y, NULL, 10));
    if (mode_z) {
        uint64_t sns = start_ns_s ? strtoull(start_ns_s, NULL, 10) : 0;
        return mode_proc_stop((pid_t)strtol(mode_z, NULL, 10), sns, sig_s, grace_ms, force_kill, &opts.pol);
    }
    if (prog_idx > 0 && prog_idx < argc) {
        return execute_oneshot(&opts, argv + prog_idx, stdout);
    }

    fprintf(stdout, "{\"ok\":false,\"error\":\"missing mode or -- program\"}\n");
    return 2;
}
