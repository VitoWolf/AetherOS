'use strict';

// Reproducible, dependency-free release/download regression tests.
// Run: node --test test-releases.cjs
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const test = require('node:test');

const source = fs.readFileSync(path.join(__dirname, 'release.js'), 'utf8');
const ARCHIVE = 'https://github.com/VitoWolf/AetherOS/releases';

class Element {
  constructor(tag = 'span') {
    this.tagName = tag.toUpperCase();
    this.attributes = {};
    this.dataset = {};
    this.children = [];
    this._text = '';
    this.hidden = false;
    this.listeners = {};
    this.style = {
      pointerEvents: '',
      removeProperty(name) {
        if (name === 'pointer-events') this.pointerEvents = '';
      }
    };
    this.classList = {
      add: value => this.attributes.class = (this.attributes.class || '') + ' ' + value,
      remove: value => this.attributes.class = (this.attributes.class || '').replace(value, '')
    };
  }
  get textContent() { return this._text + this.children.map(child => child.textContent).join(''); }
  set textContent(value) { this._text = String(value); this.children = []; }
  set innerHTML(_) { throw new Error('Untrusted HTML must never be rendered'); }
  querySelector(selector) {
    if (selector !== '[data-release-label]') throw new Error('Unexpected selector: ' + selector);
    for (const child of this.children) {
      if (child.getAttribute('data-release-label') !== null) return child;
      const nested = child.querySelector(selector);
      if (nested) return nested;
    }
    return null;
  }
  setAttribute(name, value) { this.attributes[name] = String(value); }
  getAttribute(name) { return this.attributes[name] ?? null; }
  removeAttribute(name) { delete this.attributes[name]; }
  set href(value) { this.attributes.href = value; }
  get href() { return this.attributes.href; }
  addEventListener(name, listener) { (this.listeners[name] ??= []).push(listener); }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this._text = ''; this.children = children; }
}

function asset(name = 'Aether-OS-1.0-amd64.iso', extra = {}) {
  return {
    name, state: 'uploaded', size: 1610612736,
    browser_download_url: ARCHIVE + '/download/v1.0/' + encodeURIComponent(name),
    ...extra
  };
}

function release(tag = 'v1.0', extra = {}) {
  return {
    tag_name: tag, name: tag, draft: false, prerelease: false,
    published_at: '2026-12-15T10:00:00Z',
    html_url: ARCHIVE + '/tag/' + encodeURIComponent(tag),
    assets: [asset()],
    ...extra
  };
}

function response(data, status = 200, headers = {}) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: { get(name) { return headers[name] ?? null; } },
    json: async () => data
  };
}

function harness(queue) {
  const ids = {};
  const tags = {
    download: 'section', 'download-iso': 'a', 'download-status': 'p',
    'release-version': 'span', 'release-size': 'span', 'release-date': 'time',
    'release-notes': 'a', 'release-list': 'div', 'release-refresh': 'button',
    'hero-download': 'a', 'release-more': 'button'
  };
  for (const [id, tag] of Object.entries(tags)) ids[id] = new Element(tag);
  ids['hero-download'].href = '#download';
  let calls = 0;
  const context = {
    window: {},
    document: {
      documentElement: { lang: 'it' },
      getElementById(id) { return ids[id] || null; },
      createElement(tag) { return new Element(tag); }
    },
    URL, Intl, Date, AbortController, setTimeout, clearTimeout,
    fetch(url, options) {
      calls++;
      assert.equal(url, 'https://api.github.com/repos/VitoWolf/AetherOS/releases?per_page=20');
      assert.equal(options.credentials, 'omit');
      assert.equal(options.cache, 'no-store');
      assert.equal(options.referrerPolicy, 'no-referrer');
      const next = queue.shift();
      if (next instanceof Error) throw next;
      if (typeof next === 'function') return next(url, options);
      return Promise.resolve(next && next.response ? next.response : response(next));
    }
  };
  vm.runInNewContext(source, context, { filename: 'release.js' });
  return { api: context.window.AetherReleases, ids, calls: () => calls };
}

