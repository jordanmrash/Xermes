#!/usr/bin/env python3
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PICK_TIER = os.path.join(REPO_ROOT, "setup", "scripts", "pick_tier.py")

results = []  # (status, name, detail)


def record(status, name, detail):
    results.append((status, name, detail))
    print("[%s] %d. %s: %s" % (status, len(results), name, detail))


def find_omlx_key(args):
    """Return (key, source_label) or (None, None). The key VALUE is never
    printed - only the source label goes into check output."""
    if getattr(args, "api_key", None):
        return args.api_key, "--api-key"
    for name in ("OMLX_API_KEY", "OMLX_LOCAL_API_KEY"):
        v = os.environ.get(name)
        if v:
            return v, "env %s" % name
    # Hermes key_env convention: config.yaml names an env var whose value
    # lives in the environment or in ~/.hermes/.env
    cfg = os.path.expanduser("~/.hermes/config.yaml")
    env_file = os.path.expanduser("~/.hermes/.env")
    try:
        if os.path.exists(cfg):
            with open(cfg) as f:
                for raw in f:
                    s = raw.strip()
                    if not s or s.startswith("#"):
                        continue
                    m = re.match(r"^key_env:\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)", s)
                    if not m:
                        continue
                    name = m.group(1)
                    v = os.environ.get(name)
                    if v:
                        return v, "env %s (via key_env)" % name
                    if os.path.exists(env_file):
                        with open(env_file) as ef:
                            for line in ef:
                                line = line.strip()
                                if not line or line.startswith("#"):
                                    continue
                                lm = re.match(
                                    r"^(?:export\s+)?%s\s*=\s*(.+)$" % re.escape(name), line)
                                if lm:
                                    val = lm.group(1).strip()
                                    if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
                                        val = val[1:-1]
                                    return val, "~/.hermes/.env (%s)" % name
                    break
    except Exception:
        pass
    return None, None


def omlx_request(path, key, timeout=10, method="GET", payload=None):
    """GET/POST http://127.0.0.1:8000<path> with optional Bearer auth.
    Returns (status, parsed_json_or_None, error_or_None); status is None on
    transport errors."""
    url = "http://127.0.0.1:8000" + path
    headers = {}
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode()
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode()), None
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read().decode()[:120]
        except Exception:
            pass
        return e.code, None, ("HTTP %d %s" % (e.code, body)).strip()
    except Exception as e:
        return None, None, str(e)


def get_plan(args):
    if args.plan:
        with open(args.plan) as f:
            return json.load(f)
    out = subprocess.check_output(["python3", PICK_TIER])
    return json.loads(out.decode())


