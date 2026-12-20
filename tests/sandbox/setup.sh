#!/usr/bin/env bash
# Create a disposable SnapBeforeWatchTower sandbox: one uniquely named,
# file-backed ZFS pool with nested datasets. For throwaway VMs/containers ONLY.
# Usage: SBWT_SANDBOX_CONFIRM=I-UNDERSTAND-THIS-CREATES-A-ZFS-POOL sudo -E tests/sandbox/setup.sh
# Prints "SBWT_SANDBOX_ENV=<state file>" as its last line; pass that file to teardown.sh.
set -euo pipefail

readonly CONFIRM_VALUE="I-UNDERSTAND-THIS-CREATES-A-ZFS-POOL"
readonly POOL_PREFIX="sbwtsbx_"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd -- "${SCRIPT_DIR}/../.." && pwd)"
readonly SCRIPT_DIR PROJECT_DIR

die() {
    printf 'setup.sh: ERROR: %s\n' "$*" >&2
    exit 1
}

require_preconditions() {
    if [[ "${SBWT_SANDBOX_CONFIRM:-}" != "${CONFIRM_VALUE}" ]]; then
        die "refusing to run. This creates and imports a ZFS pool. Use a disposable VM/container and set SBWT_SANDBOX_CONFIRM=${CONFIRM_VALUE}"
    fi
    if [[ "$(id -u)" -ne 0 ]]; then
        die "must run as root (zpool create needs it)"
    fi
    local tool
    for tool in zpool zfs truncate mktemp python3 sha256sum head; do
        command -v "${tool}" >/dev/null 2>&1 || die "required tool not found in PATH: ${tool}"
    done
}

write_state() {
    # KEY=VALUE lines; teardown.sh parses them without executing the file.
    printf '%s=%s\n' "$1" "$2" >> "${STATE_FILE}"
}

create_pool_and_datasets() {
    local image="${SANDBOX_DIR}/images/vdev0.img"
    mkdir -- "${SANDBOX_DIR}/images" "${SANDBOX_DIR}/mnt"
    truncate -s 256M -- "${image}"
    write_state SBWT_SANDBOX_IMAGE "${image}"
    # cachefile=none: the pool is never auto-imported after a reboot.
    zpool create -o cachefile=none -O mountpoint="${SANDBOX_DIR}/mnt" "${POOL}" "${image}"
    write_state SBWT_SANDBOX_POOL_GUID "$(zpool get -H -o value guid "${POOL}")"

    local dataset
    for dataset in apps apps/db apps/web apps/web/static media "my data" "a:b" "a:b/child"; do
        zfs create -- "${POOL}/${dataset}"
    done
    zfs create -s -V 16M -- "${POOL}/apps/vol"
    head -c 1048576 /dev/urandom > "${SANDBOX_DIR}/mnt/apps/db/payload.bin"
}

copy_project() {
    # The application writes logs beside itself, so run a copy (path with spaces)
    # instead of the repository checkout.
    local copy="${SANDBOX_DIR}/project copy with spaces"
    mkdir -p -- "${copy}/modules"
    cp -- "${PROJECT_DIR}/SnapBeforeWatchTower.py" "${copy}/"
    cp -- "${PROJECT_DIR}"/modules/*.py "${copy}/modules/"
    if [[ -x "${PROJECT_DIR}/dist/SnapBeforeWatchTower" ]]; then
        mkdir -- "${copy}/dist"
        cp -- "${PROJECT_DIR}/dist/SnapBeforeWatchTower" "${copy}/dist/"
    fi
    write_state SBWT_SANDBOX_PROJECT "${copy}"
}

provide_docker() {
    # A real create run records `docker images --digests`. Use the real Docker CLI
    # when present; otherwise a clearly marked stub so the ZFS path stays testable.
    local stub_dir="${SANDBOX_DIR}/stub-bin"
    mkdir -- "${stub_dir}"
    if command -v docker >/dev/null 2>&1; then
        write_state SBWT_SANDBOX_DOCKER stub-not-needed
        return
    fi
    printf '#!/bin/sh\necho "REPOSITORY TAG DIGEST IMAGE ID CREATED SIZE (sandbox docker stub)"\n' > "${stub_dir}/docker"
    chmod 755 -- "${stub_dir}/docker"
    write_state SBWT_SANDBOX_DOCKER stub
}

main() {
    require_preconditions
    local base="${SBWT_SANDBOX_BASE:-/var/tmp}"
    [[ -d "${base}" ]] || die "SBWT_SANDBOX_BASE is not a directory: ${base}"
    SANDBOX_DIR="$(mktemp -d -- "${base}/sbwt-sandbox.XXXXXXXX")"
    chmod 700 -- "${SANDBOX_DIR}"
    local suffix="${SANDBOX_DIR##*.}"
    POOL="${POOL_PREFIX}${suffix,,}"
    STATE_FILE="${SANDBOX_DIR}/sandbox.env"
    readonly SANDBOX_DIR POOL STATE_FILE
    if zpool list -H -o name "${POOL}" >/dev/null 2>&1; then
        die "a pool named ${POOL} already exists; refusing to touch it"
    fi
    # Marker and state first, so teardown can clean up a partially failed setup.
    printf 'created-by=SnapBeforeWatchTower tests/sandbox/setup.sh\n' > "${SANDBOX_DIR}/.sbwt-sandbox-marker"
    write_state SBWT_SANDBOX_DIR "${SANDBOX_DIR}"
    write_state SBWT_SANDBOX_POOL "${POOL}"
    # Announce the state file now, so run-sandbox.sh can tear down a failed setup.
    printf 'SBWT_SANDBOX_ENV=%s\n' "${STATE_FILE}"
    create_pool_and_datasets
    copy_project
    provide_docker
    write_state SBWT_SANDBOX_READY 1
    printf 'Sandbox ready: pool %s, directory %s\n' "${POOL}" "${SANDBOX_DIR}"
    printf 'SBWT_SANDBOX_ENV=%s\n' "${STATE_FILE}"
}

main "$@"
