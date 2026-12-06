"""
MCP tool handlers for Module M2 (QNX Project & Resource Manager Scaffolding).

Provides:
  - qnx_scaffold_project
  - qnx_scaffold_resmgr

Python 3.10+ stdlib only.
QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

_VALID_TEMPLATES = ("rt_loop", "ipc_server", "resmgr", "ort_worker", "decision_adapter")
_SAFE_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")


def _render_cmake(project_name: str, extra_libs: str = "") -> str:
    libs_line = f"target_link_libraries({project_name} PRIVATE {extra_libs})" if extra_libs else ""
    return f"""cmake_minimum_required(VERSION 3.16)
project({project_name} LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_executable({project_name} src/main.cpp)
target_compile_options({project_name} PRIVATE -Wall -Wextra -O2)
{libs_line}
""".strip() + "\n"


def _render_rt_loop_main(project_name: str) -> str:
    return f"""// {project_name} — QNX 8.0 deterministic real-time loop skeleton
#include <time.h>
#include <stdint.h>
#include <stdio.h>
#ifdef __QNXNTO__
#include <sys/mman.h>
#include <sys/neutrino.h>
#endif

int main(void) {{
#ifdef __QNXNTO__
    mlockall(MCL_CURRENT | MCL_FUTURE);
#endif
    struct timespec next_tick;
    clock_gettime(CLOCK_MONOTONIC, &next_tick);
    const long period_ns = 10000000L; // 10 ms (100 Hz)

    for (int iter = 0; iter < 100; ++iter) {{
        next_tick.tv_nsec += period_ns;
        if (next_tick.tv_nsec >= 1000000000L) {{
            next_tick.tv_sec += 1;
            next_tick.tv_nsec -= 1000000000L;
        }}
        clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &next_tick, NULL);
    }}
    return 0;
}}
"""


def _render_ipc_server_main(project_name: str) -> str:
    return f"""// {project_name} — QNX 8.0 native MsgReceive/MsgReply IPC server skeleton
#include <stdint.h>
#include <stdio.h>
#ifdef __QNXNTO__
#include <sys/neutrino.h>
#endif

int main(void) {{
#ifdef __QNXNTO__
    int chid = ChannelCreate(_NTO_CHF_PRIVATE);
    if (chid == -1) {{
        perror("ChannelCreate");
        return 1;
    }}
    char buf[256];
    int rcvid = MsgReceive(chid, buf, sizeof(buf), NULL);
    if (rcvid > 0) {{
        MsgReply(rcvid, 0, "OK", 3);
    }}
    ChannelDestroy(chid);
#else
    printf("{project_name}: IPC server stub (non-QNX host)\\n");
#endif
    return 0;
}}
"""


def _render_ort_worker_main(project_name: str) -> str:
    return f"""// {project_name} — QNX 8.0 pure-C ONNX Runtime ABI-isolated worker skeleton
// Compile on QNX with qcc (linked against QNX apk libonnxruntime.so) so host
// g++/libc++ symbols stay isolated across stdin/stdout or POSIX pipe IPC.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {{
    char line[4096];
    printf("READY\\n");
    fflush(stdout);
    while (fgets(line, sizeof(line), stdin) != NULL) {{
        size_t len = strlen(line);
        if (len > 0 && line[len - 1] != '\\n' && !feof(stdin)) {{
            int ch;
            while ((ch = fgetc(stdin)) != EOF && ch != '\\n') {{}}
            printf("ERR line_too_long\\n");
            fflush(stdout);
            continue;
        }}
        if (strncmp(line, "QUIT", 4) == 0) {{
            printf("OK bye\\n");
            fflush(stdout);
            break;
        }}
        printf("ERR worker_stub_replace_with_ort_c_api\\n");
        fflush(stdout);
    }}
    return EXIT_SUCCESS;
}}
"""


def _render_decision_adapter_main(project_name: str) -> str:
    return f"""// {project_name} — Custom IDecisionModelAdapter skeleton for QNX 8.0
