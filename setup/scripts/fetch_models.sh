#!/bin/bash
set -euo pipefail

MODE=""
PLAN_FILE=""
DRY_RUN=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --stdin) MODE="stdin"; shift ;;
    --plan) MODE="plan"; PLAN_FILE="$2"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "$MODE" ]]; then
  echo "usage: fetch_models.sh [--stdin | --plan PATH] [--dry-run]" >&2
  exit 2
fi

if [[ "$MODE" == "stdin" ]]; then
  PLAN_JSON="$(cat)"
else
  PLAN_JSON="$(cat "$PLAN_FILE")"
fi

main_repo="$(python3 -c "import json,sys; print(json.load(sys.stdin)['main_repo'])" <<<"$PLAN_JSON")"
worker_repo="$(python3 -c "import json,sys; v=json.load(sys.stdin).get('worker_repo'); print(v if v else '')" <<<"$PLAN_JSON")"
disk_needed="$(python3 -c "import json,sys; print(json.load(sys.stdin)['disk_free_needed_gb'])" <<<"$PLAN_JSON")"

# (a) hf CLI check
HF_CMD=""
if command -v hf >/dev/null 2>&1; then
  HF_CMD="hf"
elif command -v huggingface-cli >/dev/null 2>&1; then
  HF_CMD="huggingface-cli"
fi
if [[ -z "$HF_CMD" ]]; then
  echo "hf CLI not found. Install with:"
  echo "python3 -m pip install -U 'huggingface_hub[hf_xet]'"
  exit 3
fi

# (b) free disk check
free_kb="$(df -k / | awk 'NR==2 {print $4}')"
free_gb="$(python3 -c "print(int(${free_kb}) // 1048576)")"
if [[ "$DRY_RUN" == "1" ]]; then
  echo "[dry-run] disk check: free=${free_gb}GB needed=${disk_needed}GB"
else
  if [[ "$free_gb" -lt "$disk_needed" ]]; then
    echo "insufficient free disk: free=${free_gb}GB needed=${disk_needed}GB"
    exit 4
  fi
fi

# (c) downloads
if [[ "$DRY_RUN" == "1" ]]; then
  echo "[dry-run] would run: $HF_CMD download $main_repo"
  if [[ -n "$worker_repo" ]]; then
    echo "[dry-run] would run: $HF_CMD download $worker_repo"
  fi
  if [[ "$free_gb" -lt "$disk_needed" ]]; then
    echo "[dry-run] WARNING: free disk ${free_gb}GB < needed ${disk_needed}GB"
  fi
  exit 0
fi

"$HF_CMD" download "$main_repo"
if [[ -n "$worker_repo" ]]; then
  "$HF_CMD" download "$worker_repo"
fi
