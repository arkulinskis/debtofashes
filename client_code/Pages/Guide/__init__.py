from anvil import *
from anvil.js import window

from ._anvil_designer import GuideTemplate

SECTIONS = ("controls", "classes", "cities", "saves", "requirements")


class Guide(GuideTemplate):
    """#guide (and #guide/<section>): the field guide, static copy in the template. A section in the address scrolls
    to it, so other pages can link straight to "What the game needs"."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        self._target = args[0] if args and args[0] in SECTIONS else None

    @handle("", "show")
    def form_show(self, **event_args):
        if self._target:
            el = window.document.getElementById("gd-" + self._target)
            if el:
                window.setTimeout(lambda: el.scrollIntoView({"block": "start"}), 60)
