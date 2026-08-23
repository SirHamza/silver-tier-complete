#!/usr/bin/env python3
"""scripts/check_setup.py — tell me exactly what is and isn't configured.

Run this before anything else. It never contacts a network service and never
prints a secret value — only whether one is present.

    python scripts/check_setup.py

Exit code 0 if the system can run in at least demo mode, 1 if not.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

OK, WARN, BAD = "[ ok ]", "[warn]", "[MISS]"

# Feature -> the env vars it needs. A feature is "ready" when all are set
# to something other than the placeholder shipped in .env.example.
FEATURES = {
    "Gmail watcher + email MCP": [
        "GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN", "GMAIL_USER_EMAIL"],
    "LinkedIn MCP": ["LINKEDIN_ACCESS_TOKEN", "LINKEDIN_PERSON_URN"],
    "Claude reasoning": ["ANTHROPIC_API_KEY"],
    "Finance watcher": ["BANK_API_TOKEN", "BANK_API_BASE_URL"],
}

PLACEHOLDERS = ("your_", "YOUR_", "/absolute/path/to/", "urn:li:person:YOUR_ID")


def is_set(name: str) -> bool:
    v = (os.getenv(name) or "").strip()
    if not v:
        return False
    return not any(v.startswith(p) or v == p.rstrip("_") for p in PLACEHOLDERS)


def main() -> int:
    print("AI Employee — setup check")
    print("=" * 58)

    # --- runtime -----------------------------------------------------------
    print("\nRuntime")
    py_ok = sys.version_info >= (3, 10)
    print(f"  {OK if py_ok else BAD} Python {sys.version.split()[0]}"
          f"{'' if py_ok else '  (3.10+ required)'}")

    node = shutil.which("node")
    print(f"  {OK if node else WARN} Node.js {'found' if node else 'not found — MCP servers need it'}")

    claude = shutil.which("claude")
    print(f"  {OK if claude else WARN} Claude Code CLI "
          f"{'found' if claude else 'not found — npm i -g @anthropic/claude-code'}")

    # --- python deps -------------------------------------------------------
    print("\nPython packages")
    core = {"dotenv": "python-dotenv (required for demo mode)"}
    full = {"watchdog": "watchdog", "frontmatter": "python-frontmatter",
            "tenacity": "tenacity", "pandas": "pandas", "requests": "requests"}
    core_ok = True
    for mod, label in core.items():
        found = importlib.util.find_spec(mod) is not None
        core_ok &= found
        print(f"  {OK if found else BAD} {label}")
    for mod, label in full.items():
        found = importlib.util.find_spec(mod) is not None
        print(f"  {OK if found else WARN} {label}")

    # --- config files ------------------------------------------------------
    print("\nConfiguration")
    env_file = ROOT / ".env"
    if env_file.exists():
        try:
            from dotenv import load_dotenv
            load_dotenv(env_file)
            print(f"  {OK} .env found and loaded")
        except ImportError:
            print(f"  {WARN} .env found but python-dotenv is not installed")
    else:
        print(f"  {WARN} .env not found — copy .env.example to .env for live mode")

    root_env = os.getenv("AI_EMPLOYEE_ROOT", "")
    if is_set("AI_EMPLOYEE_ROOT"):
        matches = Path(root_env).resolve() == ROOT
        print(f"  {OK if matches else WARN} AI_EMPLOYEE_ROOT set"
              f"{'' if matches else f' but does not point here ({ROOT})'}")
    else:
        print(f"  {WARN} AI_EMPLOYEE_ROOT not set — MCP servers will not resolve")

    vault = Path(os.getenv("VAULT_PATH") or (ROOT / "AI_Employee_Vault"))
    if not vault.is_absolute():
        vault = ROOT / vault
    print(f"  {OK if vault.exists() else BAD} vault at {vault}")

    dry = (os.getenv("DRY_RUN", "true") or "").lower() in ("1", "true", "yes")
    print(f"  {OK if dry else WARN} DRY_RUN={'on — nothing is sent externally' if dry else 'OFF — actions will really be sent'}")

    # --- features ----------------------------------------------------------
    print("\nFeatures")
    ready = 0
    for feature, keys in FEATURES.items():
        missing = [k for k in keys if not is_set(k)]
        if not missing:
            ready += 1
            print(f"  {OK} {feature}")
        else:
            print(f"  {WARN} {feature} — missing {len(missing)}/{len(keys)}: {', '.join(missing[:3])}"
                  + (" ..." if len(missing) > 3 else ""))

    # --- verdict -----------------------------------------------------------
    print("\n" + "=" * 58)
    if not core_ok:
        print("Cannot run. Install the required package first:")
        print("    pip install python-dotenv")
        return 1

    if (ROOT / "demo" / "seed_demo.py").exists():
        print("Demo mode  : READY   ->  python demo/seed_demo.py && python dashboard/server.py")
    else:
        print("Demo mode  : dashboard only  ->  python dashboard/server.py")
        print("             (no demo seeder in this repo; the dashboard will show empty state)")
    if ready == 0:
        print("Live mode  : not configured — fill in .env to enable watchers and MCP servers")
    elif ready < len(FEATURES):
        print(f"Live mode  : PARTIAL — {ready}/{len(FEATURES)} feature groups configured")
        print("             Unconfigured watchers will simply stay idle; nothing crashes.")
    else:
        print("Live mode  : READY — all feature groups configured")
    print("\nNo secret values were printed. Only presence was checked.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
