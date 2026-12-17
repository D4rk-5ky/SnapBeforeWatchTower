#!/usr/bin/env bash
# Remove ONLY what tests/sandbox/setup.sh created. Every step runs even if an
# earlier one fails; anything left behind is reported and the exit status is 1.
# Usage: sudo tests/sandbox/teardown.sh /var/tmp/sbwt-sandbox.XXXXXXXX/sandbox.env
set -uo pipefail

readonly POOL_PREFIX="sbwtsbx_"
FAILURES=0
declare -A STATE=()

warn() {
    printf 'teardown.sh: WARNING: %s\n' "$*" >&2
    FAILURES=$((FAILURES + 1))
}

load_state() {
    local file="$1" key value
    [[ -f "${file}" ]] || { warn "state file not found: ${file}"; return 1; }
    while IFS='=' read -r key value; do
        case "${key}" in
            SBWT_SANDBOX_*) STATE["${key}"]="${value}" ;;
            "") ;;
            *) warn "ignoring unexpected state line: ${key}" ;;
        esac
    done < "${file}"
}

sandbox_dir_is_ours() {
    local dir="${STATE[SBWT_SANDBOX_DIR]:-}"
    [[ -n "${dir}" && "$(basename -- "${dir}")" == sbwt-sandbox.* && -f "${dir}/.sbwt-sandbox-marker" ]]
}

wait_for_sandbox_processes() {
    # Wait up to 15 s for processes whose working directory or command line refers
    # to the sandbox (for example an application run that is still exiting).
    local dir="$1" attempt pid busy ancestor
    # Never wait for ourselves or our ancestors (sudo/run-sandbox.sh name the state file).
    declare -A own=()
    ancestor="$$"
    while [[ -n "${ancestor}" && "${ancestor}" != 0 ]]; do
        own["${ancestor}"]=1
        ancestor="$(awk '/^PPid:/ { print $2 }' "/proc/${ancestor}/status" 2>/dev/null)"
    done
    for attempt in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
        busy=()
        for pid in /proc/[0-9]*; do
            pid="${pid#/proc/}"
            [[ -n "${own[${pid}]:-}" ]] && continue
            if [[ "$(readlink -- "/proc/${pid}/cwd" 2>/dev/null)" == "${dir}"* ]] \
                || tr '\0' ' ' < "/proc/${pid}/cmdline" 2>/dev/null | grep -qF -- "${dir}"; then
                busy+=("${pid}")
            fi
        done
        (( ${#busy[@]} == 0 )) && return 0
        printf 'teardown.sh: waiting for sandbox processes: %s (attempt %d)\n' "${busy[*]}" "${attempt}" >&2
        sleep 1
    done
    warn "processes still using the sandbox: ${busy[*]}"
}

pool_vdevs_are_ours() {
    # Every leaf vdev must be an image file inside this sandbox's images/ folder.
    local pool="$1" images="$2" vdev count=0
    while IFS= read -r vdev; do
        [[ -z "${vdev}" ]] && continue
        count=$((count + 1))
        if [[ "${vdev}" != "${images}/"* ]]; then
            warn "pool ${pool} uses a vdev outside the sandbox: ${vdev}"
            return 1
        fi
    done < <(zpool list -v -H -P "${pool}" | awk -F'\t' '{ for (i = 1; i <= NF; i++) if ($i ~ /^\//) print $i }')
    (( count > 0 )) || { warn "could not read the vdevs of pool ${pool}"; return 1; }
}

destroy_pool() {
    local pool="${STATE[SBWT_SANDBOX_POOL]:-}" dir="${STATE[SBWT_SANDBOX_DIR]:-}" guid attempt
    if [[ -z "${pool}" || "${pool}" != "${POOL_PREFIX}"* ]]; then
        warn "no sandbox pool name recorded (or wrong prefix); not destroying any pool"
        return
    fi
    if ! zpool list -H -o name "${pool}" >/dev/null 2>&1; then
        printf 'teardown.sh: pool %s is already absent\n' "${pool}"
        return
    fi
    guid="$(zpool get -H -o value guid "${pool}" 2>/dev/null)"
    if [[ -z "${STATE[SBWT_SANDBOX_POOL_GUID]:-}" || "${guid}" != "${STATE[SBWT_SANDBOX_POOL_GUID]}" ]]; then
        warn "pool ${pool} GUID does not match the one setup.sh recorded; refusing to destroy it"
        return
    fi
    pool_vdevs_are_ours "${pool}" "${dir}/images" || { warn "refusing to destroy pool ${pool}"; return; }
    for attempt in 1 2 3 4 5; do
        if zpool destroy -- "${pool}"; then
            printf 'teardown.sh: destroyed pool %s\n' "${pool}"
            return
        fi
        printf 'teardown.sh: pool %s busy, retrying (%d/5)\n' "${pool}" "${attempt}" >&2
        sleep 2
    done
    warn "could not destroy pool ${pool}"
}

remove_files() {
    local dir="${STATE[SBWT_SANDBOX_DIR]:-}"
    if ! sandbox_dir_is_ours; then
        warn "sandbox directory missing its marker; not deleting: ${dir:-<none>}"
        return
    fi
    if zpool list -H -o name "${STATE[SBWT_SANDBOX_POOL]:-}" >/dev/null 2>&1; then
        warn "pool still imported; keeping its image files in ${dir}/images"
        return
    fi
    local image="${STATE[SBWT_SANDBOX_IMAGE]:-}"
    if [[ -n "${image}" && "${image}" == "${dir}/images/"* && -f "${image}" ]]; then
        rm -f -- "${image}" || warn "could not remove ${image}"
    fi
    # The mount root must be empty once the pool is gone; never delete through a mount.
    if mountpoint -q -- "${dir}/mnt" 2>/dev/null; then
        warn "${dir}/mnt is still a mount point; leaving the directory"
        return
    fi
    rm -rf -- "${dir}" || warn "could not remove ${dir}"
}

report_leftovers() {
    local pool="${STATE[SBWT_SANDBOX_POOL]:-}" dir="${STATE[SBWT_SANDBOX_DIR]:-}"
    if [[ -n "${pool}" ]] && zpool list -H -o name "${pool}" >/dev/null 2>&1; then
        warn "LEFT BEHIND: pool ${pool}"
    fi
    if [[ -n "${dir}" && -e "${dir}" ]]; then
        warn "LEFT BEHIND: directory ${dir}"
    fi
}

main() {
    if [[ "$(id -u)" -ne 0 ]]; then
        printf 'teardown.sh: ERROR: must run as root\n' >&2
        exit 1
    fi
    if (( $# != 1 )); then
        printf 'Usage: %s SANDBOX_STATE_FILE\n' "$0" >&2
        exit 2
    fi
    load_state "$1"
    if [[ -n "${STATE[SBWT_SANDBOX_DIR]:-}" ]]; then
        wait_for_sandbox_processes "${STATE[SBWT_SANDBOX_DIR]}"
    fi
    destroy_pool
    remove_files
    report_leftovers
    if (( FAILURES > 0 )); then
        printf 'teardown.sh: finished with %d problem(s); see warnings above\n' "${FAILURES}" >&2
        exit 1
    fi
    printf 'teardown.sh: sandbox removed completely\n'
}

main "$@"
