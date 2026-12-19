from anvil import *

from ._anvil_designer import ContractTemplate


class Contract(ContractTemplate):
    """The landing hero's object: the 1201 Deed of Prosperity, burning in at the edges once (CSS only)."""

    def __init__(self, **properties):
        self._burn = True
        super().__init__(**properties)
        self._draw()

    @property
    def burn(self):
        return self._burn

    @burn.setter
    def burn(self, value):
        self._burn = bool(value)
        self._draw()

    def _draw(self):
        if getattr(self, "root", None) is not None:
            self.root.classes["burn"] = self._burn
