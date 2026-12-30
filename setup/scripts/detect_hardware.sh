#!/bin/bash
set -euo pipefail

ram_bytes="$(sysctl -n hw.memsize)"
chip="$(sysctl -n machdep.cpu.brand_string)"
arch="$(uname -m)"
macos_version="$(sw_vers -productVersion)"
free_kb="$(df -k / | awk 'NR==2 {print $4}')"

python3 - "$ram_bytes" "$chip" "$arch" "$macos_version" "$free_kb" <<'PY'
import json, sys
ram_bytes, chip, arch, macos_version, free_kb = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
ram_bytes = int(ram_bytes)
free_kb = int(free_kb)
print(json.dumps({
    "ram_bytes": ram_bytes,
    "ram_gb": round(ram_bytes / 1073741824, 1),
    "chip": chip,
    "arch": arch,
    "macos_version": macos_version,
    "free_disk_gb": free_kb // 1048576,
}))
PY
