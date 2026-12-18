"""API keys: environment variable first, then the OS keychain (Windows Credential Manager / macOS Keychain /
Secret Service) through the optional `keyring` package. Never written to the repo, the config or the workspace.

  python -m harness key set gemini      # asks for the key without echoing it, stores it in the OS keychain
  python -m harness key status          # shows which keys are present (never the values)
"""
import getpass
import os

SERVICE = "sfcp"
# name -> env var. A provider asks for a name; the person may set either the env var or the keychain entry.
KEYS = {"gemini": "GEMINI_API_KEY", "openclaw": "OPENCLAW_GATEWAY_TOKEN", "civitai": "CIVITAI_API_KEY"}


def _keyring():
    try:
        import keyring  # optional
        return keyring
    except ImportError:
        return None


def get(name):
    env = KEYS.get(name, name.upper())
    v = os.environ.get(env)
    if v:
        return v
    kr = _keyring()
    if kr:
        try:
            return kr.get_password(SERVICE, name)
        except Exception:  # a locked or missing keychain backend is "no key", not a crash
            return None
    return None


def where(name):
    env = KEYS.get(name, name.upper())
    if os.environ.get(env):
        return f"env {env}"
    kr = _keyring()
    try:
        if kr and kr.get_password(SERVICE, name):
            return "OS keychain"
    except Exception:
        pass
    return None


def set_interactive(name):
    kr = _keyring()
    if not kr:
        raise SystemExit(f"`keyring` is not installed (pip install keyring). Or set the env var {KEYS.get(name, name.upper())}.")
    v = getpass.getpass(f"{name} key (not shown): ").strip()
    if not v:
        raise SystemExit("empty key, nothing stored")
    kr.set_password(SERVICE, name, v)
    return True


def status():
    return {n: (where(n) or "missing") for n in KEYS}
