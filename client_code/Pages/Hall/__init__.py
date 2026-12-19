from anvil import *
import anvil.server

from ._anvil_designer import HallTemplate
from ... import state


class Hall(HallTemplate):
    """#hall, the Hall of Records: the furthest listed runs (public; hero names only)."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        state.heading(self.title, 1)
        me = state.me()
        self.guest_line.visible = not me
        self.member_line.visible = bool(me)
        d = anvil.server.call("get_hall")
        self.hall_panel.items = d["rows"]
        self.empty.visible = not d["rows"]
        if d["total"]:
            self.summary.text = "%s listed, %s finished all five acts." % (
                state.plural(d["total"], "run"), "nobody has" if not d["won"] else state.plural(d["won"], "player has", "players have"))
        else:
            self.summary.text = ""
