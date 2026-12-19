from anvil import *

from ._anvil_designer import HallRowTemplate
from ... import lore, state


class HallRow(HallRowTemplate):
    """Hall of Records: one listed run (item = a dict from get_hall). Finished runs get the gold seal; yours is marked."""

    def __init__(self, **properties):
        super().__init__(**properties)
        r = self.item
        self.rank.text = str(r["rank"])
        self.hero.text = r["name"] + ("  (you)" if r.get("mine") else "")
        self.run.text = lore.run_line(r) + (", Self-made" if r.get("mode") == "selfmade" else "")
        self.kills.text = "%s settled" % lore.number(r.get("kills"))
        self.time.text = lore.hours(r.get("play_secs"))
        self.row.classes["won"] = bool(r.get("won"))
        self.row.classes["mine"] = bool(r.get("mine"))
        state.set_attr(self.pic, "src", lore.portrait(r.get("cls")))