function assertArchiveLink(instance, language = 'it') {
  const link = instance.ids['release-notes'];
  assert.equal(link.hidden, false);
  assert.equal(link.href, ARCHIVE);
  assert.equal(link.textContent, language === 'en' ? 'All releases' : 'Tutte le release');
  assert.equal(link.getAttribute('aria-label'), language === 'en' ? 'All releases on GitHub' : 'Tutte le release su GitHub');
}

test('empty catalogue keeps an accessible archive link and no invented ISO', async () => {
  const x = harness([[]]);
  const loading = x.api.init('it');
  assertArchiveLink(x);
  await loading;
  assert.equal(x.ids['download-iso'].getAttribute('aria-disabled'), 'true');
  assert.equal(x.ids['download-iso'].href, undefined);
  assert.equal(x.ids['release-version'].textContent, 'In sviluppo');
  assert.equal(x.ids['hero-download'].href, '#download');
  assert.match(x.ids['download-status'].textContent, /prima ISO pubblica/);
  assertArchiveLink(x);
  x.api.setLanguage('en');
  assertArchiveLink(x, 'en');
});

test('stable ISO is intentionally preferred over a newer preview', async () => {
  const x = harness([[
    release('v2.0-rc.1', { prerelease: true, published_at: '2026-12-15T11:00:00Z', assets: [asset('Aether-OS-2.0-rc.1-amd64.iso')] }),
    release()
  ]]);
  await x.api.init('en');
  assert.equal(x.ids['release-version'].textContent, '1.0');
  assert.match(x.ids['download-iso'].href, /1\.0-amd64\.iso$/);
  assert.equal(x.ids['download-iso'].getAttribute('aria-disabled'), null);
  assert.equal(x.ids['release-size'].textContent, '1.5 GiB');
  assert.equal(x.ids['release-notes'].href, ARCHIVE + '/tag/v1.0');
  assert.equal(x.ids['release-notes'].textContent, 'Release notes');
  assert.match(x.ids['release-notes'].getAttribute('aria-label'), /Read release notes for v1.0/);
});

test('preview is selected when stable has no ISO, even if not flagged prerelease', async () => {
  const x = harness([[
    release('v2.0-rc.1', { assets: [asset('Aether-OS-2.0-rc.1-x86_64.iso')] }),
    release('v1.0', { assets: [] })
  ]]);
  await x.api.init();
  assert.equal(x.ids['release-version'].textContent, '2.0-rc.1');
  assert.match(x.ids['download-status'].textContent, /Anteprima/);
});

const rejectedAssets = [
  ['not uploaded', asset('Aether-amd64.iso', { state: 'new' })],
  ['empty asset', asset('Aether-amd64.iso', { size: 0 })],
  ['wrong architecture', asset('Aether-arm64.iso')],
  ['foreign host', asset('Aether-amd64.iso', { browser_download_url: 'https://evil.example/VitoWolf/AetherOS/releases/download/v1/Aether-amd64.iso' })],
  ['foreign repository', asset('Aether-amd64.iso', { browser_download_url: 'https://github.com/Other/AetherOS/releases/download/v1/Aether-amd64.iso' })],
  ['URL filename mismatch', asset('Aether-amd64.iso', { browser_download_url: ARCHIVE + '/download/v1/Aether-amd64.exe' })],
  ['javascript scheme', asset('Aether-amd64.iso', { browser_download_url: 'javascript:alert(1)' })],
  ['URL credentials', asset('Aether-amd64.iso', { browser_download_url: 'https://user@github.com/VitoWolf/AetherOS/releases/download/v1/Aether-amd64.iso' })],
  ['URL query', asset('Aether-amd64.iso', { browser_download_url: ARCHIVE + '/download/v1/Aether-amd64.iso?redirect=https://evil.example' })],
  ['encoded traversal', asset('Aether-amd64.iso', { browser_download_url: ARCHIVE + '/download/%2e%2e%2fother/Aether-amd64.iso' })],
  ['encoded backslash', asset('Aether-amd64.iso', { browser_download_url: ARCHIVE + '/download/%5cother/Aether-amd64.iso' })],
  ['encoded control', asset('Aether-amd64.iso', { browser_download_url: ARCHIVE + '/download/v1%00/Aether-amd64.iso' })],
  ['encoded empty segment', asset('Aether-amd64.iso', { browser_download_url: ARCHIVE + '/download/v1%2f%2fother/Aether-amd64.iso' })],
  ['malformed encoding', asset('Aether-amd64.iso', { browser_download_url: ARCHIVE + '/download/%ZZ/Aether-amd64.iso' })],
  ['raw whitespace', asset('Aether-amd64.iso', { browser_download_url: ARCHIVE + '/download/v1/\nAether-amd64.iso' })],
  ['filename with slash', asset('../Aether-amd64.iso')]
];
for (const [reason, invalid] of rejectedAssets) {
  test('rejects ' + reason, async () => {
    const x = harness([[release('v1', { assets: [invalid] })]]);
    await x.api.init();
    assert.equal(x.ids['download-iso'].href, undefined);
    assertArchiveLink(x);
  });
}

