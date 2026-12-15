const fs = require('fs');
const path = require('path');
const assert = require('node:assert/strict');
const { JSDOM, VirtualConsole } = require('jsdom');
const dir = path.dirname(__dirname);
const html = fs.readFileSync(path.join(dir, 'desktop.html'), 'utf8');
const code = fs.readFileSync(path.join(dir, 'desktop.js'), 'utf8');
const dom = new JSDOM('<!doctype html><html data-motion="on"><body>' + html + '</body></html>', { runScripts: 'outside-only', pretendToBeVisual: true, url: 'https://aetheros-official.pages.dev/' });
const w = dom.window, d = w.document;
let exported = [];
w.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
w.ResizeObserver = class { observe() {} };
w.IntersectionObserver = class { observe() {} };
Object.defineProperty(d.getElementById('desktop-demo'), 'clientWidth', { configurable: true, value: 1000 });
w.HTMLElement.prototype.getBoundingClientRect = function () {
  if (this.id === 'desktop-demo') return { left: 0, top: 0, right: 1000, bottom: 640, width: 1000, height: 640 };
  return { left: 80, top: 100, right: 790, bottom: 530, width: 710, height: 430 };
};
w.Blob = class { constructor(parts, options) { exported.push({ parts, options }); } };
w.URL.createObjectURL = () => 'blob:https://aetheros-official.pages.dev/test-note';
w.URL.revokeObjectURL = () => {};
const originalClick = w.HTMLElement.prototype.click;
w.HTMLElement.prototype.click = function () { if (this.tagName !== 'A') return originalClick.call(this); };
const q = s => d.querySelector(s);
const qa = s => Array.from(d.querySelectorAll(s));
const click = s => { const el = q(s); assert.ok(el, 'Missing selector ' + s); el.click(); return el; };
const visibleWindows = () => qa('.desk-window').filter(el => !el.hidden);
const run = async () => {
  w.eval(code);
  const api = w.AetherDesktop;
  api.init({ language: 'it', appearance: 'pearl' });
  assert.equal(visibleWindows().length, 1);
  assert.equal(q('#desk-window').dataset.appWindow, 'files');
  api.openApp('control');
  assert.equal(visibleWindows().length, 2, 'Files must stay visible after opening Control');
  click('[data-app-window="files"] [data-desk-folder="documents"]');
  assert.equal(q('[data-app-window="files"] .desk-files-heading').textContent, 'Documenti');
  assert.match(q('[data-app-window="files"] .desk-file-status').textContent, /1 elemento/);
  api.openApp('notes');
  assert.equal(visibleWindows().length, 3);
  assert.equal(q('[data-app-window="files"] .desk-files-heading').textContent, 'Documenti', 'File navigation state must persist');
  q('#desk-note-title').value = 'Test <b>title</b>';
  q('#desk-note-text').value = 'Body <img src=x onerror=alert(1)> literal \\n remains.';
  q('#desk-note-text').dispatchEvent(new w.Event('input', { bubbles: true }));
  click('[data-desk-command="save-note"]');
  const saved = JSON.parse(w.localStorage.getItem('aether-playground-note-v1'));
  assert.equal(saved.text, q('#desk-note-text').value);
  assert.equal(q('[data-app-window="notes"] img'), null, 'User note markup must not become DOM');
  api.setLanguage('en');
  assert.equal(q('#desk-note-title').value, saved.title);
  assert.equal(q('#desk-note-text').value, saved.text);
  assert.match(q('[data-app-window="files"] .desk-file-status').textContent, /1 item/);
  assert.equal(api.setWallpaper({ id: 'aurora', url: 'https://evil.invalid/x.svg' }), false);
  assert.equal(api.setWallpaper({ id: 'aurora', url: 'data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22/%3E' }), true);
  assert.equal(q('#desktop-demo').dataset.externalWallpaper, 'true');
  assert.equal(api.setWallpaper({ id: 'aurora', url: 'blob:https://evil.invalid/id' }), false);
  api.setAppearance('midnight');
  assert.equal(q('#desktop-demo').dataset.appearance, 'midnight');
  assert.equal(q('[data-desk-appearance="midnight"]').getAttribute('aria-pressed'), 'true');
  d.documentElement.dataset.motion = 'off';
  await new Promise(resolve => setTimeout(resolve, 5));
  assert.equal(q('#desk-motion-toggle').disabled, true, 'Global motion preference must disable conflicting local control');
  api.showSpaces();
  assert.equal(q('#desk-overlay').hidden, false);
  assert.equal(q('[data-app-window="notes"]').inert, true);
  click('[data-desk-move-space="1"]');
  assert.equal(q('#desk-overlay').hidden, true);
  assert.equal(q('#desk-space-indicator').textContent, 'Space 2');
  assert.equal(q('[data-app-window="notes"]').hidden, false);
  assert.equal(q('[data-app-window="files"]').hidden, true);
  api.switchWorkspace(0);
  assert.equal(q('[data-app-window="notes"]').hidden, true);
  api.openApp('notes');
  assert.equal(q('#desk-space-indicator').textContent, 'Space 2', 'Opening a running app should return to its Space');
  click('[data-app-window="notes"] [data-window-action="minimize"]');
  assert.equal(q('[data-app-window="notes"]').hidden, true);
  assert.equal(q('.desk-dock-item[data-demo-app="notes"]').dataset.minimized, 'true');
  api.openApp('notes');
  assert.equal(q('#desk-note-text').value, saved.text);
  api.showLauncher();
  click('.desk-launcher-item[data-demo-app="power"]');
  assert.equal(q('#desk-overlay').hidden, true);
  assert.equal(q('[data-app-window="power"]').hidden, false);
  api.openApp('search');
  q('#desk-search-input').value = 'Notes';
  q('#desk-search-input').dispatchEvent(new w.Event('input', { bubbles: true }));
  assert.equal(qa('.desk-search-result').length, 1);
  assert.equal(q('#desk-search-count').textContent, '1 result');
  click('.desk-search-result');
  assert.equal(d.activeElement.id, 'desk-note-title', 'Search should transfer focus to opened content');
  click('[data-desk-command="export-note"]');
  assert.equal(exported.length, 1);
  assert.equal(exported[0].parts[0], saved.title + '\n\n' + saved.text, 'Text export must preserve literal escapes and user text');
  const ids = qa('[id]').map(el => el.id);
  assert.equal(ids.length, new Set(ids).size, 'Dynamic windows must not duplicate IDs');
  api.reset();
  assert.equal(visibleWindows().length, 1);
  assert.equal(JSON.parse(w.localStorage.getItem('aether-playground-note-v1')).text, saved.text, 'Reset must never delete saved notes');
  api.openApp('notes');
  assert.equal(q('#desk-note-text').value, saved.text, 'Reset must retain note content in memory');
  api.openApp('control');
  Object.defineProperty(d.getElementById('desktop-demo'), 'clientWidth', { configurable: true, value: 360 });
  api.openApp('files');
  assert.equal(visibleWindows().length, 1, 'Mobile should show only foreground window while retaining other app state');
  api.openApp('notes');
  assert.equal(visibleWindows().length, 1);
  assert.equal(q('#desk-note-text').value, saved.text);
  api.showSpaces();
  q('#desk-overlay-close').dispatchEvent(new w.KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }));
  assert.equal(q('#desk-overlay').hidden, true);
  assert.equal(q('[data-app-window="notes"]').inert, false);
  console.log('PASS: independent windows/state, File navigation, Notes safe save/export/reset, workspace switching/move, launcher, Spotlight focus/counts, wallpaper URL restrictions, appearance/motion, dynamic IDs, compact mode and Escape.');
};
function testGlobalSearchFromContentDialogs() {
  // Use the built page for its complete markup and bundled gallery fixture,
  // but execute current ui.js so this regression also runs before a rebuild.
  let destination = '';
  const page = new JSDOM(fs.readFileSync(path.join(dir, 'index.html'), 'utf8'), {
    url: 'https://aetheros-official.pages.dev/', runScripts: 'outside-only',
    pretendToBeVisual: true, virtualConsole: new VirtualConsole(),
    beforeParse(window) {
      window.matchMedia = () => ({ matches: false, addEventListener() {}, removeEventListener() {} });
      window.IntersectionObserver = class { observe() {} unobserve() {} disconnect() {} };
      window.HTMLElement.prototype.scrollIntoView = function () { destination = this.id; };
      window.HTMLDialogElement.prototype.showModal = function () { this.open = true; };
      window.HTMLDialogElement.prototype.close = function () {
        this.open = false;
        this.dispatchEvent(new window.Event('close'));
      };
    }
  });
  try {
    const window = page.window, document = window.document;
    const gallery = Array.from(document.scripts).find(script => /window\.AetherGallery\s*=\s*Object\.freeze/.test(script.textContent));
    assert.ok(gallery, 'The built page must contain the gallery fixture');
    window.eval(gallery.textContent);
    window.eval(fs.readFileSync(path.join(dir, 'hub.js'), 'utf8'));
    window.eval(fs.readFileSync(path.join(dir, 'ui.js'), 'utf8'));
    for (const [dialogId, open] of [
      ['aether-hub', () => window.AetherHub.open('install')],
      ['gallery-dialog', () => window.AetherGallery.open(0)]
    ]) {
      open();
      assert.equal(document.getElementById(dialogId).open, true);
      document.dispatchEvent(new window.KeyboardEvent('keydown', { key: 'k', ctrlKey: true, bubbles: true, cancelable: true }));
      assert.equal(document.getElementById(dialogId).open, false, 'Global search must close the previous content dialog');
      assert.equal(document.getElementById('search-dialog').open, true);
      assert.equal(document.activeElement.id, 'site-search');
      const input = document.getElementById('site-search');
      input.value = 'Scarica Aether OS';
      input.dispatchEvent(new window.Event('input', { bubbles: true }));
      document.querySelector('[data-command="download"]').click();
      assert.equal(destination, 'download');
      assert.equal(document.querySelectorAll('dialog[open]').length, 0, 'Download must not stay hidden behind another dialog');
      assert.equal(document.body.style.overflow, '', 'The Resource Center must restore its page overflow state');
      assert.equal(document.body.classList.contains('dialog-open'), false);
    }
    console.log('PASS: Resource Center/Gallery → Ctrl+K → Download closes the previous modal and restores page navigation.');
  } finally { page.window.close(); }
}
run().then(() => { dom.window.close(); testGlobalSearchFromContentDialogs(); }).catch(error => { console.error(error); dom.window.close(); process.exitCode = 1; });
