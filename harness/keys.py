"""API keys: environment variable first, then the OS keychain (Windows Credential Manager / macOS Keychain /
Secret Service) through the optional `keyring` package. Never written to the repo, the config or the workspace.
Without `keyring`, the app falls back to SFCP_HOME/keys.json (owner-only file in the person's home folder).

  python -m harness key set gemini      # asks for the key without echoing it, stores it in the OS keychain
  python -m harness key status          # shows which keys are present (never the values)
"""
import getpass
import os

SERVICE = "sfcp"
# name -> env var. A provider asks for a name; the person may set either the env var or the keychain entry.
KEYS = {
    "gemini": "GEMINI_API_KEY",
    "openclaw": "OPENCLAW_GATEWAY_TOKEN",
    "civitai": "CIVITAI_API_KEY",
    "tripo": "TRIPO_API_KEY",
    "varco": "VARCO_API_KEY",
}


def _keyring():
    try:
        import keyring  # optional
        return keyring
    except ImportError:
        return None


def _file():
    from .grants import home
    return os.path.join(home(), "keys.json")


def _file_keys():
    import json
    try:
        with open(_file(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _write_file_keys(d):
    import json
    p = _file()
    fd = os.open(p + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.replace(p + ".tmp", p)
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass


def get(name):
    env = KEYS.get(name, name.upper())
    v = os.environ.get(env)
    if v:
        return v
    kr = _keyring()
    if kr:
        try:
            v = kr.get_password(SERVICE, name)
            if v:
                return v
        except Exception:  # a locked or missing keychain backend is "no key", not a crash
            pass
    return _file_keys().get(name)


def store(name, value):
    """Save a key from the app: OS keychain if `keyring` works, else the owner-only file. Returns where it went."""
    value = (value or "").strip()
    if not value:
        raise ValueError("empty key")
    kr = _keyring()
    if kr:
        try:
            kr.set_password(SERVICE, name, value)
            return "OS keychain"
        except Exception:
            pass
    d = _file_keys()
    d[name] = value
    _write_file_keys(d)
    return "file " + _file()


def delete(name):
    kr = _keyring()
    if kr:
        try:
            kr.delete_password(SERVICE, name)
        except Exception:
            pass
    d = _file_keys()
    if d.pop(name, None) is not None:
        _write_file_keys(d)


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
    if _file_keys().get(name):
        return "file"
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
