/* For screenshots of member pages: sign up a fresh account and add one item. Resolves to window.SEED.
   Extend it so every member page has something to show (the app's own main objects). */
(async function () {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  async function until(fn, what, ms) {
    const end = Date.now() + (ms || 30000);
    while (Date.now() < end) { try { const v = fn(); if (v) return v; } catch (e) {} await sleep(150); }
    throw new Error('timed out waiting for: ' + what);
  }
  const $ = (s) => document.querySelector(s), $$ = (s) => Array.from(document.querySelectorAll(s));
  function type(input, value) {
    input.focus(); input.value = value;
    input.dispatchEvent(new Event('input', { bubbles: true })); input.dispatchEvent(new Event('change', { bubbles: true }));
  }
  try {
    if (location.hash !== '#auth/signup') window.UI_READY = false;
    location.hash = '#auth/signup';
    await until(() => window.UI_READY && $$('.au-card input').length >= 3, 'sign-up');
    const inputs = $$('.au-card input[type=text], .au-card input[type=email], .au-card input[type=password]');
    type(inputs[0], 'Sam Rivera'); type(inputs[1], 'shots' + Date.now() + '@example.com'); type(inputs[2], 'Hb-' + Math.random().toString(36).slice(2) + '-Kq7');
    const tick = $('.au-card input[type=checkbox]'); if (tick && !tick.checked) tick.click();
    $$('.anvil-role-btn-block button').find((b) => /Create account/.test(b.textContent)).click();
    await until(() => location.hash === '#home' && window.UI_READY, 'home', 60000);
    // a real run in the ledger: upload a save (Venice, level 14 Notary), then list it in the Hall under a long name
    await until(() => $('.lg-grid'), 'ledger');
    const save = JSON.stringify({ cls: 'notary', level: 14, act: 3, chapter: 2, kills: 812, gold: 4310, time: 20500, won: false, mode: 'normal', inv: [], equip: {} });
    const fileInput = await until(() => $('.lg-side input[type=file]'), 'upload box');
    const dt = new DataTransfer();
    dt.items.add(new File([save], 'save.json', { type: 'application/json' }));
    fileInput.files = dt.files;
    fileInput.dispatchEvent(new Event('change', { bubbles: true }));
    const use = await until(() => $$('.anvil-modal-content button').find((b) => b.textContent.trim() === 'Use this save'), 'confirm');
    use.click();
    await until(() => $('.anvil-role-lg-cls') && /Notary/.test($('.anvil-role-lg-cls').textContent), 'run shown');
    const box = $('.lg-side input[type=checkbox]');
    if (!box.checked) box.click();
    type($('.lg-name input'), 'Sam the Thoroughly Unreimbursed');
    $('.lg-side .anvil-role-ic-trophy button').click();
    await until(() => /Listed in the Hall/.test(document.body.innerText), 'listed');
    localStorage.removeItem('doa.force_cloud');
    window.SEED = { home: '#home' };
    return window.SEED;
  } catch (e) {
    return { error: String(e && e.message || e) };
  }
})();