#include "decision_adapter.h"
#include "decision_ir.h"

#include <memory>
#include <string>

namespace {{

class {project_name}Adapter final : public laya::IDecisionModelAdapter {{
public:
    std::string family_id() const override {{ return "{project_name}"; }}
    bool initialize(const laya::ModelManifestEntry&, std::shared_ptr<laya::ITokenizer>, std::string&) override {{
        return true;
    }}
    bool encode(const laya::DecisionRequestIR& req, laya::EncodedInput& out, std::string&) const override {{
        laya::PromptLogitSpec spec;
        for (const auto& q : req.questions) {{
            spec.item_prompts.push_back(q.instructions);
            spec.option_labels.push_back(q.options.empty() ? std::vector<std::string>{{"False", "True"}} : q.options);
        }}
        out = spec;
        return true;
    }}
    bool decode(const laya::DecisionRequestIR& req, const laya::RawBackendOutput& raw,
                laya::DecisionResponseIR& resp, std::string&) const override {{
        resp.ok = raw.ok;
        resp.abstained = !raw.ok;
        resp.model_used = req.model;
        return raw.ok;
    }}
}};

}} // namespace
"""


def _render_budgets_yaml(project_name: str) -> str:
    return f"""project: {project_name}
tasks:
  - name: rt_control_loop
    period_us: 10000
    wcet_us: 1500
    max_p99_us: 2500
    priority: 50
"""


def _write_files(base_dir: Path, files: Dict[str, str], overwrite: bool = False) -> List[str]:
    base_resolved = base_dir.resolve()
    targets: List[tuple[Path, str]] = []
    for rel_path, content in files.items():
        target = (base_resolved / rel_path).resolve()
        if base_resolved != target and base_resolved not in target.parents:
            raise ValueError(f"Path traversal rejected: {rel_path}")
        if target.exists() and not overwrite:
            raise FileExistsError(f"Refusing to overwrite existing file without overwrite=True: {target}")
        targets.append((target, content))

    written: List[str] = []
    for target, content in targets:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        written.append(str(target))
    return written


def qnx_scaffold_project(
    name: str,
    template: str = "rt_loop",
    dry_run: bool = True,
    output_dir: Optional[str] = None,
    overwrite: bool = False,
) -> Dict[str, Any]:
    """Scaffold a QNX 8.0 C/C++ project from a deterministic template."""
    proj = (name or "").strip()
    if not _SAFE_NAME_RE.match(proj):
        return {
            "status": "error",
            "error": "Project name must match ^[A-Za-z][A-Za-z0-9_-]{0,63}$.",
            "dry_run": dry_run,
        }

    tmpl = (template or "rt_loop").strip().lower()
    if tmpl not in _VALID_TEMPLATES:
        return {
            "status": "error",
            "error": f"Unknown template '{tmpl}'. Valid templates: {list(_VALID_TEMPLATES)}.",
            "dry_run": dry_run,
        }

    if tmpl == "resmgr":
        return qnx_scaffold_resmgr(name=proj, dry_run=dry_run, output_dir=output_dir, overwrite=overwrite)

    main_src = (
        _render_ipc_server_main(proj)
        if tmpl == "ipc_server"
        else (
            _render_ort_worker_main(proj)
            if tmpl == "ort_worker"
            else (_render_decision_adapter_main(proj) if tmpl == "decision_adapter" else _render_rt_loop_main(proj))
        )
    )
    main_ext = (
        "src/ort_c_worker.c"
        if tmpl == "ort_worker"
        else ("src/decision_adapter.cpp" if tmpl == "decision_adapter" else "src/main.cpp")
    )
    files: Dict[str, str] = {
        "CMakeLists.txt": _render_cmake(proj),
        main_ext: main_src,
        "qak-budgets.yaml": _render_budgets_yaml(proj),
    }
    if tmpl == "decision_adapter":
        files["manifest/decision_manifest.yaml"] = (
            f"allow_restricted_licenses: false\nmodels:\n  - id: {proj}-v1\n    family_adapter: {proj}\n    license: Apache-2.0\n"
        )

    written: List[str] = []
    if not dry_run:
        base = Path(output_dir) if output_dir else Path(proj)
        try:
            written = _write_files(base, files, overwrite=overwrite)
        except (ValueError, FileExistsError) as exc:
            return {"status": "error", "error": str(exc), "dry_run": False}

    return {
        "status": "ok",
        "project_name": proj,
        "template": tmpl,
        "dry_run": bool(dry_run),
        "planned_files": list(files.keys()),
        "written_files": written,
        "files": files if dry_run else {},
    }


def qnx_scaffold_resmgr(
    name: str,
    device_path: str = "/dev/qak0",
    dry_run: bool = True,
    output_dir: Optional[str] = None,
    overwrite: bool = False,
) -> Dict[str, Any]:
    """Scaffold a QNX 8.0 iofunc/resmgr resource manager skeleton."""
    proj = (name or "").strip()
    if not _SAFE_NAME_RE.match(proj):
        return {
            "status": "error",
            "error": "Resource manager name must match ^[A-Za-z][A-Za-z0-9_-]{0,63}$.",
            "dry_run": dry_run,
        }

    dev = (device_path or "/dev/qak0").strip()
    if not dev.startswith("/dev/"):
        return {
            "status": "error",
            "error": f"device_path '{dev}' must start with '/dev/'.",
            "dry_run": dry_run,
        }

    resmgr_src = f"""// {proj} — QNX 8.0 Resource Manager skeleton for {dev}
