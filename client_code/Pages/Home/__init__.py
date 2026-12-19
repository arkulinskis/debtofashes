from anvil import *
import anvil.media

from ._anvil_designer import HomeTemplate
from ... import lore, play, state


class Home(HomeTemplate):
    """#home, "Your ledger": the cloud save's summary, Download / Upload a save, the Hall of Records listing, backups
    to restore, and Delete. One server call (get_ledger) draws the page."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        state.heading(self.title, 1)
        state.set_control_attr(self.name_box, "autocomplete", "off")
        state.set_control_attr(self.name_box, "maxlength", "32")
        self.backups_panel.add_event_handler("x-restore", self._restore)
        self._load()

    def _load(self, **event_args):
        d = state.call("get_ledger")
        if d is None:
            return
        s = d["save"]
        self.run_card.visible = bool(s)
        self.empty_card.visible = not s
        self.danger_box.visible = bool(s) or bool(d["backups"])
        if s:
            state.set_attr(self.portrait, "src", lore.portrait(s["cls"]))
            self.run_cls.text = lore.cls_name(s["cls"]) + (" (Self-made)" if s.get("mode") == "selfmade" else "")
            self.run_where.text = ("All five cities settled. The Grand Auditor is filed away." if s["won"]
                                   else "%s: %s" % (lore.act_line(s["act"], s["chapter"]), lore.act_title(s["act"])))
            self.f_level.text = str(s["level"])
            self.f_kills.text = lore.number(s["kills"])
            self.f_gold.text = lore.number(s["gold"])
            self.f_time.text = lore.hours(s["play_secs"])
            self.run_saved.text = "Last saved %s" % state.ago(s["updated"])
        self.listed_box.checked = d["listed"]
        self.name_box.text = d["hero_name"] or d["suggested_name"]
        self.backups_panel.items = d["backups"]
        self.no_backups.visible = not d["backups"]
        self.backup_count.text = state.plural(len(d["backups"]), "backup") if d["backups"] else ""

    # ---- the Hall listing
    @handle("listing_button", "click")
    def listing_button_click(self, **event_args):
        r = state.call("set_listing", self.listed_box.checked, self.name_box.text)
        if r:
            state.toast("Listed in the Hall as %s." % r["hero_name"] if r["listed"] else "Your run is not listed in the Hall.", "ok")

    # ---- saves in and out
    @handle("download_button", "click")
    def download_button_click(self, **event_args):
        r = state.call("download_save")
        if r:
            anvil.media.download(BlobMedia("application/json", r["data"].encode("utf-8"), name="debt-of-ashes-save.json"))

    @handle("import_loader", "change")
    def import_loader_change(self, file, **event_args):
        if file is None:
            return
        try:
            text = file.get_bytes().decode("utf-8")
        except Exception:
            self.import_loader.clear()
            state.toast("That file can't be read as text. Choose the game's save.json.", "error")
            return
        self.import_loader.clear()
        if not confirm("Make this file your cloud save? Your current cloud save is kept as a backup.",
                       title="Upload a save", buttons=[("Cancel", False), ("Use this save", True)]):
            return
        r = state.call("import_save", text)
        if r:
            play.force_cloud_next()
            state.toast("Save uploaded. Press Play to continue from it.", "ok")
            self._load()

    def _restore(self, backup, **event_args):
        if not confirm("Restore the save from %s (%s)? Your current cloud save is kept as a backup first."
                       % (state.short_date(backup["created"]), lore.run_line(backup)),
                       title="Restore a backup", buttons=[("Cancel", False), ("Restore", True)]):
            return
        r = state.call("restore_backup", backup["id"])
        if r:
            play.force_cloud_next()
            state.toast("Restored. Press Play to continue from it.", "ok")
            self._load()

    @handle("delete_button", "click")
    def delete_button_click(self, **event_args):
        if not confirm("Delete your cloud save and all its backups? This can't be undone. The copy in this browser stays.",
                       title="Delete the cloud save", buttons=[("Keep it", False), ("Delete", True)]):
            return
        if state.call("delete_cloud_save"):
            state.toast("Your cloud save is deleted.", "ok")
            self._load()
