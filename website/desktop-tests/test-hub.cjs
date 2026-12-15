/* Resource Center interaction checks. Run: node --test desktop-tests/test-hub.cjs */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM } = require('jsdom');
const root = path.dirname(__dirname);
const html = fs.readFileSync(path.join(root, 'hub.html'), 'utf8');
const code = fs.readFileSync(path.join(root, 'hub.js'), 'utf8');

function setup(t) {
  const dom = new JSDOM('<!doctype html><html lang="it"><body><button id="external" data-hub-open="install">Start</button><section id="download"></section>' + html + '</body></html>', {
    runScripts: 'outside-only', pretendToBeVisual: true, url: 'https://aetheros-official.pages.dev/'
  });
  t.after(() => dom.window.close());
  const w = dom.window, d = w.document, downloads = [], network = [];
  w.HTMLElement.prototype.scrollIntoView = function () {};
  w.fetch = (...args) => { network.push(args); throw new Error('Hub must not call a remote service'); };
  w.Blob = class { constructor(parts, options) { downloads.push({ parts, options }); } };
  w.URL.createObjectURL = () => 'blob:https://aetheros-official.pages.dev/hub-test';
  w.URL.revokeObjectURL = () => {};
  const originalClick = w.HTMLElement.prototype.click;
  w.HTMLElement.prototype.click = function () { if (this.tagName !== 'A') return originalClick.call(this); };
  w.eval(code);
  w.AetherHub.init({ language: 'it' });
  const q = selector => d.querySelector(selector);
  const qa = selector => Array.from(d.querySelectorAll(selector));
  const click = selector => { const node = q(selector); assert.ok(node, selector); node.click(); return node; };
  const input = (selector, value, event = 'input') => { const node = q(selector); assert.ok(node, selector); node.value = value; node.dispatchEvent(new w.Event(event, { bubbles: true })); return node; };
  return { w, d, q, qa, click, input, api: w.AetherHub, downloads, network };
}

test('initialization is idempotent and leaves the dialog closed', t => {
  const { api, q } = setup(t); api.init({ language: 'it' });
  assert.equal(q('#aether-hub').open, false);
  assert.equal(typeof api.setLanguage, 'function');
});

test('external install trigger opens the modal and locks page scrolling', t => {
  const { click, q, d } = setup(t); click('#external');
  assert.equal(q('#aether-hub').open, true);
  assert.equal(d.body.style.overflow, 'hidden');
  assert.equal(q('[data-hub-tab="install"]').getAttribute('aria-current'), 'page');
});

test('guide alias is supported and invalid panels are rejected', t => {
  const { api, q } = setup(t);
  assert.equal(api.open('invalid-panel'), false);
  assert.equal(q('#aether-hub').open, false);
  assert.equal(api.open('guide'), true);
  assert.ok(q('.hub-guide-card'));
});

test('all seven panels have working tab navigation', t => {
  const { api, click, q } = setup(t); api.open('install');
  for (const panel of ['help', 'roadmap', 'hardware', 'lab', 'apps', 'community', 'install']) {
    click('[data-hub-tab="' + panel + '"]');
    assert.equal(q('[data-hub-tab="' + panel + '"]').getAttribute('aria-current'), 'page');
    assert.ok(q('#hub-content').textContent.trim().length > 100);
  }
});

test('close restores overflow and the original trigger focus', t => {
  const { q, click, d } = setup(t); d.body.style.overflow = 'auto'; q('#external').focus(); click('#external');
  click('[data-hub-close]');
  assert.equal(q('#aether-hub').open, false);
  assert.equal(d.body.style.overflow, 'auto');
  assert.equal(d.activeElement, q('#external'));
});

