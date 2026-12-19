"""Server tests against the strict mock of Anvil (tools/testing/mock).

    python tools/testing/test_server.py          -> prints ALL OK, or the first failure

call(name, ...) runs a server function the way the browser does: by name, with require_user enforced,
and the reply must be JSON (a datetime or a row in a reply fails here, like it would break the page).
Add tests for every new server function: the happy path, bad input, and someone who isn't allowed.
"""
import datetime as dt
import importlib
import json
import os
import pathlib
import shutil
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
_tmp = pathlib.Path(tempfile.mkdtemp())
shutil.copytree(PROJECT / "server_code", _tmp / "app")
(_tmp / "app" / "__init__.py").write_text("")
os.environ["ANVIL_APP_YAML"] = str(PROJECT / "anvil.yaml")  # the mock's tables follow the app's own schema
sys.path[:0] = [str(HERE / "mock"), str(_tmp)]
import anvil.server  # noqa: E402
import anvil.users  # noqa: E402
import anvil.secrets  # noqa: E402
anvil.secrets.SECRETS["admin_emails"] = "admin@example.com"  # the App Secret, faked
from anvil.tables import app_tables as T  # noqa: E402

M = {p.stem: importlib.import_module("app." + p.stem) for p in sorted((PROJECT / "server_code").glob("*.py"))}
now = dt.datetime.now(dt.timezone.utc)


def call(name, *args):
    r = anvil.server.call(name, *args)
    json.dumps(r)  # strict: must be JSON-able
    return r


def as_user(row):
    anvil.users.CURRENT[0] = row
    anvil.server.session.use(row.get_id() if row is not None else None)


def denied(name, *args):
    try:
        call(name, *args)
    except anvil.server.PermissionDenied:
        return True
    return False


def ok(r, msg=""):
    assert isinstance(r, dict) and r.get("ok"), (msg, r)
    return r


def bad(r, msg=""):
    assert isinstance(r, dict) and r.get("ok") is False and r.get("error"), (msg, r)
    return r


def person(email, name=None, **kw):
    return T.users.add_row(email=email, enabled=True, signed_up=now, display_name=name, **kw)


# ---------------------------------------------------------------------------------- accounts
admin = person("admin@example.com", "The Admin")
ana = person("ana@example.com", "Ana")
bob = person("bob@example.com")

as_user(None)
assert call("get_me") is None
assert denied("update_profile", "X")
as_user(admin)
assert call("get_me")["is_admin"] is True, "ADMIN_EMAILS become admins on first sign-in"
as_user(ana)
me = call("get_me")
assert me["name"] == "Ana" and me["is_admin"] is False
assert ana["last_seen"] is not None
as_user(bob)
assert call("get_me")["name"] == "Bob", "a name comes from the email when none is set"
bad(call("update_profile", " x "))
assert ok(call("update_profile", "  Bob   Stone "))["me"]["name"] == "Bob Stone"

# ---------------------------------------------------------------------------------- feedback
as_user(None)
bad(call("submit_feedback", "bug", "hi"))
ok(call("submit_feedback", "bug", "The button is broken", "guest@example.com", {"page": "#home", "evil": "x" * 9999}))
fb = T.feedback.search()[0]
assert fb["name"] == "Guest" and fb["email"] == "guest@example.com" and "evil" not in fb["context"] and fb["status"] == "new"
for i in range(4):
    ok(call("submit_feedback", "idea", "Idea number %d" % i))
bad(call("submit_feedback", "idea", "One too many this hour"), "rate limit")
as_user(ana)
ok(call("submit_feedback", "nonsense-kind", "Signed-in feedback"))
assert T.feedback.get(message="Signed-in feedback")["kind"] == "other"
assert denied("list_feedback")
as_user(admin)
lst = call("list_feedback")
assert lst["counts"]["new"] == 6 and len(lst["items"]) == 6
fid = lst["items"][0]["id"]
ok(call("set_feedback_status", fid, "done", "Fixed it"))
assert call("list_feedback", "done")["items"][0]["note"] == "Fixed it"
bad(call("set_feedback_status", fid, "weird"))
bad(call("set_feedback_status", "nope", "done"))
ok(call("delete_feedback", fid))
assert len(call("list_feedback")["items"]) == 5

