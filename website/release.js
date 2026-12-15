/* Aether OS · public release catalogue.
 * Inline this file in index.html: Cloudflare currently publishes index.html only.
 * Call AetherReleases.init('it'|'en'), then setLanguage() when the site language changes.
 * A [data-release-label] child preserves decorative icons in dynamic link/button labels.
 * No storage, credentials, background polling, or untrusted HTML rendering.
 */
(function () {
  'use strict';

  const ENDPOINT = 'https://api.github.com/repos/VitoWolf/AetherOS/releases?per_page=20';
  const ARCHIVE = 'https://github.com/VitoWolf/AetherOS/releases';
  const PREFIX = '/VitoWolf/AetherOS/releases/';
  const TIMEOUT = 10000;
  const MAX_VISIBLE = 3;
  let language = 'it';
  let initialized = false;
  let phase = 'idle';
  let releases = [];
  let failure = '';
  let retryAt = 0;
  let inFlight = null;
  let channel = 'all';
  let visibleLimit = MAX_VISIBLE;

  const byId = id => document.getElementById(id);
  const translate = (it, en) => language === 'en' ? en : it;
  const locale = () => language === 'en' ? 'en-GB' : 'it-IT';
  const cleanText = (value, limit = 160) => typeof value === 'string'
    ? value.replace(/[\u0000-\u001f\u007f]/g, '').slice(0, limit) : '';

  function safeUrl(value, kind) {
    if (typeof value !== 'string' || value.length > 2048 || /[\\\u0000-\u0020\u007f]/.test(value)) return null;
    try {
      const url = new URL(value);
      if (url.protocol !== 'https:' || url.hostname !== 'github.com' || url.port ||
          url.username || url.password || url.search || url.hash) return null;
      const expected = PREFIX + (kind === 'asset' ? 'download/' : 'tag/');
      if (!url.pathname.toLowerCase().startsWith(expected.toLowerCase())) return null;
      const rest = url.pathname.slice(expected.length);
      const decoded = decodeURIComponent(rest);
      if (!rest || /[\\\u0000-\u001f\u007f]/.test(decoded)) return null;
      if (kind === 'asset' && !/^[^/]+\/[^/]+$/.test(rest)) return null;
      if (decoded.split('/').some(part => !part || part === '.' || part === '..')) return null;
      return url.href;
    } catch (_) {
      return null;
    }
  }

  function assetFrom(raw) {
    if (!raw || typeof raw !== 'object' || raw.state !== 'uploaded' ||
        !Number.isSafeInteger(raw.size) || raw.size <= 0 || typeof raw.name !== 'string') return null;
    const url = safeUrl(raw.browser_download_url, 'asset');
    if (!url) return null;
    const name = raw.name;
    if (!name || /[\/\\\u0000-\u001f\u007f]/.test(name)) return null;
    try {
      if (decodeURIComponent(new URL(url).pathname.split('/').pop()) !== name) return null;
    } catch (_) {
      return null;
    }
    return { name, url, size: raw.size };
  }

  function releaseFrom(raw) {
    if (!raw || typeof raw !== 'object' || raw.draft === true) return null;
    const url = safeUrl(raw.html_url, 'release');
    if (typeof raw.published_at !== 'string' ||
        !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?Z$/.test(raw.published_at)) return null;
    const published = Date.parse(raw.published_at);
    if (!url || !Number.isFinite(published) || published <= 0 ||
        typeof raw.tag_name !== 'string' || !raw.tag_name) return null;
    if (new Date(published).toISOString().slice(0, 19) !== raw.published_at.slice(0, 19)) return null;
    const tag = cleanText(raw.tag_name);
    const name = cleanText(raw.name) || tag;
    const candidate = raw.prerelease === true ||
      /(?:^|[^a-z0-9])(?:alpha|beta|preview|nightly|canary|dev|rc)(?=$|[^a-z]|\d)/i.test(tag + ' ' + name) ||
      /release[ -]?candidate/i.test(name);
    const assets = (Array.isArray(raw.assets) ? raw.assets : []).map(assetFrom).filter(Boolean);
    const body = typeof raw.body === 'string'
      ? raw.body.replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/g, '').slice(0, 12000) : '';
    return { tag, name, url, published, candidate, assets, body };
  }

  function isoFrom(release) {
    return release.assets.find(asset => /\.iso$/i.test(asset.name) &&
      /(?:^|[^a-z0-9])(?:amd64|x86[-_]?64)(?:$|[^a-z0-9])/i.test(asset.name)) || null;
  }

  function selectedISO() {
    const ordered = releases.slice().sort((a, b) =>
      Number(a.candidate) - Number(b.candidate) || b.published - a.published);
    for (const release of ordered) {
      const asset = isoFrom(release);
      if (asset) return { release, asset };
    }
    return null;
  }

  function sizeLabel(bytes) {
    if (!Number.isFinite(bytes) || bytes <= 0) return '—';
    const unit = bytes >= 1073741824 ? 'GiB' : bytes >= 1048576 ? 'MiB' : 'KiB';
    const divisor = unit === 'GiB' ? 1073741824 : unit === 'MiB' ? 1048576 : 1024;
    return new Intl.NumberFormat(locale(), { maximumFractionDigits: unit === 'GiB' ? 2 : 1 })
      .format(bytes / divisor) + ' ' + unit;
  }

  function dateLabel(timestamp) {
    return new Intl.DateTimeFormat(locale(), {
      day: 'numeric', month: 'short', year: 'numeric'
    }).format(new Date(timestamp));
  }

  function label(element, text) {
    if (!element) return;
    const target = element.querySelector('[data-release-label]') || element;
    target.textContent = text;
  }

  function text(id, value) {
    const element = byId(id);
    if (element) element.textContent = value;
  }

  function create(tag, content, className) {
    const element = document.createElement(tag);
    if (content !== undefined && content !== null) element.textContent = content;
    if (className) element.className = className;
    return element;
  }

  function disableDownload(message) {
    const link = byId('download-iso');
    if (!link) return;
    link.removeAttribute('href');
    link.removeAttribute('download');
    link.setAttribute('aria-disabled', 'true');
    link.setAttribute('tabindex', '-1');
    link.classList.add('is-disabled');
    link.style.pointerEvents = 'none';
    link.title = '';
    link.setAttribute('aria-label', message);
    label(link, message);
  }

  function enableDownload(selection) {
    const link = byId('download-iso');
    if (!link) return;
    link.href = selection.asset.url;
    link.removeAttribute('aria-disabled');
    link.removeAttribute('tabindex');
    link.removeAttribute('download');
    link.classList.remove('is-disabled');
    link.style.removeProperty('pointer-events');
    link.title = selection.asset.name + ' · ' + sizeLabel(selection.asset.size);
    link.setAttribute('aria-label', translate('Scarica la ISO di Aether OS ', 'Download the Aether OS ISO ') +
      selection.release.tag + ' · ' + sizeLabel(selection.asset.size));
    label(link, translate('Scarica ISO', 'Download ISO'));
  }

  function errorMessage() {
    if (failure === 'rate-limit') {
      let message = translate(
        'GitHub ha temporaneamente limitato le richieste. Consulta l’archivio ufficiale o riprova più tardi.',
        'GitHub has temporarily limited requests. Visit the official archive or try again later.'
      );
      if (retryAt > Date.now()) {
        const time = new Intl.DateTimeFormat(locale(), { hour: '2-digit', minute: '2-digit' })
          .format(new Date(retryAt));
        message += translate(' Prossimo tentativo dalle ', ' Try again after ') + time + '.';
      }
      return message;
    }
    if (failure === 'timeout') return translate(
      'GitHub non ha risposto in tempo. Riprova o consulta l’archivio ufficiale.',
      'GitHub did not respond in time. Try again or visit the official archive.'
    );
    return translate(
      'Non riusciamo a verificare le release in questo momento. Riprova o consulta l’archivio ufficiale.',
      'We cannot verify releases right now. Try again or visit the official archive.'
    );
  }

  function renderList() {
    const container = byId('release-list');
    if (!container) return;
    container.replaceChildren();
    const more = byId('release-more');
    if (more) more.hidden = true;
    if (document.querySelectorAll) document.querySelectorAll('[data-release-channel]').forEach(button => {
      button.setAttribute('aria-pressed', String(button.dataset.releaseChannel === channel));
    });
    if (phase !== 'ready') return;
    const filtered = releases.filter(release => channel === 'all' || (channel === 'preview' ? release.candidate : !release.candidate));
    if (!filtered.length) {
      container.append(create('p', !releases.length
        ? translate('Le release pubblicate appariranno qui, con ISO, checksum e note.', 'Published releases will appear here with ISO files, checksums and notes.')
        : translate('Nessuna release pubblicata in questo canale.', 'No published releases in this channel.'), 'release-list-empty'));
      return;
    }
    if (more) {
      more.hidden = filtered.length <= visibleLimit;
      label(more, translate('Mostra altre release', 'Show more releases'));
    }
    filtered.slice(0, visibleLimit).forEach(release => {
      const item = create('article', null, 'release-item');
      item.style.minWidth = '0';
      const top = create('div', null, 'release-item__top');
      top.append(create('span', release.candidate ? translate('Anteprima', 'Preview') : 'Release',
        'release-badge' + (release.candidate ? ' release-badge--preview' : '')));
      const date = create('time', dateLabel(release.published), 'release-item__date');
      date.dateTime = new Date(release.published).toISOString();
      top.append(date);
      const title = create('h3', release.name, 'release-item__title');
      title.style.overflowWrap = 'anywhere';
      item.append(top, title);
      const iso = isoFrom(release);
      if (iso) {
        const asset = create('a', 'ISO x86-64 · ' + sizeLabel(iso.size), 'release-asset');
        asset.href = iso.url;
        asset.title = iso.name;
        asset.setAttribute('aria-label', translate('Scarica ISO x86-64, release ', 'Download x86-64 ISO, release ') +
          release.tag + ' · ' + sizeLabel(iso.size));
        item.append(asset);
        const checksum = release.assets.find(asset =>
          asset.name.toLowerCase() === (iso.name + '.sha256').toLowerCase()) ||
          release.assets.find(asset => /sha256|checksums?/i.test(asset.name));
        if (checksum) {
          const checksumLink = create('a', 'Checksum', 'release-item__link');
          checksumLink.href = checksum.url;
          checksumLink.title = checksum.name;
          checksumLink.setAttribute('aria-label', translate('Scarica il checksum della release ', 'Download the checksum for release ') + release.tag);
          item.append(checksumLink);
        }
      } else {
        item.append(create('p', translate('ISO x86-64 non inclusa.', 'No x86-64 ISO included.'),
          'release-item__meta'));
      }
      const notes = create('a', translate('Note di rilascio', 'Release notes'), 'release-item__link');
      notes.href = release.url;
      notes.setAttribute('aria-label', translate('Leggi le note di rilascio di ', 'Read release notes for ') + release.tag);
      item.append(notes);
      if (release.body.trim()) {
        const details = create('details', null, 'release-inline-notes');
        const summary = create('summary', translate('Leggi qui il changelog', 'Read the changelog here'));
        const body = create('p', release.body);
        details.append(summary, body);
        item.append(details);
      }
      container.append(item);
    });
  }

  function setChannel(value) {
    channel = ['all', 'stable', 'preview'].includes(value) ? value : 'all';
    visibleLimit = MAX_VISIBLE;
    renderList();
  }

  function render() {
    const host = byId('download');
    if (host) host.dataset.releaseState = phase;
    const status = byId('download-status');
    if (status) {
      status.setAttribute('role', 'status');
      status.setAttribute('aria-live', 'polite');
      status.setAttribute('aria-atomic', 'true');
    }
    const refresh = byId('release-refresh');
    if (refresh) {
      refresh.disabled = phase === 'loading';
      refresh.setAttribute('aria-busy', String(phase === 'loading'));
      refresh.setAttribute('aria-label', translate('Aggiorna le release', 'Refresh releases'));
      label(refresh, phase === 'loading' ? translate('Verifica…', 'Checking…') : translate('Aggiorna', 'Refresh'));
    }
    const notes = byId('release-notes');
    if (notes) {
      notes.hidden = false;
      notes.href = ARCHIVE;
      notes.setAttribute('aria-label', translate('Tutte le release su GitHub', 'All releases on GitHub'));
      label(notes, translate('Tutte le release', 'All releases'));
    }
    text('release-version', '—');
    text('release-size', '—');
    text('release-date', '—');
    const dateNode = byId('release-date');
    if (dateNode) dateNode.removeAttribute('datetime');

    if (phase === 'idle' || phase === 'loading') {
      disableDownload(translate('Verifica ISO…', 'Checking ISO…'));
      text('download-status', translate('Verifica delle release ufficiali in corso…', 'Checking official releases…'));
    } else if (phase === 'error') {
      disableDownload(translate('Download da verificare', 'Download unverified'));
      text('download-status', errorMessage());
    } else {
      const selected = selectedISO();
      if (selected) {
        const { release, asset } = selected;
        enableDownload(selected);
        text('release-version', release.tag.replace(/^v(?=\d)/, ''));
        const version = byId('release-version');
        if (version) version.style.overflowWrap = 'anywhere';
        text('release-size', sizeLabel(asset.size));
        text('release-date', dateLabel(release.published));
        if (dateNode && dateNode.tagName === 'TIME') {
          dateNode.setAttribute('datetime', new Date(release.published).toISOString());
        }
        if (notes) {
          notes.href = release.url;
          notes.setAttribute('aria-label', translate('Leggi le note di rilascio di ', 'Read release notes for ') + release.tag);
          label(notes, translate('Note di rilascio', 'Release notes'));
        }
        text('download-status', release.candidate
          ? translate('Anteprima di sviluppo · Leggi le note prima di provarla. Il pulsante scarica direttamente la ISO.',
            'Development preview · Read the notes before trying it. The button downloads the ISO directly.')
          : translate('ISO ufficiale disponibile. Il pulsante avvia il download diretto da GitHub.',
            'Official ISO available. The button starts a direct download from GitHub.'));
      } else {
        disableDownload(translate('ISO in arrivo', 'ISO coming soon'));
        text('release-version', translate('In sviluppo', 'In development'));
        text('download-status', !releases.length
          ? translate('La prima ISO pubblica non è ancora disponibile. Il download si attiverà qui quando verrà pubblicata.',
            'The first public ISO is not available yet. Download will become available here when it is published.')
          : translate('Le release pubbliche non includono ancora una ISO x86-64 scaricabile. Consulta le note per lo stato del progetto.',
            'Public releases do not yet include a downloadable x86-64 ISO. Check the notes for project status.'));
      }
    }
    renderList();
  }

  function retryTimestamp(response) {
    const seconds = Number(response.headers.get('retry-after'));
    if (Number.isFinite(seconds) && seconds > 0 && seconds <= 86400) return Date.now() + seconds * 1000;
    const reset = Number(response.headers.get('x-ratelimit-reset'));
    return Number.isFinite(reset) && reset > 0 && reset * 1000 <= Date.now() + 86400000 ? reset * 1000 : 0;
  }

  function refresh() {
    if (inFlight) return inFlight;
    phase = 'loading';
    releases = [];
    failure = '';
    retryAt = 0;
    render();
    inFlight = Promise.resolve().then(async function () {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), TIMEOUT);
      try {
        const response = await fetch(ENDPOINT, {
          headers: { Accept: 'application/vnd.github+json' },
          signal: controller.signal,
          credentials: 'omit',
          cache: 'no-store',
          referrerPolicy: 'no-referrer'
        });
        if (!response.ok) {
          if (response.status === 429 || (response.status === 403 &&
              (response.headers.get('x-ratelimit-remaining') === '0' || response.headers.get('retry-after')))) {
            failure = 'rate-limit';
            retryAt = retryTimestamp(response);
          }
          throw new Error('Release catalogue HTTP ' + response.status);
        }
        const data = await response.json();
        if (!Array.isArray(data)) throw new Error('Invalid release catalogue');
        releases = data.slice(0, 20).map(releaseFrom).filter(Boolean)
          .sort((a, b) => b.published - a.published);
        phase = 'ready';
      } catch (error) {
        phase = 'error';
        releases = [];
        if (!failure) failure = error && error.name === 'AbortError' ? 'timeout' : 'network';
      } finally {
        clearTimeout(timer);
        inFlight = null;
        render();
      }
    });
    return inFlight;
  }

  function setLanguage(value) {
    const requested = typeof value === 'object' && value !== null ? value.language || value.lang : value;
    language = requested === 'en' ? 'en' : 'it';
    render();
  }

  function init(value) {
    setLanguage(value || document.documentElement.lang);
    if (initialized) return inFlight || Promise.resolve();
    initialized = true;
    const refreshButton = byId('release-refresh');
    if (refreshButton) refreshButton.addEventListener('click', refresh);
    if (document.querySelectorAll) document.querySelectorAll('[data-release-channel]').forEach(button => {
      button.addEventListener('click', () => setChannel(button.dataset.releaseChannel));
    });
    const more = byId('release-more');
    if (more) more.addEventListener('click', () => { visibleLimit += MAX_VISIBLE; renderList(); });
    const downloadLink = byId('download-iso');
    if (downloadLink) downloadLink.addEventListener('click', event => {
      if (downloadLink.getAttribute('aria-disabled') === 'true') event.preventDefault();
    });
    return refresh();
  }

  window.AetherReleases = Object.freeze({ init, setLanguage, refresh, setChannel });
})();
