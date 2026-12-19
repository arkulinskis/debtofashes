"""The game engine on the Play page: a thin Python wrapper around window.DOA (theme/assets/doa-play.js), which loads
the Godot browser build of Debt of Ashes from Cloudflare R2. Cloud saves go through the server (Saves.py).

    play.start(canvas_dom_node, on_status, on_exit, on_event)   once per page load
    play.leave_to(hash)      leaving the Play page: upload the newest save, then reload at the new address
                             (a Godot engine can't be started twice in one page)
    play.music(on) / play.music_on()
    play.force_cloud_next()  the next start uses the cloud save even if this browser's is newer (after Restore/Import)
"""
import anvil.server
import anvil.js
from anvil.js import window

from . import state

FORCE_KEY = "doa.force_cloud"


def _ls_get(k):
    try:
        return window.localStorage.getItem(k)
    except Exception:
        return None


def _ls_set(k, v):
    try:
        if v is None:
            window.localStorage.removeItem(k)
        else:
            window.localStorage.setItem(k, v)
    except Exception:
        pass  # private mode: the game still plays, it just can't remember this choice


def force_cloud_next():
    _ls_set(FORCE_KEY, "1")


def _upload(text):
    """Called from JavaScript with each new save (debounced there). Returns the server's reply or a failure."""
    try:
        return anvil.server.call_s("put_cloud_save", text)
    except Exception as e:
        return {"ok": False, "error": str(e)}


def start(canvas, on_status, on_exit, on_event):
    me = state.me()
    cloud = None
    if me:
        r = anvil.server.call_s("get_cloud_save")
        cloud = r.get("save") if r and r.get("ok") else None
    force = _ls_get(FORCE_KEY) == "1"
    _ls_set(FORCE_KEY, None)
    opts = {
        "user": me.get("id") if me else None,
        "cloud": cloud,
        "forceCloud": force,
        "upload": _upload if me else None,
        "onStatus": on_status,
        "onExit": on_exit,
        "onEvent": on_event,
    }
    window.DOA.begin(canvas, opts)  # not start(): Anvil would wait for the whole download


def music(on):
    window.DOA.music(bool(on))


def music_on():
    return bool(window.DOA.musicOn())


def webgl2():
    return bool(window.DOA.webgl2())


def leave_to(target):
    """Upload the newest save, stop the engine, then load the app again at `target` (a fresh page)."""
    def go(*_):
        window.location.hash = target
        window.location.reload()
    try:
        window.DOA.flush().then(go, go)
    except Exception:
        go()
    window.setTimeout(go, 4000)  # never keep someone waiting on a slow upload; the browser copy is safe anyway