# ---------------------------------------------------------------------------------- admin
as_user(ana)
for fn, args in [("admin_overview", ()), ("list_users", ()), ("set_admin", (bob.get_id(), True)), ("demo_load", ()), ("demo_remove", ())]:
    assert denied(fn, *args), fn
as_user(admin)
ov = call("admin_overview")
assert ov["users"] == 3 and ov["admins"] == 1 and ov["feedback_new"] == 5
assert len(call("list_users")["users"]) == 3 and len(call("list_users", "bob")["users"]) == 1
ok(call("set_admin", bob.get_id(), True))
assert bob["is_admin"] is True
bad(call("set_admin", admin.get_id(), False), "can't remove your own admin")
ok(call("set_enabled", bob.get_id(), False))
assert bob["enabled"] is False
bad(call("set_enabled", admin.get_id(), False))
ok(call("set_enabled", bob.get_id(), True))
ok(call("set_admin", bob.get_id(), False))
assert bob["is_admin"] is False

# ---------------------------------------------------------------------------------- demo data + the Hall of Records
DEMO_N = len(M["DemoData"].DEMO_HEROES)
as_user(None)
hall = call("get_hall")
assert M["DemoData"].state() == "loaded" and hall["total"] == DEMO_N, "demo loads on first visit"
assert hall["rows"][0]["won"] and hall["rows"][0]["act"] == 5, "a finished run ranks first"
assert all("email" not in r and not r["mine"] for r in hall["rows"]), "the Hall never shows emails"
as_user(admin)
ok(call("demo_remove"))
assert M["DemoData"].state() == "removed" and call("get_hall")["total"] == 0
assert not T.users.search(is_demo=True)
as_user(None)
call("get_hall")
assert M["DemoData"].state() == "removed", "removed demo data doesn't come back by itself"
as_user(admin)
ok(call("demo_load"))
ok(call("demo_load"))
assert call("get_hall")["total"] == DEMO_N, "reloading replaces the demo instead of doubling it"

# ---------------------------------------------------------------------------------- cloud saves
SAVE = json.dumps({"cls": "courier", "level": 7, "act": 2, "chapter": 1, "kills": 120, "gold": 640, "time": 5400.5,
                   "won": False, "mode": "normal", "inv": [], "equip": {}})
as_user(None)
for fn, args in [("get_ledger", ()), ("get_cloud_save", ()), ("put_cloud_save", (SAVE,)), ("import_save", (SAVE,)),
                 ("restore_backup", ("x",)), ("download_save", ()), ("delete_cloud_save", ()), ("set_listing", (True, "Ana"))]:
    assert denied(fn, *args), fn
as_user(ana)
led = call("get_ledger")
assert led["save"] is None and led["backups"] == [] and led["listed"] is False and led["suggested_name"] == "Ana"
assert ok(call("get_cloud_save"))["save"] is None
bad(call("download_save"), "nothing to download yet")
bad(call("put_cloud_save", ""), "empty")
bad(call("put_cloud_save", "not json"), "not JSON")
bad(call("put_cloud_save", json.dumps({"cls": "wizard"})), "not one of the three classes")
bad(call("put_cloud_save", json.dumps([1, 2])), "not an object")
bad(call("put_cloud_save", json.dumps({"cls": "notary", "pad": "x" * 700000})), "too big")
bad(call("set_listing", True, "Ana"), "no run to list yet")
r = ok(call("put_cloud_save", SAVE))
assert r["version"] == 1 and r["updated_ms"] > 0
led = call("get_ledger")
assert led["save"]["cls"] == "courier" and led["save"]["level"] == 7 and led["save"]["play_secs"] == 5400
assert len(led["backups"]) == 1, "the first save makes a backup"
cs = ok(call("get_cloud_save"))["save"]
assert cs["data"] == SAVE and cs["version"] == 1
s2 = json.loads(SAVE); s2["level"] = 8
ok(call("put_cloud_save", json.dumps(s2)))
assert len(call("get_ledger")["backups"]) == 1, "no backup for a small step within 30 minutes"
s2["act"] = 3
ok(call("put_cloud_save", json.dumps(s2)))
assert len(call("get_ledger")["backups"]) == 2, "a new act makes a backup"
s2["level"] = 999999; s2["act"] = 77; s2["kills"] = -5
ok(call("put_cloud_save", json.dumps(s2)))
led = call("get_ledger")
assert led["save"]["level"] == 999 and led["save"]["act"] == 5 and led["save"]["kills"] == 0, "numbers are clamped"
# restore: the current save is backed up first, then the old one comes back
first = [b for b in led["backups"] if b["level"] == 7][0]   # (the mock clock stands still, so pick by content)
r = ok(call("restore_backup", first["id"]))
assert r["save"]["level"] == 7 and r["save"]["act"] == 2, (r, led["backups"])
assert any(b["reason"] == "before restore" for b in call("get_ledger")["backups"])
bad(call("restore_backup", "nonsense"))
as_user(bob)
bad(call("restore_backup", first["id"]), "someone else's backup")
assert call("get_ledger")["save"] is None, "bob sees only his own ledger"
as_user(ana)
# import: same checks as a save, backs up the current one
bad(call("import_save", "{}"))
imp = json.loads(SAVE); imp["cls"] = "bailiff"; imp["won"] = True; imp["act"] = 5
r = ok(call("import_save", json.dumps(imp)))
assert r["save"]["cls"] == "bailiff" and r["save"]["won"] is True
reasons = [b["reason"] for b in call("get_ledger")["backups"]]
assert "before import" in reasons and "imported" in reasons
assert len(reasons) <= M["Saves"].BACKUP_KEEP
for i in range(20):
    ok(call("import_save", json.dumps(dict(imp, level=10 + i)))) if i < 18 else None
