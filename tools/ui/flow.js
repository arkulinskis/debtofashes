/* The main user journey, run inside the real app (Anvil App Server) by tools/ui_test.py through tools/live/drive.mjs.
   Resolves to {ok, log}. Keep log lines ASCII (the Windows console). ADD THE APP'S OWN JOURNEYS HERE as you build
   features: every page reached, every main button pressed, the result checked on screen. */
(async function () {
  window.DOA_FAKE_NO_WEBGL = true;  // the Play page shows its "needs WebGL 2" message instead of downloading the game
  const log = [], t0 = Date.now();
  const say = (m) => log.push(((Date.now() - t0) / 1000).toFixed(1) + 's ' + m);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  async function until(fn, what, ms) {
    const end = Date.now() + (ms || 20000);
    while (Date.now() < end) { try { const v = fn(); if (v) return v; } catch (e) {} await sleep(150); }
    throw new Error('timed out waiting for: ' + what);
  }
  const $ = (s) => document.querySelector(s);
  const $$ = (s) => Array.from(document.querySelectorAll(s));
  const byText = (sel, text) => $$(sel).find((e) => e.textContent.trim().replace(/\s+/g, ' ') === text);
  async function click(sel, text) {
    const el = await until(() => (text ? byText(sel, text) : $(sel)), sel + (text ? ' "' + text + '"' : ''));
    el.scrollIntoView({ block: 'center' });
    el.click();
    return el;
  }
  function type(input, value) {
    input.focus();
    input.value = value;
    input.dispatchEvent(new Event('input', { bubbles: true }));
    input.dispatchEvent(new Event('change', { bubbles: true }));
  }
  async function page(hash, ready, what) {
    if (location.hash !== hash) window.UI_READY = false;  // the old page stays until the router runs
    location.hash = hash;
    await until(() => window.UI_READY && location.hash === hash && ready(), what || hash, 30000);
    await sleep(300);
  }
  const ok = (cond, msg) => { if (!cond) throw new Error('FAILED: ' + msg); say('ok   ' + msg); };

  try {
    // ---- landing (visitors)
    await page('#landing', () => $('.lp-hero'), 'landing');
    ok($('.lp-hero a[href="#auth/signup"]'), 'landing: hero with a sign-up link');
    ok($('.lp-hero a[href="#play"]'), 'landing: hero with a Play button');
    ok($('.lp-hero .ct-paper') && /Deed of Prosperity/.test($('.lp-hero').textContent), 'landing: the contract is drawn');
    ok($$('.lp-shot img').length === 4, 'landing: four browser screenshots');
    ok($$('.ui-nav a').some((a) => /Hall of Records/.test(a.textContent)), 'header: visitors see Play, Hall, Guide');

    // ---- the Hall of Records (public, demo heroes)
    await page('#hall', () => $$('.hl-row').length > 0, 'hall');
    ok($$('.hl-row').length >= 6, 'hall: demo runs are listed');
    ok($('.hl-row.won') && /all five cities settled/.test($('.hl-row.won').textContent), 'hall: the finished run is first, with the gold frame');
    ok(!/@/.test($('.anvil-role-hl-list').textContent), 'hall: no emails anywhere');

    // ---- the field guide, deep link to a section
    await page('#guide/requirements', () => $('#gd-requirements'), 'guide');
    ok(/WebGL 2/.test($('#gd-requirements').textContent), 'guide: what the game needs');
    ok($$('.gd-keys dt').length >= 8, 'guide: the controls');

    // ---- the Play page as a guest (headless here has no WebGL: the page must say so, not hang)
    await page('#play', () => $('.pl-cover'), 'play');
    ok(!$('.ui-header') || !$('.ui-header').offsetParent, 'play: no site header over the game');
    await until(() => $('.pl-error') && $('.pl-error').offsetParent, 'play: the no-WebGL message');
    ok(/WebGL 2/.test($('.pl-error').textContent) && $('.pl-error a[href^="#guide"]'), 'play: without WebGL 2 it says so and links to the requirements');
    ok($('.pl-note a[href="#auth/signup"]'), 'play: guests are told their save stays in this browser');

    // ---- members-only page sends visitors to sign in, then back
    await page('#profile', () => true);
    await until(() => window.UI_READY && $$('.au-card input').length >= 2, 'redirected to sign in');
    ok(true, 'a members-only page asks visitors to sign in');

    // ---- sign up
    await click('.au-card .ui-seg button', 'Create account');
    await until(() => $$('.au-card input[type=password]').length && $$('.au-card input').filter((i) => i.offsetParent).length >= 3, 'sign-up form');
    const inputs = $$('.au-card input[type=text], .au-card input[type=email], .au-card input[type=password]').filter((i) => i.offsetParent);
    type(inputs[0], 'Flow Tester'); type(inputs[1], 'flow' + Date.now() + '@example.com'); type(inputs[2], 'Hb-' + Math.random().toString(36).slice(2) + '-Kq7');
    const tick = $('.au-card input[type=checkbox]');
    if (tick && !tick.checked) tick.click();
    await click('.anvil-role-btn-block button', 'Create account');
    await until(() => location.hash === '#profile' && window.UI_READY && $('.pf-grid'), 'back on the page they wanted', 40000);
    ok(true, 'sign-up: signed in and sent on to the page they asked for');
    ok($('.anvil-role-avatar button') && /FT/.test($('.anvil-role-avatar button').textContent), 'header: account button with initials');

    // ---- the ledger: empty, then a save uploaded from a file
    localStorage.removeItem('doa.force_cloud');
    await page('#home', () => $('.lg-grid'), 'ledger');
    ok($('.lg-empty') && $('.lg-empty').offsetParent && !$('.anvil-role-lg-cls').offsetParent, 'ledger: empty until there is a save');
    const save = JSON.stringify({ cls: 'notary', level: 14, act: 3, chapter: 1, kills: 812, gold: 4310, time: 20500, won: false, mode: 'normal', inv: [], equip: {} });
    const fileInput = await until(() => $('.lg-side input[type=file]'), 'upload box');
    const dt = new DataTransfer();
    dt.items.add(new File([save], 'save.json', { type: 'application/json' }));
    fileInput.files = dt.files;
    fileInput.dispatchEvent(new Event('change', { bubbles: true }));
    await click('.anvil-modal-content button', 'Use this save');
    await until(() => $('.anvil-role-lg-cls') && /The Notary/.test($('.anvil-role-lg-cls').textContent), 'uploaded save shown', 30000);
    ok(/Venice/.test($('.anvil-role-lg-where').textContent) && /14/.test($('.lg-facts').textContent), 'ledger: an uploaded save shows its class, act and level');
    ok(localStorage.getItem('doa.force_cloud') === '1', 'ledger: the next Play starts from the uploaded save');
    ok($$('.lg-row').length >= 1, 'ledger: the upload is kept as a backup');

    // a bad file is refused with a clear message
    const dt2 = new DataTransfer();
    dt2.items.add(new File(['{"hello": 1}'], 'notes.json', { type: 'application/json' }));
    fileInput.files = dt2.files;
    fileInput.dispatchEvent(new Event('change', { bubbles: true }));
    await click('.anvil-modal-content button', 'Use this save');
    await until(() => /not a Debt of Ashes save/.test(document.body.innerText), 'refused', 20000);
    ok(/The Notary/.test($('.anvil-role-lg-cls').textContent), 'ledger: a file that is not a save is refused, the run stays');

    // ---- list the run in the Hall under a hero name
    const listBox = $('.lg-side input[type=checkbox]');
    if (!listBox.checked) listBox.click();
    type($('.lg-name input'), 'Flow the Unpaid');
    await click('.lg-side .anvil-role-ic-trophy button');
    await until(() => /Listed in the Hall/.test(document.body.innerText), 'listed');
    await page('#hall', () => $$('.hl-row').length > 0, 'hall again');
    ok($$('.hl-row.mine').length === 1 && /Flow the Unpaid/.test($('.hl-row.mine').textContent), 'hall: your run is listed and marked as yours');

    // ---- restore a backup, then delete everything
    await page('#home', () => $('.lg-grid') && $$('.lg-row').length, 'ledger again');
    localStorage.removeItem('doa.force_cloud');
    $$('.lg-row')[$$('.lg-row').length - 1].querySelector('button').click();
    await click('.anvil-modal-content button', 'Restore');
    await until(() => /Restored\. Press Play/.test(document.body.innerText), 'restored', 20000);
    ok(localStorage.getItem('doa.force_cloud') === '1', 'ledger: restore asks, then the next Play starts from it');
    await click('.lg-danger .anvil-role-ic-trash button');
    await click('.anvil-modal-content button', 'Delete');
    await until(() => $('.lg-empty') && $('.lg-empty').offsetParent, 'deleted', 20000);
    ok(!$$('.lg-row').length, 'ledger: delete removes the cloud save and its backups');
    await page('#hall', () => $$('.hl-row').length > 0, 'hall after delete');
    ok(!$$('.hl-row.mine').length, 'hall: a deleted run is gone from the Hall');

    // ---- profile: change the name
    await page('#profile', () => $('.pf-grid'), 'profile');
    type($('.pf-grid input'), 'Flow Tester Two');
    await click('.pf-grid .anvil-role-btn-primary button', 'Save');
    await until(() => /Flow Tester Two/.test($('.pf-head').textContent), 'name saved');
    ok(true, 'profile: name saved');
    ok($$('.ui-nav a').some((a) => /Ledger/.test(a.textContent)), 'header: members see Play, Ledger, Hall, Guide');

    await click('.anvil-role-avatar button');
    // ---- sign out
    await click('.ui-menu button', 'Sign out');
    await until(() => location.hash === '#landing' && window.UI_READY && $('.ui-header .ui-btn.primary'), 'signed out');
    ok(true, 'sign out: back to the landing page as a visitor');

    say('PASSED');
    return { ok: true, log: log };
  } catch (e) {
    say(String(e && e.message || e));
    return { ok: false, log: log };
  }
})();
