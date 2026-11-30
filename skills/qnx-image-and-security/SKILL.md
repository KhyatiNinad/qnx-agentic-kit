---
name: qnx-image-and-security
description: Build QNX 8.0 IFS/OS images (mkifs/mkqnximage), harden capabilities/secpol, and verify boot security.
---

# QNX Image and Security Skill

## Trigger Rules
- Activate when editing `.build` IFS files, `mkqnximage` configs, QNX security policies (`secpol`), `procmgr` abilities, or `qcrypto` settings.

## MCP Tools Used
- `qnx_docs_search`
- `qnx_utility_usage`
- `qnx_build`
- `qnx_target_up`
- `qnx_logs`
- `qnx_pidin_parse`

## Workflow Steps
1. Look up `mkifs`, `mkqnximage`, `secpolgenerate`, and `procmgr_ability` syntax using `qnx_utility_usage` and `qnx_docs_search`.
2. Review `.build` scripts for least-privilege abilities, non-root service UIDs, and disabled debug shells in production profiles.
3. Build the image via `qnx_build` and boot-test in QEMU via `qnx_target_up`.
4. Inspect `qnx_logs` and `qnx_pidin_parse` to verify services start with expected credentials and policies.

## Evidence Requirements
- Record image build hash, `secpol` check output, and QEMU boot log excerpt in `~/.qnx_kit/ledger.jsonl`.
- Hardware flashing requires `L3` autonomy and an explicit `qak approve` token.

---
*QNX is a descriptor only. Not affiliated with BlackBerry/QNX.*
