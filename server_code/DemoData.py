"""Demo content, so the Hall of Records never looks empty. Loaded automatically the first time anyone opens the Hall
(ensure_loaded), removed or reloaded from Admin -> Demo data. Removing it is remembered: it doesn't come back.

Demo users have is_demo=True and @example.com emails; they can't sign in (no password). Every demo row is flagged
is_demo=True, so remove() deletes exactly what load() added. The heroes are fictional; their saves hold no game data
(data = ""), only the summary the Hall shows. Worst cases on purpose: a one-letter name, a long unbroken name, a run
with no kills, a finished run.
"""
import datetime as dt

from anvil.tables import app_tables

from . import common as C

# (display name, email, hero name, class, level, act, chapter, kills, hours played, won, mode, days ago)
DEMO_HEROES = [
    ("Ilze Demo", "ilze.demo@example.com", "Ilze, Last Clerk Standing", "notary", 41, 5, 2, 6120, 31.5, True, "normal", 2),
    ("Marc Demo", "marc.demo@example.com", "Marc of the Unpaid Furs", "bailiff", 37, 5, 1, 5288, 27.0, False, "normal", 1),
    ("Giulia Demo", "giulia.demo@example.com", "Giulia Above High Water", "courier", 29, 3, 2, 3410, 19.2, False, "selfmade", 4),
    ("Tomas Demo", "tomas.demo@example.com", "Grundstuecksverkehrsgenehmigung", "notary", 22, 4, 0, 2215, 14.8, False, "normal", 9),
    ("Q Demo", "q.demo@example.com", "Q", "courier", 12, 2, 1, 690, 5.5, False, "normal", 15),
    ("Ana Demo", "ana.demo@example.com", "Ana, Overdue", "bailiff", 3, 1, 0, 0, 0.4, False, "normal", 30),
]
# Tables that hold demo rows (each has an is_demo column). Children before parents.
DEMO_TABLES = ["save_backups", "saves"]


def state():
    return C.get_setting("demo", "never")  # "never" | "loaded" | "removed"


def ensure_loaded():
    """Call from the app's main data callables: loads the demo once, unless an admin removed it."""
    if state() == "never":
        load()


def load():
    remove(remember=False)
    for name, email, hero, cls, level, act, chapter, kills, hours, won, mode, days in DEMO_HEROES:
        u = app_tables.users.get(email=email) or app_tables.users.add_row(email=email, enabled=False)
        u.update(display_name=name, is_demo=True, signed_up=C.now() - dt.timedelta(days=days + 20))
        when = C.now() - dt.timedelta(days=days, hours=3)
        app_tables.saves.add_row(owner=u, data="", hero_name=hero, listed=True, cls=cls, level=level, act=act,
                                 chapter=chapter, kills=kills, gold=kills * 37 + level * 120,
                                 play_secs=int(hours * 3600), won=won, mode=mode, version=1, updated=when,
                                 created=when - dt.timedelta(days=12), is_demo=True)
    C.set_setting("demo", "loaded")
    return counts()


def remove(remember=True):
    for name in DEMO_TABLES:
        for r in getattr(app_tables, name).search(is_demo=True):
            r.delete()
    for u in app_tables.users.search(is_demo=True):
        u.delete()
    if remember:
        C.set_setting("demo", "removed")
    return counts()


def counts():
    out = {"users": len(app_tables.users.search(is_demo=True))}
    for name in DEMO_TABLES:
        out[name] = len(getattr(app_tables, name).search(is_demo=True))
    return out