assert len(call("get_ledger")["backups"]) == M["Saves"].BACKUP_KEEP, "old backups are trimmed"
assert ok(call("download_save"))["data"].startswith("{")
# the Hall: opt-in, hero names only
bad(call("set_listing", True, " "), "needs a name")
bad(call("set_listing", True, "x" * 40), "name too long")
ok(call("set_listing", True, "Ana the Auditor's Bane"))
hall = call("get_hall")
mine = [r for r in hall["rows"] if r["mine"]]
assert len(mine) == 1 and mine[0]["name"] == "Ana the Auditor's Bane" and mine[0]["won"]
as_user(None)
assert not any(r["mine"] for r in call("get_hall")["rows"])
as_user(ana)
ok(call("set_listing", False, "Ana the Auditor's Bane"))
assert not any(r["mine"] for r in call("get_hall")["rows"]), "unlisting removes the run from the Hall"
as_user(admin)
assert call("admin_overview")["saves"] == {"saves": 1, "listed": 0, "won": 1}
as_user(ana)
ok(call("delete_cloud_save"))
led = call("get_ledger")
assert led["save"] is None and led["backups"] == []
assert not T.saves.search(owner=ana) and not T.save_backups.search(owner=ana)

# ---------------------------------------------------------------------------------- Privacy & Terms
if "legal_server" in M:
    as_user(ana)
    st = call("legal_state")
    assert st["signedIn"] and st["accepted_version"] is None
    ok(call("legal_accept", st["version"], "signup"))
    assert ana["legal_source"] == "signup" and call("legal_state")["accepted_version"] == st["version"]

# ---------------------------------------------------------------------------------- schema check (App Board): names only, never data
r = anvil.server.ENDPOINTS["/schema-check"](tables="users, saves,no_such_table")
json.dumps(r)
assert "email" in r["tables"]["users"] and "hero_name" in r["tables"]["saves"] and r["tables"]["no_such_table"] is None, r

# ---------------------------------------------------------------------------------- every callable is covered by a permission check
# A callable that changes data without require_user / a C.require_* check is a security hole. List the public ones here.
PUBLIC = {"log_client_error", "get_me", "session_ping", "submit_feedback", "get_hall", "legal_state", "legal_accept", "lifetime_status", "lifetime_confirm", "subscription_status", "subscription_confirm", "items_status", "items_checkout", "items_confirm"}
for name, (f, need) in sorted(anvil.server.CALLABLES.items()):
    if name in PUBLIC:
        continue
    assert need, "%s is callable by anyone: add require_user=True (or list it in PUBLIC in test_server.py)" % name

print("ALL OK (%d server functions)" % len(anvil.server.CALLABLES))
