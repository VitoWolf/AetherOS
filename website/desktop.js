(function () {
  'use strict';
  var stage, win, body, bar, toast, initialized = false;
  var language = 'it', appearance = 'pearl', app = 'files', profile = 'balanced';
  var folder = 'home', file = null, view = 'grid', searchTerm = '';
  var userOpaque = false, reduced = false, offset = { x: 0, y: 0 };
  var drag = null, toastTimer = 0, clockTimer = 0, isVisible = true;
  var accents = { violet: '#775ce8', blue: '#3978c9', green: '#438b82', rose: '#b7588a' };
  var accent = 'violet';
  var apps = ['files', 'control', 'power', 'welcome', 'search', 'notes'];
  var windows = Object.create(null), activeApp = 'files', workspace = 0, layer = 20, compact = false;
  var overlayType = null, overlayReturnFocus = null, history = [], islandTimer = 0;
  var wallpaper = 'prism', wallpaperSource = null;
  var note = { title: '', text: '', updatedAt: null }, noteState = 'empty', noteSaveTimer = 0;
  var NOTE_KEY = 'aether-playground-note-v1';
  var folders = ['home', 'projects', 'documents', 'pictures', 'music', 'downloads'];
  var sampleFiles = {
    prism: { name: ['Prism.svg', 'Prism.svg'], kind: 'silk' },
    coast: { name: ['Orizzonte.svg', 'Horizon.svg'], kind: 'coast' },
    ideas: { name: ['Idee.txt', 'Ideas.txt'], kind: 'note' },
    project: { name: ['Il prossimo progetto.txt', 'The next project.txt'], kind: 'note' }
  };
  var folderFiles = { home: ['prism', 'coast', 'ideas'], projects: ['project'], documents: ['ideas'], pictures: ['prism', 'coast'], music: [], downloads: [] };
  function tr(it, en) { return language === 'en' ? en : it; }
  function systemReduced() { return matchMedia('(prefers-reduced-motion: reduce)').matches; }
  function forcedReduced() { return systemReduced() || document.documentElement.dataset.motion === 'off'; }
  function motionDescription() {
    if (systemReduced()) return tr('Attivo nelle preferenze del dispositivo.', 'Enabled in your device preferences.');
    if (document.documentElement.dataset.motion === 'off') return tr('Ridotto nelle preferenze del sito.', 'Reduced in the website preferences.');
    return tr('Transizioni più discrete nella demo.', 'Quieter transitions in the demo.');
  }
  function one(sel) { return stage.querySelector(sel); }
  function all(sel) { return Array.from(stage.querySelectorAll(sel)); }
  function escapeText(text) { return String(text).replace(/[&<>"']/g, function (c) { return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]; }); }
  function svg(name, cls) { return '<svg' + (cls ? ' class="' + cls + '"' : '') + ' aria-hidden="true" focusable="false"><use href="#desk-' + name + '"/></svg>'; }
  function nameOfApp(id) { return ({ files: 'File', control: 'Control', power: 'Power', welcome: tr('Benvenuto', 'Welcome'), search: tr('Ricerca', 'Search'), notes: tr('Appunti', 'Notes'), launcher: 'Launchpad' })[id]; }
  function nameOfFolder(id) { return ({ home: tr('Il mio spazio', 'My space'), projects: tr('Progetti', 'Projects'), documents: tr('Documenti', 'Documents'), pictures: tr('Immagini', 'Pictures'), music: tr('Musica', 'Music'), downloads: 'Download' })[id]; }
  function nameOfProfile(id) { return ({ eco: tr('Risparmio', 'Efficiency'), balanced: tr('Bilanciato', 'Balanced'), performance: tr('Prestazioni', 'Performance') })[id]; }
  function nameOfFile(id) { return sampleFiles[id].name[language === 'en' ? 1 : 0]; }
  function iconForFolder(id) { return ({ home: 'home', documents: 'document', pictures: 'image', music: 'music', downloads: 'download', projects: 'folder' })[id]; }
  function emit(name, detail) { stage.dispatchEvent(new CustomEvent(name, { bubbles: true, detail: detail })); }
  function appButton(id, label, cls) { return '<button type="button" class="' + (cls || 'desk-action') + '" data-demo-app="' + id + '">' + label + '</button>'; }

  function recentFile(id) {
    var item = sampleFiles[id], art = item.kind === 'note' ? svg('i-document') + '<span class="desk-note-lines"><i></i><i></i><i></i></span>' : '';
    return '<button class="desk-recent" type="button" data-desk-file="' + id + '"><span class="desk-recent-art desk-art-' + item.kind + '">' + art + '</span><span class="desk-file-item-label">' + escapeText(nameOfFile(id)) + '</span></button>';
  }
  function sidebar() {
    return '<aside class="desk-sidebar" aria-label="' + tr('Cartelle dimostrative', 'Demo folders') + '"><div class="desk-sidebar-caption">' + tr('Preferiti', 'Favourites') + '</div>' +
      ['home', 'documents', 'pictures', 'music', 'downloads'].map(function (id) {
        return '<button type="button" data-desk-folder="' + id + '"' + (folder === id ? ' aria-current="page"' : '') + '>' + svg('i-' + iconForFolder(id)) + nameOfFolder(id) + '</button>';
      }).join('') +
      '<div class="desk-sidebar-user"><span class="desk-avatar">A</span>' + tr('Il tuo spazio personale', 'Your personal space') + '</div></aside>';
  }
  function viewControls() {
    return '<div class="desk-view-switch" aria-label="' + tr('Visualizzazione dei file', 'File view') + '"><button type="button" data-desk-view="grid" aria-pressed="' + (view === 'grid') + '" aria-label="' + tr('Vista a icone', 'Grid view') + '">' + svg('i-grid') + '</button><button type="button" data-desk-view="list" aria-pressed="' + (view === 'list') + '" aria-label="' + tr('Vista a elenco', 'List view') + '">' + svg('i-list') + '</button></div>';
  }
  function folderTile(id, hue) {
    return '<button type="button" class="desk-file-item" data-desk-folder="' + id + '">' + svg('folder', 'desk-folder-icon ' + (hue || '')) + '<span class="desk-file-item-label">' + nameOfFolder(id) + '</span><span class="desk-file-item-meta">' + tr('Cartella', 'Folder') + '</span></button>';
  }
  function filesTemplate() {
    if (file) return filePreviewTemplate(file);
    var isHome = folder === 'home', items = folderFiles[folder] || [];
    var content = isHome
      ? '<div class="desk-file-grid" data-view="' + view + '">' +
        folderTile('projects') + folderTile('documents', 'desk-folder-lilac') + folderTile('pictures', 'desk-folder-mint') + folderTile('music', 'desk-folder-peach') + '</div>' +
        '<div class="desk-recents-label">' + tr('Uno sguardo recente', 'Recently opened') + '<span>' + tr('Anteprima', 'Preview') + '</span></div><div class="desk-recents">' + items.map(recentFile).join('') + '</div>'
      : items.length
        ? '<div class="desk-recents desk-folder-content' + (view === 'list' ? ' desk-folder-content-list' : '') + '">' + items.map(recentFile).join('') + '</div>'
        : '<div class="desk-empty">' + svg('i-' + iconForFolder(folder)) + '<strong>' + tr('Un nuovo spazio, tutto tuo.', 'A fresh space, all yours.') + '</strong><p>' + tr('Questa cartella dimostrativa è vuota.', 'This demo folder is empty.') + '</p></div>';
    return '<div class="desk-files-layout">' + sidebar() + '<div class="desk-files-main"><div class="desk-files-topline"><div class="desk-breadcrumb"><button type="button" data-desk-folder="home" aria-label="' + tr('Torna a Home', 'Back to Home') + '">' + svg('i-home') + '</button><span>Aether</span>' + svg('i-chevron') + '<span>' + (isHome ? 'Home' : nameOfFolder(folder)) + '</span></div>' + viewControls() + '</div>' +
      '<h3 class="desk-files-heading">' + (isHome ? tr('Spazio alle tue idee.', 'Room for your ideas.') : nameOfFolder(folder)) + '</h3><p class="desk-files-subtitle">' + (isHome ? tr('Tutto quello che conta. Al suo posto.', 'Everything that matters. In its place.') : tr('Uno spazio da esplorare, in anteprima.', 'A space to explore, in preview.')) + '</p>' + content +
      '<div class="desk-file-status"><span>' + (isHome ? tr('4 cartelle', '4 folders') : items.length + (items.length === 1 ? tr(' elemento', ' item') : tr(' elementi', ' items'))) + '</span><span>' + tr('File dimostrativi', 'Demo files') + '</span></div></div></div>';
  }
  function filePreviewTemplate(id) {
    var item = sampleFiles[id];
    var content = item.kind === 'note'
      ? '<div class="desk-preview-note"><p>' + (id === 'project'
        ? tr('Le idee migliori iniziano da un foglio vuoto.<br><br>Un progetto, uno schizzo, una nuova possibilità.<br>Il resto viene da te.', 'The best ideas begin with a blank page.<br><br>A project, a sketch, a new possibility.<br>You bring the rest.')
        : tr('Meno rumore. Più concentrazione.<br><br>Uno spazio semplice per raccogliere le tue idee,<br>e il tempo per trasformarle in qualcosa di tuo.', 'Less noise. More focus.<br><br>A simple space to collect your ideas,<br>and the time to make them your own.')) + '</p></div>'
      : '<div class="desk-preview-large desk-art-' + item.kind + '" role="img" aria-label="' + (item.kind === 'silk' ? tr('Illustrazione astratta Prism', 'Abstract Prism illustration') : tr('Illustrazione di un orizzonte sul mare', 'Illustrated sea horizon')) + '"></div>';
    return '<div class="desk-file-preview"><button type="button" class="desk-back-button" data-desk-back>' + svg('i-back') + tr('Torna ai file', 'Back to files') + '</button>' + content + '<h3 class="desk-preview-name">' + escapeText(nameOfFile(id)) + '</h3><p class="desk-preview-description">' + tr('Contenuto illustrativo della demo. Nessun file del tuo dispositivo viene letto o modificato.', 'Illustrative demo content. No files on your device are read or changed.') + '</p></div>';
  }
  function appearanceTemplate() {
    return '<div class="desk-theme-choices" role="group" aria-label="' + tr('Aspetto del desktop demo', 'Demo desktop appearance') + '">' +
      ['pearl', 'midnight', 'oled'].map(function (id) {
        return '<button type="button" class="desk-theme-choice" data-desk-appearance="' + id + '" aria-pressed="' + (appearance === id) + '"><span class="desk-theme-preview"></span><span>' + ({ pearl: 'Pearl', midnight: 'Midnight', oled: 'OLED' })[id] + '</span></button>';
      }).join('') + '</div>';
  }
  function controlTemplate() {
    return '<div class="desk-control-content"><p class="desk-app-eyebrow">Aether Control</p><h3 class="desk-app-heading">' + tr('Il tuo desktop. Il tuo stile.', 'Your desktop. Your style.') + '</h3><p class="desk-app-intro">' + tr('Scegli un’atmosfera. Guarda tutto cambiare.', 'Pick a mood. Watch everything change.') + '</p>' + appearanceTemplate() + wallpaperTemplate() +
      '<div class="desk-setting-row"><span class="desk-setting-label">' + tr('Colore d’accento', 'Accent colour') + '</span><div class="desk-accent-choices" role="group" aria-label="' + tr('Colore d’accento', 'Accent colour') + '">' +
      Object.keys(accents).map(function (id) { return '<button type="button" class="desk-color-choice" data-desk-accent="' + id + '" style="--swatch:' + accents[id] + '" aria-pressed="' + (accent === id) + '" aria-label="' + ({ violet: tr('Viola', 'Violet'), blue: tr('Blu', 'Blue'), green: tr('Verde', 'Green'), rose: tr('Rosa', 'Rose') })[id] + '"></button>'; }).join('') + '</div></div>' +
      '<div class="desk-setting-row"><span class="desk-setting-label">' + tr('Materiali opachi', 'Opaque materials') + '<small>' + tr('Riduci la trasparenza delle superfici.', 'Reduce surface transparency.') + '</small></span><button type="button" class="desk-switch" id="desk-opaque-toggle" role="switch" aria-checked="' + (userOpaque || profile === 'eco') + '" aria-label="' + tr('Materiali opachi', 'Opaque materials') + '"></button></div>' +
      '<div class="desk-setting-row"><span class="desk-setting-label">' + tr('Movimenti ridotti', 'Reduced motion') + '<small id="desk-motion-description">' + motionDescription() + '</small></span><button type="button" class="desk-switch" id="desk-motion-toggle" role="switch" aria-checked="' + (reduced || profile === 'eco' || forcedReduced()) + '" aria-label="' + tr('Movimenti ridotti', 'Reduced motion') + '"' + (forcedReduced() ? ' disabled' : '') + '></button></div>' +
      '<p class="desk-local-note">' + tr('Le preferenze si applicano solo a questa anteprima web.', 'Preferences apply only to this web preview.') + '</p></div>';
  }
  function profileDescription() {
    return ({
      eco: tr('Superfici opache e movimenti ridotti. L’anteprima diventa più essenziale.', 'Opaque surfaces and reduced motion. A more minimal preview.'),
      balanced: tr('Materiali traslucidi e transizioni leggere, per un’esperienza equilibrata.', 'Translucent materials and light transitions, for a balanced experience.'),
      performance: tr('L’aspetto completo di Prism, con tutti gli effetti visivi dell’anteprima.', 'The complete Prism look, with all preview visual effects.')
    })[profile];
  }
  function energyTemplate() {
    return '<div class="desk-energy-content"><div><p class="desk-app-eyebrow">Aether Power</p><h3 class="desk-app-heading">' + tr('Trova il tuo equilibrio.', 'Find your balance.') + '</h3><p class="desk-app-intro">' + tr('Un profilo per il tuo modo di lavorare.', 'A profile for the way you work.') + '</p></div><div class="desk-energy-ring" aria-hidden="true">' + svg('i-leaf') + '</div>' +
      '<div class="desk-energy-choices" role="group" aria-label="' + tr('Profilo della demo', 'Demo profile') + '">' +
      ['eco', 'balanced', 'performance'].map(function (id) {
        return '<button type="button" class="desk-energy-choice" data-desk-profile="' + id + '" aria-pressed="' + (profile === id) + '">' + svg('i-' + ({ eco: 'leaf', balanced: 'balance', performance: 'bolt' })[id]) + '<strong>' + nameOfProfile(id) + '</strong><small>' + ({ eco: tr('Essenziale', 'Minimal'), balanced: tr('Ogni giorno', 'Every day'), performance: tr('Tutto Prism', 'Full Prism') })[id] + '</small></button>';
      }).join('') + '</div><p class="desk-energy-description" id="desk-profile-description">' + profileDescription() + '</p><p class="desk-local-note">' + tr('Simulazione dell’interfaccia: nessun valore di consumo o autonomia viene misurato.', 'Interface simulation: no power consumption or battery life is measured.') + '</p></div>';
  }
  function welcomeTemplate() {
    return '<div class="desk-welcome">' + svg('app-welcome', 'desk-welcome-mark') + '<p class="desk-app-eyebrow">Aether OS · Prism</p><h3 class="desk-app-heading">' + tr('Fai spazio a qualcosa di tuo.', 'Make room for something yours.') + '</h3><p class="desk-app-intro">' + tr('La libertà di Linux. Un desktop con un’identità tutta Aether.', 'The freedom of Linux. A desktop with an identity of its own.') + '</p><div class="desk-welcome-actions">' + appButton('files', tr('Esplora File', 'Explore Files'), 'desk-action desk-action-primary') + appButton('control', tr('Personalizza', 'Make it yours')) + '</div><p class="desk-local-note">' + tr('Demo web interattiva · Ricostruzione illustrativa', 'Interactive web demo · Illustrative reconstruction') + '</p></div>';
  }
  function searchTemplate() {
    return '<div class="desk-search"><label class="desk-search-input-wrap">' + svg('i-search') + '<input class="desk-search-input" id="desk-search-input" type="search" autocomplete="off" spellcheck="false" aria-label="' + tr('Cerca app e cartelle nella demo', 'Search demo apps and folders') + '" placeholder="' + tr('Cerca un’app o una cartella…', 'Search apps or folders…') + '" value="' + escapeText(searchTerm) + '"></label><p class="desk-search-count" id="desk-search-count"></p><ul class="desk-search-results" id="desk-search-results"></ul><p class="desk-local-note">' + tr('La ricerca esplora solo i contenuti di questa demo.', 'Search explores only the content of this demo.') + '</p></div>';
  }

  function wallpaperTemplate() {
    return '<div class="desk-wallpaper-settings"><strong>' + tr('Sfondi', 'Wallpapers') + '</strong><div class="desk-wallpaper-choices" role="group" aria-label="' + tr('Sfondo del desktop', 'Desktop wallpaper') + '">' +
      ['prism', 'aurora', 'nocturne', 'solstice'].map(function (id) {
        return '<button type="button" class="desk-wallpaper-choice" data-desk-wallpaper="' + id + '" aria-pressed="' + (wallpaper === id) + '"><span class="desk-wallpaper-thumb"></span><span>' + wallpaperName(id) + '</span></button>';
      }).join('') + '</div></div>';
  }
  function wallpaperName(id) { return ({ prism: 'Prism', aurora: 'Aurora', nocturne: 'Nocturne', solstice: 'Solstice' })[id] || 'Prism'; }
  function spaceName(index) { return tr('Spazio ', 'Space ') + (index + 1); }
  function notesTemplate() {
    return '<div class="desk-notes"><div class="desk-notes-top"><span>' + svg('i-document') + tr('Blocco note web', 'Web notepad') + '</span><div class="desk-notes-actions"><button type="button" data-desk-command="save-note">' + tr('Salva', 'Save') + '</button><button type="button" data-desk-command="export-note">' + tr('Esporta .txt', 'Export .txt') + '</button></div></div>' +
      '<input class="desk-notes-title" id="desk-note-title" type="text" maxlength="120" autocomplete="off" aria-label="' + tr('Titolo della nota', 'Note title') + '" placeholder="' + tr('Una nuova idea', 'A new idea') + '">' +
      '<textarea class="desk-notes-text" id="desk-note-text" maxlength="50000" aria-label="' + tr('Contenuto della nota', 'Note content') + '" placeholder="' + tr('Scrivi qui. Questa nota resta in questo browser e puoi esportarla come file di testo.', 'Write here. This note stays in this browser and can be exported as a text file.') + '"></textarea>' +
      '<div class="desk-notes-footer"><span class="desk-notes-save-status" id="desk-note-status" role="status"></span><span id="desk-note-count"></span></div></div>';
  }
  function loadNote() {
    try {
      var raw = localStorage.getItem(NOTE_KEY);
      if (!raw) return;
      var parsed = JSON.parse(raw);
      if (parsed && typeof parsed.title === 'string' && typeof parsed.text === 'string') {
        note = { title: parsed.title.slice(0, 120), text: parsed.text.slice(0, 50000), updatedAt: typeof parsed.updatedAt === 'string' ? parsed.updatedAt : null };
        noteState = 'saved';
      }
    } catch (error) { noteState = 'unavailable'; }
  }
  function updateNoteStatus() {
    var status = one('#desk-note-status'), count = one('#desk-note-count');
    if (status) {
      status.dataset.state = noteState === 'error' || noteState === 'unavailable' ? 'error' : noteState;
      status.textContent = ({
        empty: tr('Solo in questo browser', 'Only in this browser'),
        dirty: tr('Salvataggio…', 'Saving…'),
        saved: tr('Salvato in questo browser', 'Saved in this browser'),
        error: tr('Salvataggio locale non riuscito. Esporta la nota.', 'Local save failed. Export your note.'),
        unavailable: tr('Archivio locale non disponibile. Puoi esportare.', 'Local storage unavailable. You can export.')
      })[noteState] || '';
    }
    if (count) count.textContent = note.text.length.toLocaleString(language === 'en' ? 'en-GB' : 'it-IT') + tr(' caratteri', ' characters');
  }
  function saveNote(manual) {
    clearTimeout(noteSaveTimer);
    note.updatedAt = new Date().toISOString();
    try { localStorage.setItem(NOTE_KEY, JSON.stringify(note)); noteState = 'saved'; if (manual) notify('saved'); }
    catch (error) { noteState = 'error'; if (manual) notify('save-error'); }
    updateNoteStatus();
    return noteState === 'saved';
  }
  function exportNote() {
    var text = (note.title.trim() ? note.title.trim() + '\n\n' : '') + note.text;
    var blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
    var url = URL.createObjectURL(blob), a = document.createElement('a');
    a.href = url; a.download = 'Aether-Appunti.txt'; a.hidden = true; document.body.append(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
    notify('exported');
  }
  function searchEntries() {
    var entries = apps.filter(function (id) { return id !== 'search'; }).map(function (id) {
      return { type: 'app', id: id, title: (id === 'notes' ? '' : 'Aether ') + nameOfApp(id), subtitle: id === 'notes' ? tr('Blocco note locale della demo', 'Local demo notepad') : tr('Applicazione della demo', 'Demo application'), icon: 'app-' + id, words: id + ' applicazione app' };
    });
    entries = entries.concat(['documents', 'pictures', 'music', 'downloads', 'projects'].map(function (id) {
      return { type: 'folder', id: id, title: nameOfFolder(id), subtitle: tr('Cartella dimostrativa', 'Demo folder'), icon: 'folder', words: id + ' cartella folder' };
    }));
    entries = entries.concat([
      { type: 'command', id: 'spaces', title: tr('Mostra tutti gli Spazi', 'Show all Spaces'), subtitle: tr('Panoramica delle finestre', 'Window overview'), icon: 'i-spaces', words: 'spaces spazi finestre windows overview' },
      { type: 'command', id: 'launcher', title: tr('Apri Launchpad', 'Open Launchpad'), subtitle: tr('Tutte le app della demo', 'All demo apps'), icon: 'app-launcher', words: 'launcher launchpad applicazioni apps' },
      { type: 'command', id: 'cascade', title: tr('Organizza le finestre', 'Arrange windows'), subtitle: tr('Disponi le finestre dello Spazio', 'Arrange windows in this Space'), icon: 'i-spaces', words: 'finestre windows cascade arrange organizza' },
      { type: 'command', id: 'desktop', title: tr('Mostra la scrivania', 'Show desktop'), subtitle: tr('Riduci le finestre di questo Spazio', 'Minimise windows in this Space'), icon: 'i-grid', words: 'desktop scrivania minimize riduci' }
    ]);
    ['pearl', 'midnight', 'oled'].forEach(function (id) { entries.push({ type: 'appearance', id: id, title: tr('Tema ', 'Theme ') + ({ pearl: 'Pearl', midnight: 'Midnight', oled: 'OLED' })[id], subtitle: tr('Aspetto della demo', 'Demo appearance'), icon: 'app-control', words: id + ' tema theme' }); });
    ['prism', 'aurora', 'nocturne', 'solstice'].forEach(function (id) { entries.push({ type: 'wallpaper', id: id, title: tr('Sfondo ', 'Wallpaper ') + wallpaperName(id), subtitle: tr('Personalizza la scrivania', 'Personalise your desktop'), icon: 'i-image', words: id + ' wallpaper sfondo' }); });
    return entries;
  }
  function normalize(value) { return String(value).toLocaleLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, ''); }
  function filterSearch() {
    var list = one('#desk-search-results'), count = one('#desk-search-count');
    if (!list) return;
    var query = normalize(searchTerm.trim());
    var results = searchEntries().filter(function (entry) { return !query || normalize(entry.title + ' ' + entry.words).indexOf(query) !== -1; });
    if (!query) results = results.filter(function (entry) { return entry.type === 'app' || entry.type === 'command'; }).slice(0, 9);
    results = results.slice(0, 18);
    list.replaceChildren();
    count.textContent = query ? results.length + (results.length === 1 ? tr(' risultato', ' result') : tr(' risultati', ' results')) : tr('App, spazi e azioni rapide', 'Apps, spaces and quick actions');
    results.forEach(function (entry) {
      var li = document.createElement('li'), button = document.createElement('button'), text = document.createElement('span'), title = document.createElement('strong'), sub = document.createElement('small');
      button.type = 'button'; button.className = 'desk-search-result';
      if (entry.type === 'app') button.dataset.demoApp = entry.id;
      else if (entry.type === 'folder') button.dataset.deskFolder = entry.id;
      else if (entry.type === 'appearance') button.dataset.deskAppearance = entry.id;
      else if (entry.type === 'wallpaper') button.dataset.deskWallpaper = entry.id;
      else button.dataset.deskCommand = entry.id;
      button.innerHTML = svg(entry.icon);
      title.textContent = entry.title; sub.textContent = entry.subtitle; text.append(title, sub); button.append(text); li.append(button); list.append(li);
    });
    if (!results.length) {
      var empty = document.createElement('li'); empty.className = 'desk-search-empty';
      empty.textContent = tr('Nessun risultato. Prova “Appunti”, “Spazi” o “tema”.', 'No results. Try “Notes”, “Spaces” or “theme”.'); list.append(empty);
    }
  }
  function useWindow(record) {
    if (!record) return;
    app = record.id; win = record.node; body = record.body; bar = record.bar; offset = record.offset;
  }
  function windowHeader(id) {
    var suffix = id === 'files' ? '' : '-' + id;
    return '<div class="desk-windowbar" id="desk-windowbar' + suffix + '" tabindex="0"><div class="desk-window-controls">' +
      '<button class="desk-window-control" id="desk-close' + suffix + '" type="button" data-window-action="close">' + svg('i-close') + '</button>' +
      '<button class="desk-window-control" id="desk-minimize' + suffix + '" type="button" data-window-action="minimize">' + svg('i-minus') + '</button>' +
      '<button class="desk-window-control" id="desk-maximize' + suffix + '" type="button" data-window-action="maximize" aria-pressed="false">' + svg('i-expand') + '</button></div>' +
      '<span class="desk-window-title" id="desk-window-title' + suffix + '"></span><div class="desk-window-tools"><button type="button" class="desk-window-space" data-desk-command="spaces">' + svg('i-spaces') + '</button><button type="button" data-demo-app="search" data-desk-label="searchLabel">' + svg('i-search') + '</button></div></div>' +
      '<div class="desk-window-body" id="desk-window-body' + suffix + '"></div><span class="desk-window-resize" data-window-resize aria-hidden="true"></span>';
  }
  function createWindow(id) {
    if (windows[id]) return windows[id];
    var node = id === 'files' ? one('#desk-window') : null;
    if (!node) { node = document.createElement('div'); node.className = 'desk-window'; node.id = 'desk-window-' + id; stage.insertBefore(node, one('.desk-dock')); }
    node.innerHTML = windowHeader(id); node.dataset.appWindow = id; node.dataset.maximized = 'false';
    node.setAttribute('role', 'region'); node.setAttribute('aria-labelledby', id === 'files' ? 'desk-window-title' : 'desk-window-title-' + id);
    var record = { id: id, node: node, body: node.querySelector('.desk-window-body'), bar: node.querySelector('.desk-windowbar'), offset: { x: 0, y: 0 }, workspace: workspace, open: true, minimized: false, maximized: false, z: ++layer, size: null };
    windows[id] = record; useWindow(record); paintApp(false); updateWindowLabels(record);
    node.addEventListener('animationend', function (event) { if (event.target === node) node.classList.remove('desk-opening'); });
    return record;
  }
  function updateWindowLabels(record) {
    var node = record.node;
    node.querySelector('[data-window-action="close"]').setAttribute('aria-label', tr('Chiudi ', 'Close ') + nameOfApp(record.id));
    node.querySelector('[data-window-action="minimize"]').setAttribute('aria-label', tr('Riduci ', 'Minimise ') + nameOfApp(record.id));
    var max = node.querySelector('[data-window-action="maximize"]');
    max.setAttribute('aria-pressed', String(record.maximized));
    max.setAttribute('aria-label', (record.maximized ? tr('Ripristina ', 'Restore ') : tr('Ingrandisci ', 'Maximise ')) + nameOfApp(record.id));
    node.querySelector('.desk-window-space').setAttribute('aria-label', tr('Mostra Spazi e sposta la finestra', 'Show Spaces and move this window'));
    node.querySelector('[data-desk-label="searchLabel"]').setAttribute('aria-label', tr('Cerca nella demo', 'Search the demo'));
    record.bar.setAttribute('aria-label', nameOfApp(record.id) + tr(': usa le frecce per spostare la finestra', ': use arrow keys to move the window'));
  }
  function paintApp(focusInput) {
    if (!initialized || !windows[app]) return;
    var record = windows[app], scroll = record.body.scrollTop;
    body.innerHTML = ({ files: filesTemplate, control: controlTemplate, power: energyTemplate, welcome: welcomeTemplate, search: searchTemplate, notes: notesTemplate })[app]();
    record.node.querySelector('.desk-window-title').textContent = app === 'search' ? tr('Spotlight · Cerca in Aether', 'Spotlight · Search Aether') : app === 'notes' ? tr('Appunti · Demo web', 'Notes · Web demo') : 'Aether ' + nameOfApp(app);
    if (app === 'notes') { one('#desk-note-title').value = note.title; one('#desk-note-text').value = note.text; updateNoteStatus(); }
    if (app === 'search') { filterSearch(); if (focusInput) requestAnimationFrame(function () { var input = one('#desk-search-input'); if (input && !record.node.hidden) input.focus({ preventScroll: true }); }); }
    record.body.scrollTop = scroll; updateWindowLabels(record);
  }
  function nextLayer() {
    if (layer >= 180) { Object.values(windows).sort(function (a, b) { return a.z - b.z; }).forEach(function (record, index) { record.z = 20 + index; }); layer = 30; }
    return ++layer;
  }
  function visibleRecords() { return Object.values(windows).filter(function (record) { return record.open && !record.minimized && record.workspace === workspace; }); }
  function chooseActive() {
    var record = windows[activeApp];
    if (!record || !record.open || record.minimized || record.workspace !== workspace) {
      var candidates = visibleRecords().sort(function (a, b) { return b.z - a.z; }); activeApp = candidates.length ? candidates[0].id : null;
    }
  }
  function refreshWindows() {
    compact = stage.clientWidth < 650; chooseActive();
    Object.values(windows).forEach(function (record) {
      record.node.hidden = !record.open || record.minimized || record.workspace !== workspace || (compact && record.id !== activeApp);
      record.node.dataset.active = String(record.id === activeApp);
      record.node.dataset.workspace = String(record.workspace);
      record.node.style.zIndex = String(record.z);
      record.node.inert = Boolean(overlayType);
    });
    all('.desk-dock-item[data-demo-app]').forEach(function (button) {
      var record = windows[button.dataset.demoApp];
      button.dataset.running = String(Boolean(record && record.open));
      button.dataset.minimized = String(Boolean(record && record.open && record.minimized));
      button.setAttribute('aria-pressed', String(Boolean(record && !record.node.hidden && record.id === activeApp)));
    });
    one('#desk-menu-app').textContent = activeApp ? nameOfApp(activeApp) : 'Prism';
    one('#desk-island').hidden = Boolean(activeApp && windows[activeApp].maximized && !overlayType);
    one('#desk-space-indicator').textContent = spaceName(workspace);
    one('#desk-spaces-toggle').setAttribute('aria-label', tr('Mostra Spazi. Attivo: ', 'Show Spaces. Active: ') + spaceName(workspace));
    if (activeApp) useWindow(windows[activeApp]);
  }
  function activate(record, focus) {
    if (!record) return;
    if (record.workspace !== workspace) workspace = record.workspace;
    record.open = true; record.minimized = false; record.z = nextLayer(); activeApp = record.id;
    useWindow(record); refreshWindows(); requestAnimationFrame(function () { clampWindow(record); });
    if (focus) focusAppHeading(record);
  }
  function openApp(next, focusInput) {
    var aliases = { file: 'files', settings: 'control', appearance: 'control', energy: 'power', notepad: 'notes', spotlight: 'search' };
    next = aliases[next] || next;
    if (next === 'spaces') return showSpaces();
    if (next === 'launcher' || next === 'launchpad') return showLauncher();
    if (apps.indexOf(next) === -1) return false;
    if (!initialized) init(); if (!initialized) return false;
    closeOverlay(false);
    var existed = Boolean(windows[next]), record = createWindow(next), opening = !existed || !record.open || record.minimized;
    activate(record, false); hideToast();
    if (next === 'search' && focusInput !== false) requestAnimationFrame(function () { var input = one('#desk-search-input'); if (input && !record.node.hidden) input.focus({ preventScroll: true }); });
    if (opening) { record.node.classList.remove('desk-opening'); requestAnimationFrame(function () { record.node.classList.add('desk-opening'); }); }
    notify('app', next); emit('aether-app', { app: next, workspace: workspace }); return true;
  }
  function openFolder(next) {
    if (folders.indexOf(next) === -1) return;
    folder = next; file = null; openApp('files', false); useWindow(windows.files); paintApp(false); windows.files.body.scrollTop = 0;
  }
  function setLanguage(next) {
    language = next === 'en' ? 'en' : 'it'; if (!initialized) return;
    var previous = activeApp;
    stage.setAttribute('aria-label', tr('Aether Playground: demo web interattiva', 'Aether Playground: interactive web demo'));
    var copy = { widgetCopy: tr('Un po’ più spazio. Un po’ più tuo.', 'A little more space. A little more you.'), demoProfile: tr('Profilo dimostrativo', 'Demo profile'), welcomeName: nameOfApp('welcome'), searchName: nameOfApp('search'), notesName: nameOfApp('notes') };
    all('[data-desk-copy]').forEach(function (node) { if (copy[node.dataset.deskCopy]) node.textContent = copy[node.dataset.deskCopy]; });
    all('.desk-dock-item[data-demo-app]').forEach(function (button) { button.setAttribute('aria-label', tr('Apri ', 'Open ') + nameOfApp(button.dataset.demoApp)); });
    all('[data-desk-label]').forEach(function (node) { node.setAttribute('aria-label', node.dataset.deskLabel === 'searchLabel' ? tr('Cerca nella demo', 'Search the demo') : tr('Apri Aether Control', 'Open Aether Control')); });
    one('.desk-menubar-brand').setAttribute('aria-label', tr('Apri Benvenuto', 'Open Welcome'));
    one('.desk-dock').setAttribute('aria-label', tr('Applicazioni della demo', 'Demo applications'));
    one('#desk-island').setAttribute('aria-label', tr('Mostra le attività reali di questa demo', 'Show actual activity in this demo'));
    one('#desk-overlay-close').setAttribute('aria-label', tr('Chiudi pannello', 'Close panel'));
    var launcher = one('.desk-dock-item[data-desk-command="launcher"]'); if (launcher) launcher.setAttribute('aria-label', tr('Apri Launchpad', 'Open Launchpad'));
    Object.values(windows).forEach(function (record) { useWindow(record); paintApp(false); });
    activeApp = previous; refreshWindows(); one('#desk-profile-name').textContent = nameOfProfile(profile);
    if (overlayType) renderOverlay(); updateClock();
  }
  function setAppearance(next, silent) {
    if (['pearl', 'midnight', 'oled'].indexOf(next) === -1) return false;
    var changed = appearance !== next; appearance = next; if (!initialized) return true;
    stage.dataset.appearance = appearance;
    all('[data-desk-appearance]').forEach(function (button) { button.setAttribute('aria-pressed', String(button.dataset.deskAppearance === appearance)); });
    if (stage.style.getPropertyValue('--desk-accent-soft')) stage.style.setProperty('--desk-accent-soft', accents[accent] + (appearance === 'pearl' ? '17' : '25'));
    if (!silent && changed) { notify('theme', next); emit('aether-appearance', { appearance: appearance }); }
    return true;
  }
  function validWallpaperURL(url) {
    if (typeof url !== 'string' || url.length > 2000000) return false;
    if (/^data:image\/svg\+xml(?:;charset=(?:utf-8|utf8))?(?:;base64)?,/i.test(url)) return true;
    try { var parsed = new URL(url); return parsed.protocol === 'blob:' && parsed.origin === location.origin; } catch (error) { return false; }
  }
  function setWallpaper(value, silent) {
    var data = typeof value === 'string' ? { id: value } : value;
    if (!data || ['prism', 'aurora', 'nocturne', 'solstice'].indexOf(data.id) === -1) return false;
    if (data.url && !validWallpaperURL(data.url)) return false;
    var changed = wallpaper !== data.id; wallpaper = data.id; wallpaperSource = data.url ? { id: data.id, url: data.url, name: String(data.name || wallpaperName(data.id)).slice(0, 80) } : null;
    if (!initialized) return true;
    stage.dataset.wallpaper = wallpaper;
    var image = one('#desk-wallpaper-image');
    if (wallpaperSource) { image.src = wallpaperSource.url; image.hidden = false; stage.dataset.externalWallpaper = 'true'; }
    else { image.removeAttribute('src'); image.hidden = true; stage.dataset.externalWallpaper = 'false'; }
    all('[data-desk-wallpaper]').forEach(function (button) { button.setAttribute('aria-pressed', String(button.dataset.deskWallpaper === wallpaper)); });
    if (changed && !silent) notify('wallpaper', wallpaper);
    emit('aether-wallpaper-change', { id: wallpaper, name: wallpaperName(wallpaper) });
    if (!data.url && !silent) emit('aether-wallpaper-request', { id: wallpaper });
    return true;
  }
  function setAccent(next) {
    if (!accents[next]) return; accent = next;
    stage.style.setProperty('--desk-accent', accents[next]); stage.style.setProperty('--desk-accent-soft', accents[next] + (appearance === 'pearl' ? '17' : '25'));
    all('[data-desk-accent]').forEach(function (button) { button.setAttribute('aria-pressed', String(button.dataset.deskAccent === accent)); });
  }
  function updateMaterial() {
    if (!initialized) return;
    stage.dataset.material = userOpaque || profile === 'eco' ? 'opaque' : 'glass';
    var toggle = one('#desk-opaque-toggle'); if (toggle) toggle.setAttribute('aria-checked', String(userOpaque || profile === 'eco'));
    var motion = one('#desk-motion-toggle'); if (motion) { motion.setAttribute('aria-checked', String(reduced || profile === 'eco' || forcedReduced())); motion.disabled = forcedReduced(); }
    var description = one('#desk-motion-description'); if (description) description.textContent = motionDescription();
    stage.dataset.motion = reduced || profile === 'eco' || forcedReduced() ? 'reduced' : 'full';
  }
  function setProfile(next, silent) {
    if (['eco', 'balanced', 'performance'].indexOf(next) === -1) return;
    var changed = profile !== next; profile = next; stage.dataset.profile = profile; updateMaterial();
    one('#desk-profile-name').textContent = nameOfProfile(profile);
    all('[data-desk-profile]').forEach(function (button) { button.setAttribute('aria-pressed', String(button.dataset.deskProfile === profile)); });
    var description = one('#desk-profile-description'); if (description) description.textContent = profileDescription();
    if (changed && !silent) notify('profile', profile);
  }
  function notificationText(entry) {
    var v = entry.value;
    return ({
      app: tr('Aperto ', 'Opened ') + nameOfApp(v),
      theme: tr('Aspetto: ', 'Appearance: ') + ({ pearl: 'Pearl', midnight: 'Midnight', oled: 'OLED' })[v],
      wallpaper: tr('Sfondo: ', 'Wallpaper: ') + wallpaperName(v),
      profile: tr('Profilo demo: ', 'Demo profile: ') + nameOfProfile(v),
      workspace: tr('Passaggio a ', 'Switched to ') + spaceName(Number(v)),
      moved: tr('Finestra spostata in ', 'Window moved to ') + spaceName(Number(v)),
      minimized: tr('Finestra ridotta: ', 'Minimised: ') + nameOfApp(v),
      closed: tr('Finestra chiusa: ', 'Closed: ') + nameOfApp(v),
      saved: tr('Appunti salvati in questo browser', 'Notes saved in this browser'),
      'save-error': tr('Salvataggio non disponibile: puoi esportare', 'Saving unavailable: you can export'),
      exported: tr('Esportazione della nota avviata', 'Note export started'),
      cascade: tr('Finestre organizzate nello Spazio', 'Windows arranged in this Space'),
      desktop: tr('Scrivania libera. Le app restano nel Dock.', 'Clear desktop. Apps remain in the Dock.')
    })[entry.key] || 'Prism Playground';
  }
  function notify(key, value) {
    var entry = { key: key, value: value, time: Date.now() }; history.unshift(entry); history = history.slice(0, 12);
    clearTimeout(islandTimer);
    var message = notificationText(entry);
    one('#desk-island-text').textContent = message;
    one('#desk-island').dataset.notice = 'true';
    one('#desk-island-badge').hidden = false; one('#desk-island-badge').textContent = String(history.length);
    one('#desk-announcement').textContent = message;
    islandTimer = setTimeout(function () { one('#desk-island-text').textContent = 'Prism Playground'; one('#desk-island').dataset.notice = 'false'; }, 3400);
    if (overlayType === 'activity') renderOverlay();
  }
  function showToast(message) { toast.textContent = message; toast.hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(hideToast, 3500); }
  function hideToast() { clearTimeout(toastTimer); if (toast) toast.hidden = true; }
  function closeWindow(minimise, target) {
    var record = target || windows[app]; if (!record) return;
    record.minimized = Boolean(minimise); if (!minimise) record.open = false;
    if (activeApp === record.id) activeApp = null; refreshWindows();
    if (activeApp) windows[activeApp].bar.focus({ preventScroll: true });
    else { var dock = one('.desk-dock-item[data-demo-app="' + record.id + '"]'); if (dock) dock.focus({ preventScroll: true }); }
    notify(minimise ? 'minimized' : 'closed', record.id);
  }
  function toggleMaximise(record) {
    record = record || windows[app]; if (!record) return;
    record.maximized = !record.maximized; record.node.dataset.maximized = String(record.maximized); updateWindowLabels(record); refreshWindows();
    if (!record.maximized) requestAnimationFrame(function () { clampWindow(record); });
  }
  function commitOffset(record) {
    record.node.style.setProperty('--desk-x', record.offset.x + 'px'); record.node.style.setProperty('--desk-y', record.offset.y + 'px');
  }
  function clampWindow(record) {
    record = record || windows[activeApp];
    if (!initialized || !record || record.node.hidden || record.maximized || stage.clientWidth < 650) return;
    var s = stage.getBoundingClientRect(), w = record.node.getBoundingClientRect();
    var left = s.left + stage.clientLeft + 8, right = s.right - stage.clientLeft - 8;
    var top = s.top + stage.clientTop + 43, bottom = s.bottom - stage.clientTop - 91;
    if (w.left < left) record.offset.x += left - w.left; else if (w.right > right) record.offset.x -= w.right - right;
    if (w.top < top) record.offset.y += top - w.top; else if (w.bottom > bottom) record.offset.y -= w.bottom - bottom;
    commitOffset(record);
  }
  function beginDrag(event) {
    var node = event.target.closest('.desk-window'); if (!node) return;
    var record = windows[node.dataset.appWindow]; if (!record) return;
    activate(record, false);
    var handle = event.target.closest('[data-window-resize]'), titlebar = event.target.closest('.desk-windowbar');
    if (event.button !== 0 || event.pointerType !== 'mouse' || record.maximized || stage.clientWidth < 650 || (!handle && (!titlebar || event.target.closest('button,input')))) return;
    var rect = node.getBoundingClientRect();
    drag = { record: record, target: handle || titlebar, resize: Boolean(handle), startX: event.clientX, startY: event.clientY, x: record.offset.x, y: record.offset.y, width: rect.width, height: rect.height, id: event.pointerId };
    node.dataset.dragging = 'true'; drag.target.setPointerCapture(event.pointerId); event.preventDefault();
  }
  function moveDrag(event) {
    if (!drag || drag.id !== event.pointerId) return;
    var record = drag.record, dx = event.clientX - drag.startX, dy = event.clientY - drag.startY;
    if (drag.resize) {
      var bounds = stage.getBoundingClientRect(), rect = record.node.getBoundingClientRect();
      var width = Math.max(290, Math.min(drag.width + dx, bounds.right - stage.clientLeft - 8 - rect.left));
      var height = Math.max(200, Math.min(drag.height + dy, bounds.bottom - stage.clientTop - 91 - rect.top));
      record.size = { width: width, height: height }; record.node.style.width = width + 'px'; record.node.style.height = height + 'px';
    } else { record.offset.x = drag.x + dx; record.offset.y = drag.y + dy; commitOffset(record); clampWindow(record); }
  }
  function endDrag(event) {
    if (!drag || drag.id !== event.pointerId) return;
    if (drag.target.hasPointerCapture(event.pointerId)) drag.target.releasePointerCapture(event.pointerId);
    delete drag.record.node.dataset.dragging; drag = null;
  }
  function switchWorkspace(index, silent) {
    index = Number(index); if (!Number.isInteger(index) || index < 0 || index > 2) return false;
    if (!initialized) init(); if (!initialized) return false;
    var changed = workspace !== index; closeOverlay(false); workspace = index; activeApp = null; refreshWindows();
    Object.values(windows).forEach(clampWindow);
    if (changed && !silent) notify('workspace', index);
    emit('aether-workspace', { workspace: workspace });
    return true;
  }
  function moveActiveToSpace(index) {
    var record = windows[activeApp]; if (!record) return;
    record.workspace = index; switchWorkspace(index, true); activate(record, true); notify('moved', index);
  }
  function arrangeWindows() {
    closeOverlay(false);
    var records = visibleRecords().filter(function (record) { return record.id !== 'search'; });
    if (!records.length) return;
    records.forEach(function (record, index) {
      record.maximized = false; record.node.dataset.maximized = 'false'; record.size = null;
      record.node.style.removeProperty('width'); record.node.style.removeProperty('height');
      record.node.style.left = (6 + index * 4) + '%'; record.node.style.top = (16 + index * 4) + '%';
      record.offset = { x: 0, y: 0 }; commitOffset(record); record.z = nextLayer(); updateWindowLabels(record); clampWindow(record);
    });
    activeApp = records[records.length - 1].id; refreshWindows(); notify('cascade');
  }
  function showDesktop() {
    closeOverlay(false); visibleRecords().forEach(function (record) { record.minimized = true; }); activeApp = null; refreshWindows(); notify('desktop');
  }
  function renderSpaces() {
    var active = windows[activeApp];
    return '<p class="desk-overlay-intro">' + tr('Tre spazi, un desktop. Ritrova le tue finestre e organizzale come vuoi.', 'Three spaces, one desktop. Find your windows and arrange them your way.') + '</p><div class="desk-space-grid">' +
      [0, 1, 2].map(function (index) {
        var records = Object.values(windows).filter(function (record) { return record.open && record.workspace === index; }).sort(function (a, b) { return a.z - b.z; });
        var minis = records.slice(-3).map(function (record, i) { return '<span class="desk-space-mini" style="--mini-left:' + (10 + i * 10) + '%;--mini-top:' + (12 + i * 12) + '%">' + svg('app-' + record.id) + nameOfApp(record.id) + '</span>'; }).join('');
        return '<div class="desk-space-card"><button type="button" class="desk-space-select" data-desk-space="' + index + '" aria-pressed="' + (workspace === index) + '"><span class="desk-space-preview">' + (minis || '<span class="desk-space-empty">+</span>') + '</span><span class="desk-space-label">' + spaceName(index) + '<small>' + records.length + (records.length === 1 ? tr(' finestra', ' window') : tr(' finestre', ' windows')) + '</small></span></button><button type="button" class="desk-space-move" data-desk-move-space="' + index + '"' + (!active || active.workspace === index ? ' disabled' : '') + '>' + tr('Sposta qui la finestra', 'Move window here') + '</button></div>';
      }).join('') + '</div><div class="desk-spaces-footer"><span>' + (active ? tr('Finestra attiva: ', 'Active window: ') + nameOfApp(active.id) : tr('Nessuna finestra attiva', 'No active window')) + '</span><button type="button" class="desk-action" data-desk-command="cascade">' + tr('Organizza finestre', 'Arrange windows') + '</button></div>';
  }
  function renderLauncher() {
    var descriptions = { files: tr('Cartelle e anteprime', 'Folders and previews'), control: tr('Temi, sfondi e colori', 'Themes, wallpapers and colours'), power: tr('Profili visivi', 'Visual profiles'), notes: tr('Scrivi, salva, esporta', 'Write, save, export'), search: tr('App e azioni rapide', 'Apps and quick actions'), welcome: tr('Inizia a esplorare', 'Start exploring') };
    return '<p class="desk-overlay-intro">' + tr('Il tuo piccolo universo Aether. Apri più app e lascia spazio alle idee.', 'Your little Aether universe. Open several apps and make room for ideas.') + '</p><div class="desk-launcher-grid">' +
      ['files', 'control', 'power', 'notes', 'search', 'welcome'].map(function (id) { return '<button type="button" class="desk-launcher-item" data-demo-app="' + id + '">' + svg('app-' + id) + '<span><strong>' + nameOfApp(id) + '</strong><small>' + descriptions[id] + '</small></span></button>'; }).join('') +
      '</div><div class="desk-launcher-actions"><button type="button" class="desk-action" data-desk-command="spaces">' + tr('Mostra Spazi', 'Show Spaces') + '</button><button type="button" class="desk-action" data-desk-command="desktop">' + tr('Mostra scrivania', 'Show desktop') + '</button></div><p class="desk-launcher-note">' + tr('Ambiente illustrativo nel browser. Appunti è uno strumento della demo: salva solo localmente.', 'Illustrative browser environment. Notes is a demo tool and saves only locally.') + '</p>';
  }
  function renderActivity() {
    return '<p class="desk-overlay-intro">' + tr('Solo le azioni compiute in questa demo, durante questa sessione.', 'Only actions performed in this demo during this session.') + '</p>' +
      (history.length ? '<ul class="desk-activity-list">' + history.map(function (entry) { return '<li class="desk-activity-item">' + svg(entry.key === 'app' ? 'app-' + entry.value : 'i-activity') + '<span>' + escapeText(notificationText(entry)) + '</span><time>' + new Date(entry.time).toLocaleTimeString(language === 'en' ? 'en-GB' : 'it-IT', { hour: '2-digit', minute: '2-digit' }) + '</time></li>'; }).join('') + '</ul>'
      : '<div class="desk-empty">' + svg('i-activity') + '<strong>' + tr('Il tuo spazio è tranquillo.', 'Your space is quiet.') + '</strong><p>' + tr('Apri un’app o cambia un’impostazione per iniziare.', 'Open an app or change a setting to get started.') + '</p></div>');
  }
  function renderOverlay() {
    if (!overlayType) return;
    one('#desk-overlay-title').textContent = ({ spaces: tr('I tuoi Spazi.', 'Your Spaces.'), launcher: tr('Tutto, a portata di mano.', 'Everything, within reach.'), activity: tr('Qui e ora.', 'Here and now.') })[overlayType];
    one('#desk-overlay-body').innerHTML = ({ spaces: renderSpaces, launcher: renderLauncher, activity: renderActivity })[overlayType]();
  }
  function openOverlay(type) {
    if (!initialized) init(); if (!initialized) return false;
    if (!overlayType) overlayReturnFocus = document.activeElement;
    overlayType = type; renderOverlay(); one('#desk-overlay').hidden = false; stage.dataset.overlay = 'open'; refreshWindows();
    one('#desk-overlay-close').focus({ preventScroll: true });
    one('.desk-dock-item[data-desk-command="launcher"]').setAttribute('aria-expanded', String(type === 'launcher'));
    return true;
  }
  function closeOverlay(restore) {
    if (!initialized || !overlayType) return;
    overlayType = null; one('#desk-overlay').hidden = true; delete stage.dataset.overlay; refreshWindows();
    one('.desk-dock-item[data-desk-command="launcher"]').setAttribute('aria-expanded', 'false');
    if (restore !== false && overlayReturnFocus && overlayReturnFocus.isConnected && !overlayReturnFocus.closest('[hidden]')) overlayReturnFocus.focus({ preventScroll: true });
  }
  function showSpaces() { return openOverlay('spaces'); }
  function showLauncher() { return openOverlay('launcher'); }
  function focusAppHeading(record) {
    record = record || windows[app]; if (!record || record.node.hidden) return;
    var heading = record.body.querySelector('h3') || (record.id === 'notes' ? record.body.querySelector('input') : null);
    if (heading) { if (heading.tagName !== 'INPUT') heading.tabIndex = -1; heading.focus({ preventScroll: true }); }
    else record.bar.focus({ preventScroll: true });
  }
  function command(id) {
    if (id === 'spaces') return showSpaces();
    if (id === 'launcher') return showLauncher();
    if (id === 'activity') return openOverlay('activity');
    if (id === 'cascade') return arrangeWindows();
    if (id === 'desktop') return showDesktop();
    if (id === 'save-note') return saveNote(true);
    if (id === 'export-note') return exportNote();
  }
  function delegatedClick(event) {
    var button = event.target.closest('button'); if (!button || !stage.contains(button)) return;
    var node = button.closest('.desk-window'), record = node ? windows[node.dataset.appWindow] : null;
    if (record) { useWindow(record); activate(record, false); }
    var keyboard = event.detail === 0, fromSearch = button.classList.contains('desk-search-result');
    if (button.id === 'desk-overlay-close') { closeOverlay(true); return; }
    if (button.dataset.windowAction) { if (button.dataset.windowAction === 'maximize') toggleMaximise(record); else closeWindow(button.dataset.windowAction === 'minimize', record); return; }
    if (button.dataset.demoApp) { var nested = Boolean(node) || Boolean(button.closest('.desk-overlay')); openApp(button.dataset.demoApp); if (nested && (keyboard || fromSearch) && activeApp !== 'search') focusAppHeading(windows[activeApp]); return; }
    if (button.dataset.deskFolder) { openFolder(button.dataset.deskFolder); if (keyboard || fromSearch) focusAppHeading(windows.files); return; }
    if (button.dataset.deskFile && sampleFiles[button.dataset.deskFile]) { file = button.dataset.deskFile; useWindow(windows.files); paintApp(false); body.scrollTop = 0; if (keyboard) focusAppHeading(windows.files); return; }
    if (button.hasAttribute('data-desk-back')) { file = null; useWindow(windows.files); paintApp(false); body.scrollTop = 0; if (keyboard) focusAppHeading(windows.files); return; }
    if (button.dataset.deskView) { view = button.dataset.deskView === 'list' ? 'list' : 'grid'; useWindow(windows.files); paintApp(false); var next = one('[data-desk-view="' + view + '"]'); if (next) next.focus({ preventScroll: true }); return; }
    if (button.dataset.deskAppearance) { setAppearance(button.dataset.deskAppearance); return; }
    if (button.dataset.deskWallpaper) { setWallpaper(button.dataset.deskWallpaper); return; }
    if (button.dataset.deskAccent) { setAccent(button.dataset.deskAccent); return; }
    if (button.dataset.deskProfile) { setProfile(button.dataset.deskProfile); return; }
    if (button.hasAttribute('data-desk-space')) { switchWorkspace(Number(button.dataset.deskSpace)); if (activeApp) focusAppHeading(windows[activeApp]); else one('#desk-spaces-toggle').focus({ preventScroll: true }); return; }
    if (button.hasAttribute('data-desk-move-space')) { moveActiveToSpace(Number(button.dataset.deskMoveSpace)); return; }
    if (button.dataset.deskCommand) { command(button.dataset.deskCommand); return; }
    if (button.id === 'desk-opaque-toggle') { userOpaque = !(userOpaque || profile === 'eco'); if (profile === 'eco' && !userOpaque) setProfile('balanced'); updateMaterial(); return; }
    if (button.id === 'desk-motion-toggle') { reduced = !(reduced || profile === 'eco'); if (profile === 'eco' && !reduced) setProfile('balanced'); updateMaterial(); }
  }
  function handleKeys(event) {
    if (overlayType) {
      if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); closeOverlay(true); return; }
      if (event.key === 'Tab') {
        var focusables = Array.from(one('#desk-overlay').querySelectorAll('button:not(:disabled),input,[tabindex="0"]'));
        if (focusables.length) {
          var first = focusables[0], last = focusables[focusables.length - 1];
          if (event.shiftKey && (document.activeElement === first || !one('#desk-overlay').contains(document.activeElement))) { event.preventDefault(); last.focus(); }
          else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
        }
      }
      return;
    }
    var node = event.target.closest('.desk-window'), record = node ? windows[node.dataset.appWindow] : null;
    if (record) useWindow(record);
    if (record && event.target === record.bar && ['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Home'].indexOf(event.key) >= 0) {
      if (record.maximized || compact) return;
      event.preventDefault(); var step = event.shiftKey ? 30 : 10;
      if (event.key === 'Home') record.offset = { x: 0, y: 0 };
      if (event.key === 'ArrowLeft') record.offset.x -= step; if (event.key === 'ArrowRight') record.offset.x += step;
      if (event.key === 'ArrowUp') record.offset.y -= step; if (event.key === 'ArrowDown') record.offset.y += step;
      commitOffset(record); clampWindow(record); return;
    }
    if (event.target.id === 'desk-search-input') {
      var results = all('.desk-search-result');
      if (event.key === 'Enter' && results.length) { event.preventDefault(); results[0].click(); }
      if (event.key === 'ArrowDown' && results.length) { event.preventDefault(); results[0].focus(); }
    } else if (event.target.classList.contains('desk-search-result')) {
      var buttons = all('.desk-search-result'), index = buttons.indexOf(event.target);
      if (event.key === 'ArrowDown') { event.preventDefault(); buttons[(index + 1) % buttons.length].focus(); }
      if (event.key === 'ArrowUp') { event.preventDefault(); if (index === 0) one('#desk-search-input').focus(); else buttons[index - 1].focus(); }
    }
  }
  function updateClock() {
    if (!initialized || document.hidden || !isVisible) return;
    var now = new Date(), time = now.toLocaleTimeString(language === 'en' ? 'en-GB' : 'it-IT', { hour: '2-digit', minute: '2-digit' });
    one('#desk-clock-menu').textContent = time; one('#desk-clock-large').textContent = time;
    one('#desk-clock-date').textContent = now.toLocaleDateString(language === 'en' ? 'en-GB' : 'it-IT', { weekday: 'long', day: 'numeric', month: 'long' });
    one('#desk-clock-menu').dateTime = now.toISOString(); one('#desk-clock-large').dateTime = now.toISOString();
  }
  function rescheduleClock() {
    clearTimeout(clockTimer); if (!initialized || document.hidden || !isVisible) return;
    updateClock(); clockTimer = setTimeout(rescheduleClock, 60000 - (Date.now() % 60000) + 10);
  }
  function reset() {
    if (!initialized) init(); if (!initialized) return;
    closeOverlay(false);
    if (noteState === 'dirty') saveNote(false);
    folder = 'home'; file = null; view = 'grid'; searchTerm = ''; userOpaque = false; reduced = false;
    workspace = 0; activeApp = 'files';
    Object.values(windows).forEach(function (record) {
      record.open = record.id === 'files'; record.minimized = false; record.maximized = false; record.workspace = 0; record.offset = { x: 0, y: 0 }; record.size = null;
      record.node.dataset.maximized = 'false'; record.node.removeAttribute('style'); commitOffset(record); updateWindowLabels(record);
    });
    setAccent('violet'); setAppearance('pearl'); setWallpaper('prism'); setProfile('balanced', true);
    useWindow(windows.files); paintApp(false); activate(windows.files, false);
    history = []; clearTimeout(islandTimer); one('#desk-island-text').textContent = 'Prism Playground'; one('#desk-island').dataset.notice = 'false'; one('#desk-island-badge').hidden = true;
    // Reset restores the playground layout. Saved and unsaved note content is retained.
  }
  function init(options) {
    if (initialized) return;
    stage = document.getElementById('desktop-demo'); if (!stage) return;
    toast = one('#desk-toast'); if (!one('#desk-window')) return;
    initialized = true; options = options || {}; language = options.language === 'en' ? 'en' : language;
    reduced = false; loadNote(); createWindow('files'); activeApp = 'files';
    stage.addEventListener('click', delegatedClick);
    stage.addEventListener('input', function (event) {
      if (event.target.id === 'desk-search-input') { searchTerm = event.target.value; filterSearch(); }
      if (event.target.id === 'desk-note-title' || event.target.id === 'desk-note-text') {
        note.title = one('#desk-note-title').value.slice(0, 120); note.text = one('#desk-note-text').value.slice(0, 50000);
        noteState = 'dirty'; updateNoteStatus(); clearTimeout(noteSaveTimer); noteSaveTimer = setTimeout(function () { saveNote(false); }, 600);
      }
    });
    stage.addEventListener('keydown', handleKeys);
    stage.addEventListener('pointerdown', beginDrag); stage.addEventListener('pointermove', moveDrag); stage.addEventListener('pointerup', endDrag); stage.addEventListener('pointercancel', endDrag);
    stage.addEventListener('focusin', function (event) {
      var node = event.target.closest('.desk-window'); if (!node || overlayType) return;
      var record = windows[node.dataset.appWindow]; if (record && activeApp !== record.id) activate(record, false);
    });
    if ('ResizeObserver' in window) new ResizeObserver(function () { requestAnimationFrame(function () { refreshWindows(); Object.values(windows).forEach(clampWindow); }); }).observe(stage);
    if ('MutationObserver' in window) new MutationObserver(updateMaterial).observe(document.documentElement, { attributes: true, attributeFilter: ['data-motion'] });
    matchMedia('(prefers-reduced-motion: reduce)').addEventListener('change', updateMaterial);
    if ('IntersectionObserver' in window) new IntersectionObserver(function (entries) { isVisible = entries[0].isIntersecting; rescheduleClock(); }, { threshold: 0 }).observe(stage);
    document.addEventListener('visibilitychange', function () { if (document.hidden && noteState === 'dirty') saveNote(false); rescheduleClock(); });
    window.addEventListener('pagehide', function () { if (noteState === 'dirty') saveNote(false); });
    document.addEventListener('aether-wallpaper', function (event) { if (event.detail) setWallpaper(event.detail, true); });
    one('#desk-wallpaper-image').addEventListener('error', function () { this.hidden = true; stage.dataset.externalWallpaper = 'false'; });
    setAppearance(options.appearance || appearance, true); setWallpaper(wallpaperSource || wallpaper, true); setLanguage(language); setProfile(profile, true); refreshWindows(); rescheduleClock();
  }
  window.AetherDesktop = Object.freeze({
    init: init, setLanguage: setLanguage, setAppearance: setAppearance, openApp: openApp, reset: reset,
    showSpaces: showSpaces, showLauncher: showLauncher, switchWorkspace: switchWorkspace,
    setWallpaper: setWallpaper, arrangeWindows: arrangeWindows, showDesktop: showDesktop,
    closeOverlay: function () { closeOverlay(true); }
  });
})();
