"""Cloud saves ("your ledger") and the Hall of Records.

The game (Godot, in the browser) keeps its own save in the browser. For signed-in players the Play page also sends
every save here (doa-play.js, at most one upload per 20 s + on leaving), so the run follows them to another
computer. One save per player (the game has one save), plus up to BACKUP_KEEP backups they can restore.
The Hall of Records lists only the players who ticked "list me", under the hero name they chose.
"""
import datetime as dt
import json

import anvil.server
from anvil.tables import app_tables
import anvil.tables as tables

from . import common as C
from . import DemoData

MAX_BYTES = 600000          # a long v3 save is ~35 KB; anything this big is not a game save
BACKUP_KEEP = 12
BACKUP_EVERY = dt.timedelta(minutes=30)
CLASSES = ("bailiff", "courier", "notary")
NAME_MIN, NAME_MAX = 2, 32
HALL_SIZE = 30


def _ms(v):
    if v is None:
        return 0
    if v.tzinfo is None:
        v = v.replace(tzinfo=dt.timezone.utc)
    return int(v.timestamp() * 1000)


def _int(d, k, lo, hi):
    try:
        return max(lo, min(hi, int(d.get(k) or 0)))
    except (TypeError, ValueError):
        return lo


def parse(text):
    """(save dict, None) or (None, message). Only real Debt of Ashes saves get through."""
    if not isinstance(text, str) or not text.strip():
        return None, "That file is empty."
    if len(text.encode("utf-8")) > MAX_BYTES:
        return None, "That file is too big to be a Debt of Ashes save."
    try:
        d = json.loads(text)
    except ValueError:
        return None, "That file is not a Debt of Ashes save (it isn't JSON)."
    if not isinstance(d, dict) or d.get("cls") not in CLASSES:
        return None, "That file is not a Debt of Ashes save (no Bailiff, Courier or Notary in it)."
    return d, None


def summary(d):
    return {"cls": d.get("cls"), "level": _int(d, "level", 1, 999), "act": _int(d, "act", 1, 5),
            "chapter": _int(d, "chapter", 0, 99), "kills": _int(d, "kills", 0, 10 ** 9),
            "gold": _int(d, "gold", 0, 10 ** 12), "play_secs": _int(d, "time", 0, 10 ** 9),
            "won": bool(d.get("won")), "mode": C.text(d.get("mode") or "normal", 20)}


def _save_row(user):
    return app_tables.saves.get(owner=user)


def _backup(user, data, d, reason):
    s = summary(d)
    app_tables.save_backups.add_row(owner=user, data=data, cls=s["cls"], level=s["level"], act=s["act"],
                                    chapter=s["chapter"], reason=reason, created=C.now(), is_demo=False)
    rows = list(app_tables.save_backups.search(tables.order_by("created", ascending=False), owner=user))
    for r in rows[BACKUP_KEEP:]:
        r.delete()


def _write(user, text, d, reason=None):
    """Store the save; keep a backup when the run moved on (new act / every 10 levels) or every 30 minutes."""
    s = summary(d)
    row = _save_row(user)
    stamp = C.now()
    if row is None:
        row = app_tables.saves.add_row(owner=user, hero_name="", listed=False, version=0, created=stamp, is_demo=False)
    prev_level, prev_act = row["level"] or 0, row["act"] or 0
    row.update(data=text, updated=stamp, version=(row["version"] or 0) + 1, **s)
    last = app_tables.save_backups.search(tables.order_by("created", ascending=False), owner=user)
    last = last[0] if len(last) else None
    if reason:
        _backup(user, text, d, reason)
    elif last is None or stamp - last["created"] >= BACKUP_EVERY:
        _backup(user, text, d, "autosave")
    elif s["act"] != prev_act or s["level"] // 10 != prev_level // 10:
        _backup(user, text, d, "act %d" % s["act"] if s["act"] != prev_act else "level %d" % s["level"])
    return row


def _ledger(row):
    if row is None or not row["data"]:
        return None
    return {"cls": row["cls"], "level": row["level"], "act": row["act"], "chapter": row["chapter"],
            "kills": row["kills"], "gold": row["gold"], "play_secs": row["play_secs"], "won": bool(row["won"]),
            "mode": row["mode"] or "normal", "updated": C.iso(row["updated"]), "version": row["version"],
            "size": len(row["data"])}


@anvil.server.callable(require_user=True)
def get_ledger():
    """Everything the ledger page (#home) needs: the save's summary, backups, the Hall listing."""
    me = C.require_user()
    row = _save_row(me)
    backups = [{"id": b.get_id(), "created": C.iso(b["created"]), "cls": b["cls"], "level": b["level"], "act": b["act"],
                "chapter": b["chapter"], "reason": b["reason"] or ""}
               for b in app_tables.save_backups.search(tables.order_by("created", ascending=False), owner=me)]
    return {"save": _ledger(row), "backups": backups[:BACKUP_KEEP],
            "listed": bool(row and row["listed"]), "hero_name": (row and row["hero_name"]) or "",
            "suggested_name": C.name_of(me)[:NAME_MAX]}


