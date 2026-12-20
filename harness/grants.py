"""Permissions the person gives the harness, per outside service ("authority"): until a service is allowed, the
harness does not make calls that spend money or compute there (GPU time, image or video generation).

Kept in the person's own folder (SFCP_HOME, default ~/.sfcp/grants.json), never in the repo or a run folder.
  python -m harness grant colab on      # or the switch on the app's 接続 page
  python -m harness grant video off
SFCP_GRANTS=all (env) allows everything, for CI or a machine that is only yours.
"""
import datetime as _dt
import json
import os

# service -> (label, default). Text planning was already allowed before grants existed, so it stays on by default.
SERVICES = {
    "plan": ("文章AI（計画・分解の相談）", True),
    "image": ("画像生成 API（Nano Banana）", False),
    "video": ("動画生成 API（Gemini Omni / Veo、Flow と同じモデル系）", False),
    "colab": ("Colab GPU ランタイム", True),
    "openclaw": ("OpenClaw 監督エージェント", True),
}


def home():
    d = os.environ.get("SFCP_HOME") or os.path.join(os.path.expanduser("~"), ".sfcp")
    os.makedirs(d, exist_ok=True)
    return d


def _path():
    return os.path.join(home(), "grants.json")


def load():
    try:
        with open(_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def allowed(service):
    if os.environ.get("SFCP_GRANTS", "").strip().lower() == "all":
        return True
    rec = load().get(service)
    if rec is None:
        return SERVICES.get(service, ("", False))[1]
    return bool(rec.get("allowed"))


def set_allowed(service, on):
    if service not in SERVICES:
        raise KeyError(f"unknown service '{service}' (one of {', '.join(SERVICES)})")
    g = load()
    g[service] = {"allowed": bool(on), "at": _dt.datetime.now().isoformat(timespec="seconds")}
    tmp = _path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(g, f, ensure_ascii=False, indent=1)
    os.replace(tmp, _path())
    return g[service]


def need(service):
    """Raise before a call that spends on `service` unless the person allowed it."""
    if not allowed(service):
        label = SERVICES.get(service, (service,))[0]
        raise PermissionError(f"「{label}」はまだ許可されていません。アプリの「接続と許可」で入れるか、"
                              f"`python -m harness grant {service} on` を実行してください")


def table():
    return [{"service": s, "label": lab, "allowed": allowed(s), "default": d, "set": s in load()}
            for s, (lab, d) in SERVICES.items()]
