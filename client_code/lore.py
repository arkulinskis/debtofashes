"""Names from the game (data/story.json in ../debt-of-ashes-web) and small formatters for runs, used by the ledger,
the Hall of Records and the guide."""

ACTS = {
    1: ("The Hanseatic Arrears", "Riga"),
    2: ("The Fur Ledger", "Montreal"),
    3: ("The Sinking Fund", "Venice"),
    4: ("The Alchemist's Margin", "Prague"),
    5: ("The Department of Final Accounts", "Ottawa"),
}
CLASSES = {
    "bailiff": ("The Bailiff", "Warrior", "_/theme/th-hero-bailiff.webp"),
    "courier": ("The Courier", "Ranger", "_/theme/th-hero-courier.webp"),
    "notary": ("The Notary", "Mage", "_/theme/th-hero-notary.webp"),
}


def cls_name(cls):
    return CLASSES.get(cls or "", ("Unknown hero", "", ""))[0]


def cls_short(cls):
    return cls_name(cls).replace("The ", "")


def portrait(cls):
    return CLASSES.get(cls or "", ("", "", "_/theme/th-grand-auditor.webp"))[2]


def act_line(act, chapter=None):
    name, city = ACTS.get(act or 1, ACTS[1])
    ch = "" if chapter is None else ", chapter %d" % (int(chapter) + 1)
    return "Act %d, %s%s" % (act or 1, city, ch)


def act_title(act):
    return ACTS.get(act or 1, ACTS[1])[0]


def hours(secs):
    secs = int(secs or 0)
    if secs < 3600:
        return "%d min" % max(1, secs // 60) if secs else "just started"
    h = secs / 3600.0
    return ("%.1f h" % h) if h < 10 else ("%d h" % int(h))


def number(n):
    return "{:,}".format(int(n or 0))


def run_line(s):
    """'Level 7 Courier, Act 2, Montreal' for a save summary or a Hall row."""
    if s.get("won"):
        return "Level %d %s, all five cities settled" % (s.get("level") or 1, cls_short(s.get("cls")))
    return "Level %d %s, %s" % (s.get("level") or 1, cls_short(s.get("cls")), act_line(s.get("act")))
