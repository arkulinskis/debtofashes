"""The app starts here (anvil.yaml: startup module). One server call to learn who is signed in (Anvil's loading
spinner shows meanwhile), the Privacy & Terms kit, then the page for the address in the browser bar."""
import anvil.server

from . import legal, router, session_guard, state

session_guard.start()  # an expired server session reloads quietly instead of "Session expired, refresh now"
LEGAL_THEME = {"accent": "#8a5a12", "accentDark": "#d6a440", "accentInk": "#1a1208"}  # Privacy & Terms page colours (--c-brand)

legal.setup(LEGAL_THEME, mode="dark")  # the app is dark only
state.set_me(anvil.server.call("get_me"))
if state.me():
    legal.refresh_soon()
from . import lifetime  # $34 lifetime gate: free until the App Secret stripe_secret_key is set
lifetime.handle_return()
from . import subscription  # payments: free until the App Secret stripe_secret_key is set
subscription.handle_return()
from . import items  # payments: free until the App Secret stripe_secret_key is set
items.handle_return()
router.start()