for (const size of ['1610612736', -1, 0.5, NaN, Infinity, Number.MAX_SAFE_INTEGER + 1]) {
  test('rejects invalid numeric asset size: ' + String(size), async () => {
    const x = harness([[release('v1', { assets: [asset('Aether-amd64.iso', { size })] })]]);
    await x.api.init();
    assert.equal(x.ids['download-iso'].href, undefined);
  });
}

for (const published_at of [null, 20261215, 'garbage', '2026-99-15T10:00:00Z', '2026-02-31T10:00:00Z', '2026-12-15T25:00:00Z', '0']) {
  test('rejects malformed publication date: ' + String(published_at), async () => {
    const x = harness([[release('v1', { published_at })]]);
    await x.api.init();
    assert.equal(x.ids['download-iso'].href, undefined);
    assert.equal(x.ids['release-list'].children.filter(child => child.tagName === 'ARTICLE').length, 0);
    assertArchiveLink(x);
  });
}

test('draft releases never appear', async () => {
  const x = harness([[release('v1', { draft: true })]]);
  await x.api.init();
  assert.equal(x.ids['release-list'].children.filter(child => child.tagName === 'ARTICLE').length, 0);
  assert.equal(x.ids['download-iso'].href, undefined);
});

test('remote markup is rendered as text and unbroken titles can wrap', async () => {
  const name = '<img src=x onerror=alert(1)>';
  const x = harness([[release('v1', { name })]]);
  await x.api.init();
  const title = x.ids['release-list'].children[0].children[1];
  assert.equal(title.textContent, name);
  assert.equal(title.style.overflowWrap, 'anywhere');
  const longName = 'Aether-' + 'a'.repeat(500) + '-amd64.iso';
  const y = harness([[release('v1', { name: 'R'.repeat(500), assets: [asset(longName)] })]]);
  await y.api.init();
  const item = y.ids['release-list'].children[0];
  assert.equal(item.style.minWidth, '0');
  assert.equal(item.children[1].textContent.length, 160);
  assert.equal(item.children[1].style.overflowWrap, 'anywhere');
  assert.equal(item.children[2].title, longName);
  assert.ok(item.children[2].textContent.length < 50);
});

test('language changes use current data without fetching or losing accessible labels', async () => {
  const x = harness([[release()]]);
  await x.api.init();
  x.api.setLanguage('en');
  assert.equal(x.calls(), 1);
  assert.equal(x.ids['download-iso'].textContent, 'Download ISO');
  assert.match(x.ids['download-iso'].getAttribute('aria-label'), /^Download the Aether OS ISO/);
  const links = x.ids['release-list'].children[0].children.filter(child => child.tagName === 'A');
  for (const link of links) {
    assert.doesNotMatch(link.textContent, /[↗↓]/);
    assert.ok(link.getAttribute('aria-label'));
  }
});

test('decorative icons survive dynamic label updates', async () => {
  const x = harness([[]]);
  const icon = new Element('svg');
  const span = new Element('span');
  span.setAttribute('data-release-label', '');
  x.ids['download-iso'].append(icon, span);
  await x.api.init();
  assert.equal(x.ids['download-iso'].children[0], icon);
  assert.equal(span.textContent, 'ISO in arrivo');
});

test('a failed refresh clears stale download data and leaves the archive accessible', async () => {
  const x = harness([[release()], new Error('offline'), []]);
  await x.api.init('en');
  await x.api.refresh();
  assert.equal(x.ids['download-iso'].href, undefined);
  assert.match(x.ids['download-status'].textContent, /cannot verify/);
  assertArchiveLink(x, 'en');
  await x.api.refresh();
  assert.equal(x.calls(), 3);
  assert.match(x.ids['download-status'].textContent, /first public ISO/);
});

