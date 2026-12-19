/* doa-play.js: the engine wrapper for the Play page. Loads the Godot 4.7 browser build of Debt of Ashes from Cloudflare
   R2 (arkvital-media Worker, games/doa/<build>.*), runs it on a canvas inside the Anvil page and connects it to the app:
   cloud saves (through Python callbacks), the licensed music (window.ArkMusic, tracks on R2) and progress events.
   Python wraps it in client_code/play.py; the game side is scripts/autoload/web_bridge.gd in ../debt-of-ashes-web.

   DOA.start(canvasEl, opts) -> Promise   (DOA.begin: the same, returns nothing; for Python)
     opts.user       signed-in user's id, or null (guest: saves stay in this browser)
     opts.cloud      {data, updated_ms} the cloud save, or null
     opts.forceCloud true = use the cloud save even if this browser has a newer one (after "Restore")
     opts.upload     fn(text) -> Promise<{ok, updated_ms}|null>  (Python: put_cloud_save)
     opts.onStatus   fn(kind, text)  kind: load | play | cloud | error
     opts.onExit     fn()            the game quit (its own Quit button)
     opts.onEvent    fn(name, json)  "act" / "won" from the game
   DOA.flush() -> Promise   upload the newest save now (before leaving the page)
   DOA.quit()               ask the engine to stop (the page then reloads)
   DOA.music(bool)          licensed music on/off (remembered)
   DOA.state()              for tests: {phase, saves, uploads, mode, build}
*/
(function () {
  'use strict';
  if (window.DOA) return;
  var BASE = (window.ARK_MEDIA_BASE || 'https://arkvital-media.addanapp.workers.dev/') + 'games/doa/';
  var LS = { owner: 'doa.owner', savedAt: 'doa.saved_at', music: 'doa.music' };
  var UPLOAD_GAP = 20000;      // at most one cloud upload per 20 s while playing; flush() sends the rest

  // game music mode -> licensed Audiio tracks on R2 (APP_MAKER/media/manifest.json, app "debtofashes")
  var MUSIC = {
    menu: ['the-labyrinth'],
    town: ['coming-home', 'divine-light', 'a-moment'],
    explore: ['insurgence', 'spiralis', 'waves', 'paving-a-way'],
    combat: ['waging-war', 'spellbound'],
    boss: ['dark-terrain', 'as-we-ascended'],
    interior: ['rescue-gone-wrong', 'spiralis'],
    cutscene: ['song-of-the-phoenix']
  };

  var st = { phase: 'idle', saves: 0, uploads: 0, failed: 0, mode: '', build: '', engine: null,
             pending: null, lastUp: 0, timer: 0, opts: null, musicFailed: false };

  function ls(k, v) {
    try { if (v === undefined) return localStorage.getItem(k); if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, String(v)); }
    catch (e) { return null; }
  }
  var lastStatus = '';
  function status(kind, text) {
    if (kind + text === lastStatus) return;   // the loader reports progress many times a second: only changes
    lastStatus = kind + text;
    try { st.opts && st.opts.onStatus && st.opts.onStatus(kind, text); } catch (e) {}
  }
  function musicOn() { return ls(LS.music) !== 'off'; }

  function loadScript(src) {
    return new Promise(function (res, rej) {
      var s = document.createElement('script');
      s.src = src; s.async = true; s.crossOrigin = 'anonymous';
      s.onload = res; s.onerror = function () { rej(new Error('Could not load the game engine from ' + src)); };
      document.head.appendChild(s);
    });
  }
  function buildInfo() {   // window.DOA_BUILD comes from theme/assets/doa-build.js (written by the game's build.py)
    var b = window.DOA_BUILD;
    return b && b.build ? Promise.resolve(b) : Promise.reject(new Error('No game build is set (doa-build.js).'));
  }

  // ---- the hooks the game calls (scripts/autoload/web_bridge.gd)
  window.DOA_SAVED = function (text) {
    st.saves++;
    ls(LS.savedAt, Date.now());
    if (!st.opts || !st.opts.user) { status('cloud', 'Saved in this browser'); return; }
    st.pending = text;
    schedule();
  };
  window.DOA_MUSIC = function (mode, act) {
    st.mode = mode;
    if (!window.ArkMusic || st.musicFailed) return false;
    var list = MUSIC[mode];
    if (!list) return false;
    if (!musicOn()) { window.ArkMusic.stop(1); return true; }   // music off: silence, not the game's own loops
    window.ArkMusic.play(list, { fade: 1.5, shuffle: list.length > 1, from: 'random' });
    return true;
  };
  window.DOA_DUCK = function (on) { if (window.ArkMusic) window.ArkMusic.duck(on ? 0.35 : 1); };
  window.DOA_VOLUME = function (v) { if (window.ArkMusic) window.ArkMusic.volume(Math.max(0, Math.min(1, +v || 0))); };
  window.DOA_EVENT = function (name, json) { try { st.opts && st.opts.onEvent && st.opts.onEvent(name, json); } catch (e) {} };

  function schedule() {
    if (st.timer) return;
    var wait = Math.max(0, st.lastUp + UPLOAD_GAP - Date.now());
    st.timer = setTimeout(function () { st.timer = 0; send(); }, wait);
  }
  function send() {
    if (!st.pending || !st.opts || !st.opts.upload) return Promise.resolve(true);
    var text = st.pending;
    st.pending = null;
    st.lastUp = Date.now();
    status('cloud', 'Saving to your ledger...');
    return Promise.resolve(st.opts.upload(text)).then(function (r) {
      if (r && r.ok) {
        st.uploads++;
        ls(LS.savedAt, Math.max(+ls(LS.savedAt) || 0, r.updated_ms || 0));
        status('cloud', 'Saved to your ledger');
        return true;
      }
      throw new Error((r && r.error) || 'not saved');
    }).catch(function (e) {
      st.failed++;
      if (!st.pending) st.pending = text;   // keep it: the next save or flush() tries again
      status('error', 'Cloud save failed, kept in this browser. Will try again.');
      setTimeout(schedule, 5000);
      return false;
    });
  }

  // Which save the game starts with. The browser's own save (Godot keeps user:// in IndexedDB) is used unless the
  // cloud has a newer one, someone else played here last, or the player asked to restore.
  function bootFor(o) {
    var owner = ls(LS.owner), savedAt = +ls(LS.savedAt) || 0, me = o.user ? String(o.user) : 'guest';
    var boot = { save: null, force: false, wipe: false };
    var someoneElse = owner && owner !== me;
    if (o.cloud && o.cloud.data) {
      boot.save = o.cloud.data;
      boot.force = !!(o.forceCloud || someoneElse || (o.cloud.updated_ms || 0) > savedAt + 2000);
    } else if (someoneElse) {
      boot.wipe = true;     // a shared computer: don't continue another player's local save
    }
    ls(LS.owner, me);
    if (boot.force || boot.wipe) ls(LS.savedAt, (o.cloud && o.cloud.updated_ms) || 0);
    return boot;
  }

  function start(canvas, o) {
    if (st.phase !== 'idle') return Promise.reject(new Error('The game is already running on this page.'));
    st.opts = o || {};
    st.phase = 'loading';
    window.DOA_BOOT = bootFor(st.opts);
    if (window.ArkMusic) {
      window.ArkMusic.enabled(musicOn());
      window.ArkMusic.onfail(function () { st.musicFailed = true; });
    }
    status('load', 'Opening the ledger...');
    return buildInfo().then(function (info) {
      st.build = info.build;
      return loadScript(BASE + info.build + '.js').then(function () { return info; });
    }).then(function (info) {
      if (typeof window.Engine !== 'function') throw new Error('The game engine did not start (no Engine).');
      var exe = BASE + info.build, sizes = {};
      sizes[exe + '.wasm'] = info.sizes.wasm;
      sizes[exe + '.pck'] = info.sizes.pck;
      var engine = new window.Engine({
        executable: exe,
        mainPack: exe + '.pck',
        fileSizes: sizes,
        canvas: canvas,
        canvasResizePolicy: 2,
        focusCanvas: true,
        experimentalVK: false,
        args: [],
        onProgress: function (cur, total) {
          var mb = function (n) { return (n / 1048576).toFixed(0); };
          if (total > 0) status('load', 'Counting the debts: ' + mb(cur) + ' of ' + mb(total) + ' MB');
          else status('load', 'Counting the debts: ' + mb(cur) + ' MB');
          st.progress = total > 0 ? cur / total : 0;
        },
        onExit: function () {
          st.phase = 'ended';
          send().then(function () { try { st.opts.onExit && st.opts.onExit(); } catch (e) {} });
        },
        onPrint: function () {},
        onPrintError: function () { if (window.DOA_DEBUG) console.warn.apply(console, arguments); }
      });
      st.engine = engine;
      return engine.startGame();
    }).then(function () {
      st.phase = 'playing';
      status('play', '');
      canvas.focus();
    }).catch(function (e) {
      st.phase = 'error';
      status('error', (e && e.message) || String(e));
      throw e;
    });
  }

  document.addEventListener('visibilitychange', function () { if (document.hidden && st.pending) send(); });
  window.addEventListener('pagehide', function () { if (st.pending) send(); });

  window.DOA = {
    start: start,
    // For Python: Anvil waits on a returned Promise, which would block the page for the whole download.
    // begin() returns nothing; every failure still reaches the page through onStatus('error', ...).
    begin: function (canvas, o) {
      start(canvas, o).catch(function (e) {
        if (st.phase !== 'error') { try { o && o.onStatus && o.onStatus('error', (e && e.message) || String(e)); } catch (x) {} }
      });
    },
    flush: function () { if (st.timer) { clearTimeout(st.timer); st.timer = 0; } return send(); },
    quit: function () { try { st.engine && st.engine.requestQuit(); } catch (e) {} },
    music: function (on) {
      ls(LS.music, on ? 'on' : 'off');
      if (!window.ArkMusic) return;
      window.ArkMusic.enabled(!!on);
      if (on && st.mode) window.DOA_MUSIC(st.mode, 0);
    },
    musicOn: musicOn,
    // DOA_FAKE_NO_WEBGL: set by tools/ui/*.js, which can't follow the page reload that leaving a running game needs
    webgl2: function () { if (window.DOA_FAKE_NO_WEBGL) return false; try { return !!document.createElement('canvas').getContext('webgl2'); } catch (e) { return false; } },
    state: function () {
      return { phase: st.phase, saves: st.saves, uploads: st.uploads, failed: st.failed, mode: st.mode, build: st.build,
               progress: st.progress || 0, music: window.ArkMusic ? window.ArkMusic.state() : null };
    }
  };
})();
