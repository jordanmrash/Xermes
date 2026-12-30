#!/usr/bin/env python3
import argparse
import json
import os
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TIERS_JSON = os.path.join(REPO_ROOT, "setup", "tiers.json")
DETECT_SCRIPT = os.path.join(REPO_ROOT, "setup", "scripts", "detect_hardware.sh")


def fail(msg, code):
    print(msg, file=sys.stderr)
    sys.exit(code)


def load_tiers():
    with open(TIERS_JSON) as f:
        return json.load(f)


def get_hardware(args):
    if args.stdin:
        return json.load(sys.stdin)
    if args.hardware_json:
        with open(args.hardware_json) as f:
            return json.load(f)
    out = subprocess.check_output(["bash", DETECT_SCRIPT])
    return json.loads(out.decode())


def main():
    parser = argparse.ArgumentParser(description="Pick tier from tiers.json")
    parser.add_argument("--stdin", action="store_true")
    parser.add_argument("--hardware-json", metavar="PATH")
    args = parser.parse_args()

    hw = get_hardware(args)
    arch = hw.get("arch")
    macos_version = hw.get("macos_version", "0")
    ram_gb = hw.get("ram_gb")

    if arch != "arm64":
        fail("Apple Silicon required", 5)

    try:
        macos_major = int(macos_version.split(".")[0])
    except Exception:
        macos_major = 0
    if macos_major < 15:
        fail("oMLX requires macOS 15+ (found %s)" % macos_version, 7)

    if ram_gb is None or ram_gb < 16:
        fail("below the 16GB minimum tier", 6)

    data = load_tiers()
    tiers = data["tiers"]
    candidates = [t for t in tiers if t["min_ram_gb"] <= ram_gb]
    if not candidates:
        fail("below the 16GB minimum tier", 6)
    tier = max(candidates, key=lambda t: t["min_ram_gb"])

    main_repo = tier["main"]["repo"]
    main_basename = main_repo.rsplit("/", 1)[-1]
    worker = tier.get("worker")
    worker_repo = worker["repo"] if worker else None
    worker_basename = worker_repo.rsplit("/", 1)[-1] if worker_repo else None

    settings_src = data.get("omlx_model_settings", {})
    omlx_settings = {}
    for key, val in settings_src.items():
        if key.startswith("_"):
            continue
        if key == main_basename or (worker_basename and key == worker_basename):
            omlx_settings[key] = val

    optional = None
    if tier.get("optional_solo_performance"):
        optional = "optional_solo"
    elif tier.get("optional_higher_quality"):
        optional = "optional_higher_quality"
    # pass through the actual optional block value if present
    optional_value = tier.get("optional_solo_performance") or tier.get("optional_higher_quality")

    hermes_cfg = data.get("hermes_config_values", {}).get("model", {})

    plan = {
        "tier_id": tier["id"],
        "main_repo": main_repo,
        "main_disk_gb": tier["main"]["disk_gb"],
        "worker_repo": worker_repo,
        "worker_disk_gb": worker["disk_gb"] if worker else None,
        "disk_free_needed_gb": tier["disk_free_needed_gb"],
        "ssd_offload_recommended": bool(tier.get("main", {}).get("ssd_offload_recommended", False)),
        "optional": optional,
        "optional_data": optional_value,
        "model_default": main_basename,
        "worker_model_default": worker_basename,
        "omlx_settings": omlx_settings,
        "hermes": {
            "provider": "custom",
            "base_url": hermes_cfg.get("base_url", "http://127.0.0.1:8000/v1"),
            "model_default": main_basename,
        },
    }
    # spec wants optional_solo/optional_higher_quality as pass-through value
    # or null; emit a single optional field plus the string tag.
    print(json.dumps(plan, indent=2))


if __name__ == "__main__":
    main()
