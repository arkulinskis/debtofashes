from anvil import *

from ._anvil_designer import BackupRowTemplate
from ... import lore, state

REASONS = {"autosave": "half-hour backup", "imported": "uploaded file", "before import": "kept before an upload",
           "before restore": "kept before a restore"}


class BackupRow(BackupRowTemplate):
    """Ledger -> Backups: one backup (item = a dict from get_ledger) with Restore. The page does the restoring."""

    def __init__(self, **properties):
        super().__init__(**properties)
        b = self.item
        state.set_attr(self.pic, "src", lore.portrait(b.get("cls")))
        self.what.text = lore.run_line(b)
        why = REASONS.get(b.get("reason") or "", b.get("reason") or "")
        self.when.text = "%s, %s" % (state.short_date(b.get("created")), why) if why else state.short_date(b.get("created"))
        state.set_control_attr(self.restore_button, "aria-label", "Restore the backup from %s" % state.short_date(b.get("created")))

    @handle("restore_button", "click")
    def restore_button_click(self, **event_args):
        self.parent.raise_event("x-restore", backup=self.item)
