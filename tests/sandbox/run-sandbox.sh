#!/usr/bin/env bash
# One-command sandbox run: setup, sandbox tests (source and dist executable), teardown.
# Disposable VMs/containers ONLY. Usage:
#   sudo SBWT_SANDBOX_CONFIRM=I-UNDERSTAND-THIS-CREATES-A-ZFS-POOL tests/sandbox/run-sandbox.sh
set -uo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
readonly SCRIPT_DIR
STATE_FILE=""

cleanup() {
    if [[ -n "${STATE_FILE}" ]]; then
        "${SCRIPT_DIR}/teardown.sh" "${STATE_FILE}" || TEARDOWN_FAILED=1
    fi
}

main() {
    local setup_output status
    TEARDOWN_FAILED=0
    trap cleanup EXIT
    setup_output="$("${SCRIPT_DIR}/setup.sh")"
    status=$?
    printf '%s\n' "${setup_output}"
    STATE_FILE="$(printf '%s\n' "${setup_output}" | sed -n 's/^SBWT_SANDBOX_ENV=//p' | tail -n 1)"
    if (( status != 0 )) || [[ -z "${STATE_FILE}" ]]; then
        # setup.sh prints its state file before creating anything, so the EXIT
        # trap can still tear down a partially created sandbox.
        printf 'run-sandbox.sh: setup failed (status %d)\n' "${status}" >&2
        return 1
    fi
    SBWT_SANDBOX=1 SBWT_SANDBOX_ENV="${STATE_FILE}" \
        python3 -B -m unittest discover -s "${SCRIPT_DIR}" -p 'test_*.py' -v
    status=$?
    trap - EXIT
    cleanup
    if (( TEARDOWN_FAILED != 0 )); then
        printf 'run-sandbox.sh: teardown reported leftovers\n' >&2
        return 1
    fi
    return "${status}"
}

main "$@"