#include <stdio.h>
#include <stdlib.h>
#ifdef __QNXNTO__
#include <sys/iofunc.h>
#include <sys/dispatch.h>
#endif

int main(void) {{
#ifdef __QNXNTO__
    dispatch_t *dpp = dispatch_create();
    if (!dpp) {{
        perror("dispatch_create");
        return EXIT_FAILURE;
    }}
    resmgr_attr_t rattr = {{0}};
    resmgr_connect_funcs_t connect_funcs;
    resmgr_io_funcs_t io_funcs;
    iofunc_attr_t attr;

    iofunc_func_init(_RESMGR_CONNECT_NFUNCS, &connect_funcs, _RESMGR_IO_NFUNCS, &io_funcs);
    iofunc_attr_init(&attr, S_IFCHR | 0660, NULL, NULL);

    int id = resmgr_attach(dpp, &rattr, "{dev}", _FTYPE_ANY, 0, &connect_funcs, &io_funcs, &attr);
    if (id == -1) {{
        perror("resmgr_attach");
        return EXIT_FAILURE;
    }}
    dispatch_context_t *ctp = dispatch_context_alloc(dpp);
    if (ctp == NULL) {{
        perror("dispatch_context_alloc");
        return EXIT_FAILURE;
    }}
    while (1) {{
        ctp = dispatch_block(ctp);
        if (ctp) dispatch_handler(ctp);
    }}
#else
    printf("{proj}: resmgr stub for {dev} (non-QNX host)\\n");
#endif
    return EXIT_SUCCESS;
}}
"""

    files: Dict[str, str] = {
        "CMakeLists.txt": _render_cmake(proj),
        "src/main.cpp": resmgr_src,
    }

    written: List[str] = []
    if not dry_run:
        base = Path(output_dir) if output_dir else Path(proj)
        try:
            written = _write_files(base, files, overwrite=overwrite)
        except (ValueError, FileExistsError) as exc:
            return {"status": "error", "error": str(exc), "dry_run": False}

    return {
        "status": "ok",
        "project_name": proj,
        "device_path": dev,
        "dry_run": bool(dry_run),
        "planned_files": list(files.keys()),
        "written_files": written,
        "files": files if dry_run else {},
    }