@anvil.server.callable(require_user=True)
def get_cloud_save():
    me = C.require_user()
    row = _save_row(me)
    if row is None or not row["data"]:
        return C.ok(save=None)
    return C.ok(save={"data": row["data"], "updated_ms": _ms(row["updated"]), "version": row["version"]})


@anvil.server.callable(require_user=True)
def put_cloud_save(text):
    """The Play page sends each new save (debounced). Returns the stored time so the page can compare later."""
    me = C.require_user()
    d, err = parse(text)
    if err:
        return C.fail(err)
    if C.rate_limited("put_cloud_save", 300, 3600):
        return C.fail("Too many cloud saves in one hour. Your game is still saved in this browser.")
    row = _write(me, text, d)
    return C.ok(updated_ms=_ms(row["updated"]), version=row["version"])


@anvil.server.callable(require_user=True)
def import_save(text):
    """A save.json file from the desktop game (or a download from here). The current cloud save is backed up first."""
    me = C.require_user()
    d, err = parse(text)
    if err:
        return C.fail(err)
    if C.rate_limited("import_save", 20, 3600):
        return C.fail("That's a lot of imports in one hour. Please try again later.")
    row = _save_row(me)
    if row is not None and row["data"]:
        cur, _ = parse(row["data"])
        if cur:
            _backup(me, row["data"], cur, "before import")
    _write(me, text, d, reason="imported")
    return C.ok(save=_ledger(_save_row(me)))


@anvil.server.callable(require_user=True)
def restore_backup(backup_id):
    me = C.require_user()
    b = C.row_by_id(app_tables.save_backups, backup_id)
    if b is None or b["owner"] != me:
        return C.fail("That backup isn't in your ledger any more.")
    d, err = parse(b["data"])
    if err:
        return C.fail("That backup can't be read: " + err)
    data = b["data"]
    row = _save_row(me)
    if row is not None and row["data"]:
        cur, _ = parse(row["data"])
        if cur:
            _backup(me, row["data"], cur, "before restore")
    _write(me, data, d)
    return C.ok(save=_ledger(_save_row(me)))


@anvil.server.callable(require_user=True)
def download_save():
    me = C.require_user()
    row = _save_row(me)
    if row is None or not row["data"]:
        return C.fail("There is no cloud save yet. Play while signed in and it appears here.")
    return C.ok(data=row["data"])


@anvil.server.callable(require_user=True)
def delete_cloud_save():
    """Deletes the cloud save and every backup (the copy in this browser stays)."""
    me = C.require_user()
    for b in app_tables.save_backups.search(owner=me):
        b.delete()
    row = _save_row(me)
    if row is not None:
        row.delete()
    return C.ok()


@anvil.server.callable(require_user=True)
def set_listing(listed, hero_name=""):
    me = C.require_user()
    name = C.text(hero_name, 60)
    if listed and len(name) < NAME_MIN:
        return C.fail("Choose a hero name for the Hall (at least %d characters)." % NAME_MIN)
    if len(name) > NAME_MAX:
        return C.fail("Hero names can be up to %d characters." % NAME_MAX)
    row = _save_row(me)
    if row is None:
        if listed:
            return C.fail("Play while signed in first: the Hall lists runs from your cloud save.")
        return C.ok(listed=False, hero_name=name)
    row.update(listed=bool(listed), hero_name=name)
    return C.ok(listed=bool(listed), hero_name=name)


def _hall_key(r):
    return (bool(r["won"]), r["act"] or 0, r["level"] or 0, r["kills"] or 0)


@anvil.server.callable
def get_hall():
    """Public: the furthest runs of players who chose to be listed (hero names only, never emails)."""
    DemoData.ensure_loaded()
    me = C.me()
    rows = [r for r in app_tables.saves.search(listed=True) if (r["hero_name"] or "").strip()]
    rows.sort(key=_hall_key, reverse=True)
    out = []
    for i, r in enumerate(rows[:HALL_SIZE]):
        out.append({"rank": i + 1, "name": r["hero_name"], "cls": r["cls"], "level": r["level"] or 1,
                    "act": r["act"] or 1, "chapter": r["chapter"] or 0, "won": bool(r["won"]), "kills": r["kills"] or 0,
                    "play_secs": r["play_secs"] or 0, "mode": r["mode"] or "normal", "updated": C.iso(r["updated"]),
                    "mine": me is not None and r["owner"] == me, "demo": bool(r["is_demo"])})
    total = len(rows)
    return {"rows": out, "total": total, "won": len([r for r in rows if r["won"]])}


def stats():
    """Admin overview numbers."""
    real = [r for r in app_tables.saves.search() if not r["is_demo"]]
    return {"saves": len(real), "listed": len([r for r in real if r["listed"]]), "won": len([r for r in real if r["won"]])}