test('Escape closes the resource modal', t => {
  const { api, q, w } = setup(t); api.open('help');
  q('#aether-hub').dispatchEvent(new w.KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
  assert.equal(q('#aether-hub').open, false);
});

test('home search opens the matching local guides without a request', t => {
  const { q, input, w, network } = setup(t); input('#hub-home-query', 'batteria');
  q('#hub-home-search').dispatchEvent(new w.Event('submit', { bubbles: true, cancelable: true }));
  assert.equal(q('#hub-help-query').value, 'batteria');
  assert.ok(q('[data-hub-article="power"]'));
  assert.equal(network.length, 0);
});

test('help search filters actual entries and exposes the empty state', t => {
  const { api, qa, q, input } = setup(t); api.open('help');
  const total = qa('.hub-doc-result').length; assert.ok(total >= 12);
  input('#hub-help-query', 'sha256');
  assert.ok(qa('.hub-doc-result').length < total);
  assert.ok(q('[data-hub-article="checksum"]'));
  input('#hub-help-query', 'no-such-guide-zxq987'); assert.ok(q('.hub-empty'));
});

test('help category filters compose with the current query', t => {
  const { api, click, qa, input } = setup(t); api.open('help');
  const total = qa('.hub-doc-result').length;
  click('[data-hub-filter="apps"]');
  assert.ok(qa('.hub-doc-result').length > 0 && qa('.hub-doc-result').length < total);
  input('#hub-help-query', 'nas'); assert.equal(qa('.hub-doc-result').length, 1);
});

test('guide articles include source links and support returning to results', t => {
  const { api, click, q, qa } = setup(t); api.open('help'); click('[data-hub-article="checksum"]');
  assert.ok(q('.hub-article'));
  assert.ok(qa('.hub-article a[href^="https://"]').length > 0);
  click('.hub-back'); assert.ok(q('#hub-help-query'));
});

test('user search markup never becomes active DOM', t => {
  const { api, q, input } = setup(t); api.open('help'); input('#hub-help-query', '<img src=x onerror=alert(1)>');
  assert.equal(q('#hub-content img'), null); assert.equal(q('#hub-content script'), null);
});

test('language changes preserve search and translate dialog controls', t => {
  const { api, q, input } = setup(t); api.open('help'); input('#hub-help-query', 'battery'); api.setLanguage('en');
  assert.equal(q('#hub-help-query').value, 'battery');
  assert.match(q('[data-hub-close]').getAttribute('aria-label'), /Close/);
  assert.equal(q('#hub-dialog-title').textContent, 'Resource center');
});

test('installation guide has four steps and a session-only read checklist', t => {
  const { api, qa, q, w, network } = setup(t); api.open('install');
  assert.equal(qa('[data-hub-step]').length, 4);
  q('#hub-step-read').checked = true; q('#hub-step-read').dispatchEvent(new w.Event('change'));
  assert.match(q('.hub-guide-progress').textContent, /1\/4/);
  assert.equal(w.localStorage.length, 0); assert.equal(network.length, 0);
});

test('Windows guide displays the PowerShell SHA-256 command', t => {
  const { api, click, q } = setup(t); api.open('install'); click('[data-hub-host="windows"]');
  assert.match(q('.hub-code textarea').value, /Get-FileHash/);
});

test('Linux guide displays the sha256sum command', t => {
  const { api, click, q } = setup(t); api.open('install'); click('[data-hub-host="linux"]');
  assert.match(q('.hub-code textarea').value, /sha256sum/);
});

test('Intel Mac guide displays the shasum command', t => {
  const { api, click, q } = setup(t); api.open('install'); click('[data-hub-host="mac"]'); click('[data-hub-mac="intel"]');
  assert.match(q('.hub-code textarea').value, /shasum -a 256/);
});

test('Apple Silicon shows the architecture boundary instead of install steps', t => {
  const { api, click, q } = setup(t); api.open('install'); click('[data-hub-host="mac"]'); click('[data-hub-mac="apple"]');
  assert.equal(q('.hub-guide-card'), null);
  assert.match(q('#hub-content').textContent, /x86-64/);
  assert.match(q('#hub-content').textContent, /non pubblicizza una build ARM/);
});

test('Live USB choice adapts preparation instructions', t => {
  const { api, click, q } = setup(t); api.open('install'); click('[data-hub-mode="live"]'); click('[data-hub-step="1"]');
  assert.equal(q('[data-hub-mode="live"]').getAttribute('aria-pressed'), 'true');
  assert.match(q('.hub-guide-card').textContent, /USB|Rufus/);
});

test('roadmap filters preserve distinct implemented and planned statuses', t => {
  const { api, click, qa } = setup(t); api.open('roadmap');
  const total = qa('.hub-roadmap details').length;
  assert.ok(total > 0);
  click('[data-hub-filter="planned"]');
  assert.ok(qa('.hub-roadmap details').length > 0 && qa('.hub-roadmap details').length < total);
  assert.equal(qa('.hub-roadmap .hub-badge--implemented').length, 0);
  click('[data-hub-filter="all"]'); assert.equal(qa('.hub-roadmap details').length, total);
});

test('hardware evidence keeps historical RC3 qualifications explicit', t => {
  const { api, click, qa, q } = setup(t); api.open('hardware');
  const total = qa('.hub-hardware-table tbody tr').length;
  click('[data-hub-filter="verified"]');
  assert.ok(qa('.hub-hardware-table tbody tr').length < total);
  assert.match(q('.hub-hardware-table tbody').textContent, /RC3/);
  assert.ok(q('.hub-hardware-table caption'));
});

test('unknown hardware is not treated as either compatible or incompatible', t => {
  const { api, q, input } = setup(t); api.open('hardware'); input('#hub-hardware-query', 'unpublished-device-zxq987');
  assert.match(q('.hub-hardware-table tbody').textContent, /non significa compatibilità né incompatibilità/);
});

test('app catalog search distinguishes the planned AURALITH port', t => {
  const { api, input, qa, q } = setup(t); api.open('apps');
  const total = qa('.hub-app').length; assert.ok(total >= 12);
  input('#hub-app-query', 'auralith');
  assert.equal(qa('.hub-app').length, 1);
  assert.ok(q('.hub-app .hub-badge--planned'));
  assert.equal(q('.hub-app a[download]'), null);
});

test('lab command reflects chosen profile and duration without executing it', t => {
  const { api, input, q, network } = setup(t); api.open('lab');
  input('#hub-lab-profile', 'ultra', 'change'); input('#hub-lab-duration', '900', 'change');
  assert.match(q('.hub-code textarea').value, /benchmark --duration 900/);
  assert.match(q('.hub-code textarea').value, /aether-ultra-/);
  assert.equal(network.length, 0);
});

test('JSON report download leaves all measurement fields null', t => {
  const { api, click, downloads, network } = setup(t); api.open('lab'); click('#hub-download-json');
  const report = JSON.parse(downloads[0].parts.join(''));
  assert.equal(report.status, 'template-not-measured');
  assert.equal(report.measurements[0].mean_battery_discharge_w, null);
  assert.equal(report.measurements[0].idle_ram_mib, null);
  assert.equal(report.release.version, null);
  assert.equal(network.length, 0);
});

test('Markdown report is a blank template with measurement limitations', t => {
  const { api, click, downloads } = setup(t); api.open('lab'); click('#hub-download-markdown');
  const report = downloads[0].parts.join('');
  assert.match(report, /Nessuna misura è stata eseguita/);
  assert.match(report, /RAPL misura il package CPU/);
  assert.match(report, /\| 1 \| — \|/);
});

test('community draft encodes user text and never submits a report', t => {
  const { api, input, q, network } = setup(t); api.open('community');
  const title = '<img src=x onerror=alert(1)> & domanda'; input('#hub-issue-title', title); input('#hub-issue-body', 'Testo personale & dettagli.');
  const url = new URL(q('#hub-issue-open').href);
  assert.equal(url.origin, 'https://github.com'); assert.equal(url.pathname, '/VitoWolf/AetherOS/issues/new');
  assert.equal(url.searchParams.get('title'), title);
  assert.match(url.searchParams.get('body'), /Testo personale & dettagli/);
  assert.equal(q('#hub-content img'), null); assert.equal(network.length, 0);
});

test('external links are HTTPS with safe target attributes across panels', t => {
  const { api, qa } = setup(t);
  for (const panel of ['help', 'install', 'roadmap', 'hardware', 'lab', 'apps', 'community']) {
    api.open(panel);
    for (const anchor of qa('#hub-content a[href]')) {
      if (anchor.getAttribute('href').startsWith('#')) continue;
      assert.equal(new URL(anchor.href).protocol, 'https:');
      assert.equal(anchor.target, '_blank');
      assert.match(anchor.rel, /noopener/);
    }
  }
});
