from anvil import *
import anvil.js
from anvil.js import window

from ._anvil_designer import PlayTemplate
from ... import play, router, state


class Play(PlayTemplate):
    """#play: the game, full window (the Shell hides its header and footer on this page). The engine is JavaScript
    (theme/assets/doa-play.js wrapping Godot's web build from R2); this Form shows the loading sheet, the small bar on
    top (Leave, music, full screen, cloud-save status) and reacts to the game's events."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self._started = False
        me = state.me()
        self.guest_note.visible = not me
        self.cloud_label.text = "" if me else "Guest: saved in this browser"
        self.error_box.visible = False
        self.device_box.visible = False
        self.hud.visible = False
        self._show_music()
        state.live(self.status_label)

    @handle("", "show")
    def form_show(self, **event_args):
        if self._started:
            return
        if not play.webgl2():
            self._error("Your browser can't draw the game (it needs WebGL 2). Try an up-to-date Chrome, Edge, Firefox or Safari on a computer.")
            return
        small = bool(getattr(window.matchMedia("(pointer: coarse)"), "matches", False)) or window.innerWidth < 760
        if small and state.store_get("doa_phone_ok") != "yes":
            self.device_box.visible = True
            self.status_label.text = "Before you start"
            self.progress_box.visible = False
            return
        self._start()

    def _start(self):
        self._started = True
        self.device_box.visible = False
        self.error_box.visible = False
        self.progress_box.visible = True
        canvas = anvil.js.get_dom_node(self.canvas)
        try:
            play.start(canvas, self._status, self._exit, self._event)
        except Exception as e:  # the cloud save couldn't be read: say so, don't start from an older copy
            self._failed(e)

    # ---- engine callbacks (called from JavaScript)
    def _status(self, kind, text):
        if kind == "load":
            self.status_label.text = text
            p = window.DOA.state()["progress"] or 0
            self.progress_fill.style["transform"] = "scaleX(%.3f)" % max(0.02, min(1.0, p))
            state.set_attr(self.progress_box, "aria-valuenow", str(int(p * 100)))
        elif kind == "play":
            self.cover.visible = False
            self.hud.visible = True
        elif kind == "cloud":
            self.cloud_label.text = text
            self.cloud_label.role = ["pl-cloud"]
        elif kind == "error":
            if self.cover.visible:
                self._error(text)
            else:
                self.cloud_label.text = text
                self.cloud_label.role = ["pl-cloud", "pl-cloud-bad"]

    def _failed(self, err):
        self._error(str(getattr(err, "message", None) or err))

    def _error(self, text):
        self.cover.visible = True
        self.progress_box.visible = False
        self.error_box.visible = True
        self.status_label.text = "The ledger would not open"
        self.error_label.text = text

    def _exit(self):
        play.leave_to(router.href(router.home_page()))

    def _event(self, name, data_json):
        if name == "act":
            state.toast("A new act begins. The ledger turns a page." + ("" if state.me() else " Sign in to keep it in the cloud."), "ok")
        elif name == "won":
            state.toast("The Grand Auditor is settled. Your run is in the ledger" + (" (and the Hall, if you list it)." if state.me() else "."), "ok")

    # ---- the bar on top
    @handle("leave_button", "click")
    def leave_button_click(self, **event_args):
        self.leave_button.enabled = False
        self.cloud_label.text = "Saving..."
        play.leave_to(router.href(router.home_page()))

    @handle("music_button", "click")
    def music_button_click(self, **event_args):
        play.music(not play.music_on())
        self._show_music()

    def _show_music(self):
        on = play.music_on()
        self.music_button.text = "Music on" if on else "Music off"
        state.set_control_attr(self.music_button, "aria-pressed", "true" if on else "false")

    @handle("full_button", "click")
    def full_button_click(self, **event_args):
        node = anvil.js.get_dom_node(self.stage)
        if window.document.fullscreenElement:
            window.document.exitFullscreen()
        elif getattr(node, "requestFullscreen", None):
            node.requestFullscreen()
        anvil.js.get_dom_node(self.canvas).focus()

    @handle("anyway_button", "click")
    def anyway_button_click(self, **event_args):
        state.store_set("doa_phone_ok", "yes")
        self._start()

    @handle("retry_button", "click")
    def retry_button_click(self, **event_args):
        window.location.reload()
