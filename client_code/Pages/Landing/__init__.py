from anvil import *

from ._anvil_designer import LandingTemplate
from ... import state


class Landing(LandingTemplate):
    """#landing, the front page: the burning contract (Components/Contract), real browser screenshots, what you get,
    the five cities, FAQ. Static copy lives in the template; only the signed-in variation is set here."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        if state.me():
            state.set_attr(self.signup_link, "href", "#home")
            self.signup_link_text()

    def signup_link_text(self):
        from anvil.js import get_dom_node
        get_dom_node(self.signup_link).textContent = "Open your ledger"