test('rate-limit response has localized retry information and an archive link', async () => {
  const x = harness([{ response: response(null, 403, {
    'x-ratelimit-remaining': '0',
    'x-ratelimit-reset': String(Math.floor(Date.now() / 1000) + 3600)
  }) }]);
  await x.api.init('en');
  assert.match(x.ids['download-status'].textContent, /limited requests/);
  assert.match(x.ids['download-status'].textContent, /Try again after/);
  assertArchiveLink(x, 'en');
});

test('403 without rate-limit evidence uses the generic unavailable message', async () => {
  const x = harness([{ response: response(null, 403) }]);
  await x.api.init('en');
  assert.match(x.ids['download-status'].textContent, /cannot verify/);
  assert.doesNotMatch(x.ids['download-status'].textContent, /limited requests/);
  assertArchiveLink(x, 'en');
});

test('malformed retry headers cannot crash the fallback rendering', async () => {
  const x = harness([{ response: response(null, 429, {
    'retry-after': 'Infinity', 'x-ratelimit-reset': '1e100'
  }) }]);
  await x.api.init('en');
  assert.match(x.ids['download-status'].textContent, /limited requests/);
  assertArchiveLink(x, 'en');
});

test('init and refresh deduplicate requests and event listeners', async () => {
  const x = harness([[release()]]);
  const initial = x.api.init('it');
  const same = x.api.refresh();
  assert.equal(initial, same);
  await initial;
  await x.api.init('en');
  assert.equal(x.calls(), 1);
  assert.equal(x.ids['release-refresh'].listeners.click.length, 1);
});

test('null and non-array catalogue responses degrade safely', async () => {
  const x = harness([null]);
  await x.api.init();
  assert.equal(x.ids['download-iso'].href, undefined);
  assert.equal(x.ids.download.dataset.releaseState, 'error');
  assertArchiveLink(x);
});


test('channel filters never alter the recommended ISO and show an explicit empty state', async () => {
  const x = harness([[release('v1.0'), release('v2.0-beta', {prerelease:true, name:'Preview Two'})]]);
  await x.api.init('en');
  const recommended=x.ids['download-iso'].href;
  x.api.setChannel('preview');
  assert.equal(x.ids['release-list'].children.length,1);
  assert.match(x.ids['release-list'].textContent,/Preview Two/);
  assert.equal(x.ids['download-iso'].href,recommended);
  x.api.setChannel('stable');
  assert.doesNotMatch(x.ids['release-list'].textContent,/Preview Two/);
  x.api.setChannel('invalid');
  assert.equal(x.ids['release-list'].children.length,2);
  const empty=harness([[release()]]);await empty.api.init('it');empty.api.setChannel('preview');
  assert.match(empty.ids['release-list'].textContent,/Nessuna release/);
});

test('browse more reveals real releases once and keeps the selected channel', async () => {
  const x=harness([[0,1,2,3,4,5,6].map(i=>release('v1.'+i))]);await x.api.init('it');
  assert.equal(x.ids['release-list'].children.length,3);assert.equal(x.ids['release-more'].hidden,false);
  x.ids['release-more'].listeners.click[0]();assert.equal(x.ids['release-list'].children.length,6);
  x.ids['release-more'].listeners.click[0]();assert.equal(x.ids['release-list'].children.length,7);assert.equal(x.ids['release-more'].hidden,true);
  x.api.setChannel('stable');assert.equal(x.ids['release-list'].children.length,3);
});

test('inline release notes preserve line breaks but never parse remote HTML', async () => {
  const payload='<script>alert(1)</script>\n## Change\nA & B';
  const x=harness([[release('v1.0',{body:payload})]]);await x.api.init('en');
  const details=x.ids['release-list'].children[0].children.find(node=>node.tagName==='DETAILS');
  assert.ok(details);assert.equal(details.children[1].textContent,payload);
  const y=harness([[release('v1.0',{body:'x'.repeat(14000)})]]);await y.api.init('it');
  assert.equal(y.ids['release-list'].children[0].children.find(node=>node.tagName==='DETAILS').children[1].textContent.length,12000);
});