def cmd(args, timeout=30):
    try:
        return subprocess.check_output(args, stderr=subprocess.STDOUT, timeout=timeout).decode().strip()
    except Exception as e:
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--plan", metavar="PATH")
    parser.add_argument("--api-key", metavar="KEY",
                        help="oMLX Bearer key (or set OMLX_API_KEY; falls back to "
                             "env OMLX_LOCAL_API_KEY / Hermes key_env in config.yaml, ~/.hermes/.env)")
    args = parser.parse_args()

    try:
        plan = get_plan(args)
    except Exception as e:
        print("failed to build plan: %s" % e, file=sys.stderr)
        sys.exit(2)

    model_default = plan["model_default"]
    tier = plan["tier_id"]

    # 1. arch
    arch = cmd(["uname", "-m"])
    if arch == "arm64":
        record("PASS", "arch", "arm64")
    else:
        record("FAIL", "arch", "got %s" % arch)

    # 2. macOS
    ver = cmd(["sw_vers", "-productVersion"])
    try:
        major = int(ver.split(".")[0])
    except Exception:
        major = 0
    if major >= 15:
        record("PASS", "macOS", "%s" % ver)
    else:
        record("FAIL", "macOS", "%s (need >= 15)" % ver)

    # 3. RAM
    mem_raw = cmd(["sysctl", "-n", "hw.memsize"])
    try:
        ram_gb = int(mem_raw) / 1073741824
    except Exception:
        ram_gb = 0
    min_ram = 16
    # derive from tiers.json
    try:
        tiers = json.load(open(os.path.join(REPO_ROOT, "setup", "tiers.json")))["tiers"]
        for t in tiers:
            if t["id"] == tier:
                min_ram = t["min_ram_gb"]
    except Exception:
        pass
    if ram_gb >= min_ram:
        record("PASS", "RAM", "%.1f GB >= %d GB (tier %s)" % (ram_gb, min_ram, tier))
    else:
        record("FAIL", "RAM", "%.1f GB < %d GB (tier %s)" % (ram_gb, min_ram, tier))

    # 4. disk
    free_kb = cmd(["df", "-k", "/"])
    free_gb = 0
    try:
        lines = free_kb.splitlines()
        free_gb = int(lines[1].split()[3]) // 1048576
    except Exception:
        pass
    main_repo = plan["main_repo"]
    org, repo_name = main_repo.split("/", 1)
    cache_dir = os.path.expanduser("~/.cache/huggingface/hub/models--%s--%s" % (org, repo_name))
    needed = plan["disk_free_needed_gb"]
    if os.path.isdir(cache_dir):
        record("SKIP", "disk", "model already cached (%s)" % cache_dir)
    elif free_gb >= needed:
        record("PASS", "disk", "free=%dGB needed=%sGB" % (free_gb, needed))
    else:
        record("FAIL", "disk", "free=%dGB needed=%sGB" % (free_gb, needed))

    # 5. omlx-installed
    omlx_path = None
    for p in [os.path.expanduser("~/.omlx/bin/omlx"), "/Applications/oMLX.app"]:
        if os.path.exists(p):
            omlx_path = p
            break
    if not omlx_path:
        which = shutil.which("omlx")
        if which:
            omlx_path = which
    if omlx_path:
        record("PASS", "omlx-installed", omlx_path)
    else:
        record("FAIL", "omlx-installed", "no ~/.omlx/bin/omlx, /Applications/oMLX.app, or omlx on PATH")

    # 6. omlx-server (auth-aware: --api-key / OMLX_API_KEY / OMLX_LOCAL_API_KEY /
    #    Hermes key_env chain; the key VALUE is never printed)
    key, key_src = find_omlx_key(args)
    status, data, err = omlx_request("/v1/models", key, timeout=10)
    models = None
    if status == 200 and isinstance(data, dict):
        models = data.get("data", [])
        detail = "HTTP 200, %d models listed" % len(models)
        detail += (" (auth: %s)" % key_src) if key else " (no auth needed)"
        record("PASS", "omlx-server", detail)
    elif status == 401:
        if key:
            record("FAIL", "omlx-server", "%s - key from %s was rejected" % (err or "HTTP 401", key_src))
        else:
            record("FAIL", "omlx-server",
                   "HTTP 401 - oMLX requires an API key (localhost verification on). "
                   "Fix: set OMLX_API_KEY, pass --api-key *** or disable localhost "
                   "verification in the oMLX admin dashboard.")
    else:
        record("FAIL", "omlx-server", "request failed: %s" % (err or "status %s" % status))

    # 7. model-loaded
    if models is None:
        record("FAIL", "model-loaded", "no model list (server check failed)")
    else:
        ids = [m.get("id", "") for m in models]
        match = [i for i in ids if model_default in i or i in model_default]
        if match:
            record("PASS", "model-loaded", "%s in list" % match[0])
        else:
            record("FAIL", "model-loaded", "%s not in %s" % (model_default, ids))

    # 8. live-generation
    if args.quick:
        record("SKIP", "live-generation", "--quick")
    else:
        # max_tokens 1024, not 16: thinking models emit a reasoning trace
        # (reasoning_content) before any content, and a tiny cap yields empty
        # content even on a healthy server - observed 2026-12 on
        # Qwen4-35B-A3B (19 reasoning tokens for a trivial prompt, then
        # finish=length with content=""). 1024 completes the trace comfortably.
        payload = {
            "model": model_default,
            "messages": [{"role": "user", "content": "Reply with exactly: OK"}],
            "max_tokens": 1024,
            "stream": False,
        }
        status, data, err = omlx_request(
            "/v1/chat/completions", key, timeout=120, method="POST", payload=payload)
        if status == 200 and isinstance(data, dict):
            choice = data.get("choices", [{}])[0]
            message = choice.get("message", {})
            content = message.get("content", "") or ""
            finish = choice.get("finish_reason")
            if content.strip():
                record("PASS", "live-generation",
                       "content: %s (finish=%s)" % (content.strip()[:80], finish))
            elif (message.get("reasoning_content") or "").strip() and finish == "length":
                record("FAIL", "live-generation",
                       "empty content; thinking model spent the token budget "
                       "(finish=length) - raise max_tokens in check 8")
            else:
                record("FAIL", "live-generation", "empty content (finish=%s)" % finish)
        elif status == 401:
            record("FAIL", "live-generation",
                   "HTTP 401 - same auth fix as check 6 (OMLX_API_KEY / --api-key)")
        else:
            record("FAIL", "live-generation", "request failed: %s" % (err or "status %s" % status))

    # 9. hermes-installed
    hermes_path = shutil.which("hermes")
    if not hermes_path and os.path.exists("/Applications/Hermes Agent.app"):
        hermes_path = "/Applications/Hermes Agent.app"
    if hermes_path:
        record("PASS", "hermes-installed", hermes_path)
    else:
        record("FAIL", "hermes-installed", "no hermes on PATH and no /Applications/Hermes Agent.app")

    # 10. hermes-config
    cfg_path = os.path.expanduser("~/.hermes/config.yaml")
    if not os.path.exists(cfg_path):
        record("FAIL", "hermes-config", "%s missing" % cfg_path)
    else:
        lines = []
        with open(cfg_path) as f:
            for raw in f:
                s = raw.strip()
                if not s or s.startswith("#"):
                    continue
                lines.append(s)
        sub_provider = sub_base = sub_model = False
        for s in lines:
            m = re.match(r"^\s*provider:\s*['\"]?([^'\"\s#]+)", s)
            if m and m.group(1) == "custom":
                sub_provider = True
            m = re.match(r"^\s*base_url:\s*['\"]?([^'\"\s#]+)", s)
            if m and ("127.0.0.1:8000" in m.group(1) or "localhost:8000" in m.group(1)):
                sub_base = True
            m = re.match(r"^\s*(?:default|model):\s*['\"]?([^'\"\s#]+)", s)
            if m and model_default in m.group(1):
                sub_model = True
        missing = []
        if not sub_provider: missing.append("provider: custom")
        if not sub_base: missing.append("base_url: 127.0.0.1:8000/localhost:8000")
        if not sub_model: missing.append("default/model: %s" % model_default)
        if missing:
            record("FAIL", "hermes-config", "missing: " + "; ".join(missing))
        else:
            record("PASS", "hermes-config", "provider=custom, base_url ok, model ok")

    # 11. hermes-oneshot
    if args.quick:
        record("SKIP", "hermes-oneshot", "--quick")
    else:
        try:
            out = subprocess.check_output(
                ["hermes", "-z", "Reply with exactly: OK"],
                stderr=subprocess.STDOUT, timeout=600,
            ).decode()
            if "OK" in out:
                record("PASS", "hermes-oneshot", "stdout contains OK")
            else:
                record("FAIL", "hermes-oneshot", "stdout missing OK: %s" % out[:200])
        except subprocess.TimeoutExpired:
            record("FAIL", "hermes-oneshot", "timeout (600s); model cold-load; check oMLX and retry")
        except Exception as e:
            record("FAIL", "hermes-oneshot", "error: %s" % e)

    # 12. governance-skills
    skills_dir = os.path.join(REPO_ROOT, "skills")
    if not os.path.isdir(skills_dir):
        record("WARN", "governance-skills", "repo skills/ directory missing")
    else:
        missing = []
        subdirs = sorted(d for d in os.listdir(skills_dir) if os.path.isdir(os.path.join(skills_dir, d)))
        for name in subdirs:
            p = os.path.expanduser("~/.hermes/skills/%s/SKILL.md" % name)
            if not os.path.exists(p):
                missing.append(name)
        if not missing:
            record("PASS", "governance-skills", "%d/%d skills installed" % (len(subdirs), len(subdirs)))
        else:
            record("WARN", "governance-skills", "missing: %s" % ", ".join(missing))

    # 13. memory-graph
    seed_script = os.path.join(REPO_ROOT, "memory-graph", "seed_example.py")
    skills_dir_repo = os.path.join(REPO_ROOT, "skills")
    if not os.path.isdir(skills_dir_repo) or not os.path.exists(seed_script):
        record("SKIP", "memory-graph", "skills/ or seed_example.py absent")
    else:
        try:
            r = subprocess.run(["python3", seed_script], capture_output=True, timeout=120)
            if r.returncode == 0:
                record("PASS", "memory-graph", "seed_example.py exit 0")
            else:
                record("FAIL", "memory-graph", "exit %d: %s" % (r.returncode, r.stderr.decode()[:200]))
        except subprocess.TimeoutExpired:
            record("FAIL", "memory-graph", "timeout 120s")
        except Exception as e:
            record("FAIL", "memory-graph", "error: %s" % e)

    p = sum(1 for s, _, _ in results if s == "PASS")
    f = sum(1 for s, _, _ in results if s == "FAIL")
    w = sum(1 for s, _, _ in results if s == "WARN")
    sk = sum(1 for s, _, _ in results if s == "SKIP")
    print("VERIFY: %d passed, %d failed, %d warnings, %d skipped" % (p, f, w, sk))
    print("STACK: PROVEN" if f == 0 else "STACK: NOT PROVEN")
    sys.exit(0 if f == 0 else 1)


if __name__ == "__main__":
    main()
