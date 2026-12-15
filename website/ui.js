(function () {
  'use strict';
  const root = document.documentElement;
  const $ = selector => document.querySelector(selector);
  const $$ = selector => Array.from(document.querySelectorAll(selector));
  const readPreference = key => { try { return localStorage.getItem(key); } catch { return null; } };
  const savePreference = (key, value) => { try { localStorage.setItem(key, value); } catch { /* Optional preferences never block the UI. */ } };
  const reducedQuery = matchMedia('(prefers-reduced-motion: reduce)');
  const finePointer = matchMedia('(hover: hover) and (pointer: fine)');
  let language = readPreference('aether-lang') === 'en' ? 'en' : 'it';
  let siteTheme = readPreference('aether-site-theme-v2') === 'dark' ? 'dark' : 'light';
  let motionPreference = readPreference('aether-site-motion-v2') !== 'off';
  let appearance = 'pearl';
  let menuOpen = false;
  let searchReturnFocus = null;
  let demoReturnFocus = null;
  let scrollFrame = 0;
  let tiltFrame = 0;
  let heroVisible = true;
  let motion = motionPreference && !reducedQuery.matches;
  let tourStep = -1;
  const hero = $('#hero-stage');
  const design = $('#design');
  const demo = $('#desktop-demo');
  const demoDialog = $('#demo-dialog');
  const searchDialog = $('#search-dialog');
  const searchInput = $('#site-search');
  const tr = (it, en) => language === 'en' ? en : it;

  function updateThemeLabel() {
    const button = $('#theme-toggle');
    const text = siteTheme === 'dark' ? tr('Attiva tema chiaro', 'Use light theme') : tr('Attiva tema scuro', 'Use dark theme');
    button.setAttribute('aria-label', text);
    button.title = text;
    button.setAttribute('aria-pressed', String(siteTheme === 'dark'));
  }
  function setSiteTheme(value) {
    siteTheme = value === 'dark' ? 'dark' : 'light';
    root.dataset.theme = siteTheme;
    $('meta[name="theme-color"]').content = siteTheme === 'dark' ? '#121219' : '#f6f5fb';
    savePreference('aether-site-theme-v2', siteTheme);
    updateThemeLabel();
  }
  function updateMotion() {
    motion = motionPreference && !reducedQuery.matches;
    root.dataset.motion = motion ? 'on' : 'off';
    $('#motion-toggle').setAttribute('aria-pressed', String(motion));
    $('#motion-toggle').textContent = reducedQuery.matches
      ? tr('Movimenti ridotti dal sistema', 'System reduced motion')
      : motion ? tr('Animazioni attive', 'Motion on') : tr('Animazioni ridotte', 'Reduced motion');
    $('#motion-toggle').title = reducedQuery.matches
      ? tr('Il sito rispetta la preferenza di accessibilità del dispositivo.', 'The website respects your device accessibility setting.')
      : tr('Attiva o riduci le animazioni del sito', 'Enable or reduce website motion');
    if (!motion) {
      hero.style.removeProperty('--tilt-x');
      hero.style.removeProperty('--tilt-y');
      hero.style.removeProperty('--hero-shift');
    }
  }
  function updateMenuLabel() {
    const button = $('#menu-toggle');
    button.setAttribute('aria-expanded', String(menuOpen));
    button.setAttribute('aria-label', menuOpen ? tr('Chiudi menu', 'Close menu') : tr('Apri menu', 'Open menu'));
  }
  function setMenu(value) {
    menuOpen = Boolean(value);
    $('#main-nav').classList.toggle('open', menuOpen);
    updateMenuLabel();
  }
  function setLanguage(next) {
    language = next === 'en' ? 'en' : 'it';
    root.lang = language;
    root.dataset.lang = language;
    savePreference('aether-lang', language);
    $$('[data-it][data-en]').forEach(node => { node.textContent = node.dataset[language]; });
    $$('[data-label-it][data-label-en]').forEach(node => node.setAttribute('aria-label', node.dataset[language === 'en' ? 'labelEn' : 'labelIt']));
    $$('[data-placeholder-it][data-placeholder-en]').forEach(node => node.placeholder = node.dataset[language === 'en' ? 'placeholderEn' : 'placeholderIt']);
    $('#language-toggle').textContent = language === 'it' ? 'EN' : 'IT';
    $('#language-toggle').setAttribute('aria-label', language === 'it' ? 'Switch to English' : 'Passa all’italiano');
    document.title = tr('Aether OS — Il tuo spazio. Una nuova prospettiva.', 'Aether OS — Your space. A new perspective.');
    const description = tr('Scopri Aether OS: il desktop Linux basato su Debian, con un design originale, applicazioni native e la libertà di sentirlo tuo. Esplora la demo interattiva.', 'Discover Aether OS: a Debian-based Linux desktop with original design, native apps and the freedom to make it yours. Explore the interactive demo.');
    $('meta[name="description"]').content = description;
    $('meta[property="og:locale"]').content = language === 'it' ? 'it_IT' : 'en_GB';
    $('meta[property="og:title"]').content = document.title;
    $('meta[property="og:description"]').content = description;
    updateThemeLabel();
    updateMenuLabel();
    updateMotion();
    if (window.AetherDesktop) window.AetherDesktop.setLanguage(language);
    if (window.AetherReleases) window.AetherReleases.setLanguage(language);
    if (window.AetherStudio) window.AetherStudio.setLanguage(language);
    if (window.AetherGallery) window.AetherGallery.setLanguage(language);
    if (window.AetherHub) window.AetherHub.setLanguage(language);
    if (tourStep >= 0) paintTour();
    if (searchDialog.open) renderSearch();
  }
  function syncAppearance(value) {
    appearance = ['pearl', 'midnight', 'oled'].includes(value) ? value : 'pearl';
    $$('[data-appearance-select]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.appearanceSelect === appearance)));
  }
  function setAppearance(value) {
    syncAppearance(value);
    if (window.AetherDesktop) window.AetherDesktop.setAppearance(appearance);
  }
  function scrollToSection(id) {
    setMenu(false);
    const element = document.getElementById(id);
    if (element) element.scrollIntoView({ behavior: motion ? 'smooth' : 'auto', block: 'start' });
  }
  function openApp(app) {
    if (window.AetherDesktop) window.AetherDesktop.openApp(app);
    if (!demoDialog.open) scrollToSection('experience');
  }
  function setChapter(value) {
    const chapter = Math.max(0, Math.min(2, Number(value) || 0));
    design.dataset.chapter = String(chapter);
    $$('[data-chapter-select]').forEach(button => button.setAttribute('aria-pressed', String(Number(button.dataset.chapterSelect) === chapter)));
  }
  $$('[data-chapter-select]').forEach(button => button.addEventListener('click', () => {
    setChapter(button.dataset.chapterSelect);
    if (matchMedia('(min-width: 761px)').matches) {
      const chapter = document.querySelector('[data-story="' + button.dataset.chapterSelect + '"]');
      chapter.scrollIntoView({ block: 'center', behavior: motion ? 'smooth' : 'auto' });
    }
  }));

  function openDemo() {
    if (!demo || !demoDialog.showModal) { scrollToSection('experience'); return; }
    if (demoDialog.open) return;
    demoReturnFocus = document.activeElement;
    $('#dialog-desktop').append(demo);
    document.body.classList.add('dialog-open');
    demoDialog.showModal();
    $('#demo-close').focus({ preventScroll: true });
  }
  function closeDemo() { if (demoDialog.open) demoDialog.close(); }
  demoDialog.addEventListener('close', () => {
    tourStep = -1;
    $('#demo-tour').hidden = true;
    demoDialog.classList.remove('has-tour');
    $('#desktop-home').append(demo);
    document.body.classList.remove('dialog-open');
    if (demoReturnFocus && demoReturnFocus.isConnected) demoReturnFocus.focus({ preventScroll: true });
  });
  $('#demo-expand').addEventListener('click', openDemo);
  $('#demo-close').addEventListener('click', closeDemo);
  const tour = [
    {title:['Tutto parte da uno spazio.','It starts with a space.'],text:['Esplora File. Le finestre restano aperte mentre passi alle altre app.','Explore Files. Windows stay open while you switch to other apps.'],run:()=>window.AetherDesktop.openApp('files')},
    {title:['La tua atmosfera.','Your atmosphere.'],text:['Pearl, Midnight, OLED. Prova gli accenti e le superfici in Control.','Pearl, Midnight, OLED. Try accents and surfaces in Control.'],run:()=>{setAppearance('midnight');window.AetherDesktop.openApp('control');}},
    {title:['Un’idea da tenere.','An idea to keep.'],text:['Scrivi negli Appunti. Il testo resta in questo browser ed è esportabile.','Write in Notes. Text stays in this browser and can be exported.'],run:()=>window.AetherDesktop.openApp('notes')},
    {title:['Ogni attività, al suo posto.','Every activity in its place.'],text:['Gli Spazi organizzano le finestre della demo. Scegli come lavorare.','Spaces organize demo windows. Choose how you work.'],run:()=>{if(window.AetherDesktop.showSpaces)window.AetherDesktop.showSpaces();}}
  ];
  function paintTour(){
    const step=tour[tourStep];if(!step)return;
    $('#demo-tour-count').textContent=(tourStep+1)+' / '+tour.length;
    $('#demo-tour-title').textContent=step.title[language==='en'?1:0];
    $('#demo-tour-text').textContent=step.text[language==='en'?1:0];
    $('#demo-tour-prev').disabled=tourStep===0;
    $('#demo-tour-next').textContent=tourStep===tour.length-1?tr('Esplora liberamente','Explore freely'):tr('Continua','Continue');
    $('#demo-tour-prev').textContent=tr('Indietro','Back');
  }
  function stopTour(){tourStep=-1;$('#demo-tour').hidden=true;demoDialog.classList.remove('has-tour');$('#demo-close').focus({preventScroll:true});}
  function advanceTour(next){if(!window.AetherDesktop)return;if(next>=tour.length){stopTour();return;}tourStep=Math.max(0,next);paintTour();tour[tourStep].run();}
  $('#demo-tour-start').addEventListener('click',()=>{openDemo();if(!demoDialog.open)return;$('#demo-tour').hidden=false;demoDialog.classList.add('has-tour');advanceTour(0);$('#demo-tour-next').focus({preventScroll:true});});
  $('#demo-tour-prev').addEventListener('click',()=>advanceTour(tourStep-1));
  $('#demo-tour-next').addEventListener('click',()=>advanceTour(tourStep+1));
  $('#demo-tour-stop').addEventListener('click',stopTour);
  demoDialog.addEventListener('click', event => { if (event.target === demoDialog) { const r = demoDialog.getBoundingClientRect(); if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) closeDemo(); } });
  $('#demo-reset').addEventListener('click', () => { if (window.AetherDesktop) window.AetherDesktop.reset(); syncAppearance('pearl'); });
  $$('[data-appearance-select]').forEach(button => button.addEventListener('click', () => setAppearance(button.dataset.appearanceSelect)));
  document.addEventListener('aether-appearance', event => { if (event.detail) syncAppearance(event.detail.appearance); });
  $$('[data-open-demo]').forEach(button => button.addEventListener('click', () => openApp(button.dataset.openDemo)));

  const commands = [
    { id: 'experience', it: 'Esplora la demo', en: 'Explore the demo', type: ['Esperienza', 'Experience'], words: 'desktop prova playground experience esperienza', run: () => scrollToSection('experience') },
    { id: 'download', it: 'Scarica Aether OS', en: 'Download Aether OS', type: ['Download', 'Download'], words: 'iso release scarica download installa', run: () => scrollToSection('download') },
    { id: 'design', it: 'Scopri Prism', en: 'Discover Prism', type: ['Design', 'Design'], words: 'prism vetro glass design vds materiali', run: () => scrollToSection('design') },
    { id: 'files', it: 'Apri Aether File', en: 'Open Aether File', type: ['Demo app', 'Demo app'], words: 'file files cartelle folders documenti document', run: () => openApp('files') },
    { id: 'control', it: 'Apri Aether Control', en: 'Open Aether Control', type: ['Demo app', 'Demo app'], words: 'control settings impostazioni tema theme aspetto', run: () => openApp('control') },
    { id: 'power', it: 'Apri Aether Power', en: 'Open Aether Power', type: ['Demo app', 'Demo app'], words: 'power energia risparmio energy batteria', run: () => openApp('power') },
    { id: 'pearl', it: 'Tema Pearl nella demo', en: 'Pearl theme in the demo', type: ['Aspetto', 'Appearance'], words: 'tema theme pearl chiaro light', run: () => { setAppearance('pearl'); scrollToSection('experience'); } },
    { id: 'midnight', it: 'Tema Midnight nella demo', en: 'Midnight theme in the demo', type: ['Aspetto', 'Appearance'], words: 'tema theme midnight scuro dark', run: () => { setAppearance('midnight'); scrollToSection('experience'); } },
    { id: 'oled', it: 'Tema OLED nella demo', en: 'OLED theme in the demo', type: ['Aspetto', 'Appearance'], words: 'tema theme oled nero black', run: () => { setAppearance('oled'); scrollToSection('experience'); } },
    { id: 'resources', it: 'Guide e domande frequenti', en: 'Guides and frequently asked questions', type: ['Risorse', 'Resources'], words: 'faq aiuto guida guide risorse help', run: () => scrollToSection('resources') },
    { id: 'gallery', it: 'Galleria delle app native', en: 'Native app gallery', type: ['Galleria', 'Gallery'], words: 'galleria gallery screenshot foto immagini native qt note', run: () => scrollToSection('gallery') },
    { id: 'studio', it: 'Wallpaper Studio · sfondi 4K', en: 'Wallpaper Studio · 4K wallpapers', type: ['Personalizzazione', 'Customization'], words: 'wallpaper sfondo sfondi download immagine studio atmosfera', run: () => scrollToSection('studio') },
    { id: 'install', it: 'Guida interattiva all’installazione', en: 'Interactive installation guide', type: ['Guida', 'Guide'], words: 'installazione installa usb windows mac linux virtuale vm', run: () => { if(window.AetherHub) window.AetherHub.open('install'); } },
    { id: 'roadmap', it: 'Roadmap e stato dello sviluppo', en: 'Roadmap and development status', type: ['Progetto', 'Project'], words: 'roadmap aurora infinity nexus futuro stato', run: () => { if(window.AetherHub) window.AetherHub.open('roadmap'); } },
    { id: 'hardware', it: 'Compatibilità hardware', en: 'Hardware compatibility', type: ['Supporto', 'Support'], words: 'hardware compatibilita driver supporto pc portatile', run: () => { if(window.AetherHub) window.AetherHub.open('hardware'); } },
    { id: 'notes', it: 'Apri Appunti nella demo', en: 'Open Notes in the demo', type: ['Demo app', 'Demo app'], words: 'notes appunti note testo scrivere', run: () => openApp('notes') },
    { id: 'project', it: 'Conosci il progetto', en: 'Meet the project', type: ['Progetto', 'Project'], words: 'progetto project open source linux debian', run: () => scrollToSection('project') }
  ];
  const normalize = text => String(text).toLocaleLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  function matchingCommands() {
    const query = normalize(searchInput.value.trim());
    return commands.filter(command => !query || normalize(command.it + ' ' + command.en + ' ' + command.words).includes(query)).slice(0, 7);
  }
  function renderSearch() {
    const container = $('#search-results');
    container.replaceChildren();
    const matches = matchingCommands();
    if (!matches.length) {
      const message = document.createElement('p');
      message.className = 'search-empty';
      message.textContent = tr('Nessun risultato. Prova “tema”, “file” o “download”.', 'No results. Try “theme”, “files” or “download”.');
      container.append(message);
      return;
    }
    matches.forEach(command => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'search-result';
      button.dataset.command = command.id;
      const title = document.createElement('span');
      title.textContent = command[language];
      const type = document.createElement('small');
      type.textContent = command.type[language === 'en' ? 1 : 0];
      button.append(title, type);
      button.addEventListener('click', () => { closeSearch(); command.run(); });
      container.append(button);
    });
  }
  function openSearch() {
    if (searchDialog.open) return;
    // Global navigation replaces the current content dialog, so a destination
    // cannot remain hidden behind the Resource Center or the image gallery.
    if (window.AetherHub && window.AetherHub.close) window.AetherHub.close();
    const galleryDialog = $('#gallery-dialog');
    if (galleryDialog && galleryDialog.open) galleryDialog.close();
    if (!searchDialog.showModal) { scrollToSection('resources'); return; }
    setMenu(false);
    searchReturnFocus = document.activeElement;
    searchInput.value = '';
    renderSearch();
    document.body.classList.add('dialog-open');
    searchDialog.showModal();
    searchInput.focus({ preventScroll: true });
  }
  function closeSearch() { if (searchDialog.open) searchDialog.close(); }
  searchDialog.addEventListener('close', () => {
    document.body.classList.remove('dialog-open');
    if (searchReturnFocus && searchReturnFocus.isConnected) searchReturnFocus.focus({ preventScroll: true });
  });
  searchDialog.addEventListener('click', event => {
    if (event.target !== searchDialog) return;
    const r = searchDialog.getBoundingClientRect();
    if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) closeSearch();
  });
  $$('.search-toggle').forEach(button => button.addEventListener('click', openSearch));
  $('#search-close').addEventListener('click', closeSearch);
  searchInput.addEventListener('input', renderSearch);
  searchDialog.addEventListener('keydown', event => {
    const items = $$('.search-result');
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      if (!items.length) return;
      event.preventDefault();
      const index = items.indexOf(document.activeElement);
      const step = event.key === 'ArrowDown' ? 1 : -1;
      const next = index === -1 ? (step === 1 ? 0 : items.length - 1) : (index + step + items.length) % items.length;
      items[next].focus();
    } else if (event.key === 'Enter' && document.activeElement === searchInput && items[0]) {
      event.preventDefault();
      items[0].click();
    }
  });
  document.addEventListener('keydown', event => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
      if (event.defaultPrevented) return;
      event.preventDefault();
      if (demoDialog.open) { if (window.AetherDesktop) window.AetherDesktop.openApp('search'); }
      else if (searchDialog.open) closeSearch();
      else openSearch();
    }
    if (event.key === 'Escape' && menuOpen) { setMenu(false); $('#menu-toggle').focus(); }
  });
  $('#theme-toggle').addEventListener('click', () => setSiteTheme(siteTheme === 'dark' ? 'light' : 'dark'));
  $('#language-toggle').addEventListener('click', () => setLanguage(language === 'it' ? 'en' : 'it'));
  $('#motion-toggle').addEventListener('click', () => { motionPreference = !motionPreference; savePreference('aether-site-motion-v2', motionPreference ? 'on' : 'off'); updateMotion(); });
  reducedQuery.addEventListener('change', updateMotion);
  $('#menu-toggle').addEventListener('click', () => setMenu(!menuOpen));
  $$('#main-nav a').forEach(link => link.addEventListener('click', () => setMenu(false)));
  document.addEventListener('click', event => { if (menuOpen && !$('#site-header').contains(event.target)) setMenu(false); });
  $('#site-header').addEventListener('focusout', event => { if (menuOpen && event.relatedTarget && !$('#site-header').contains(event.relatedTarget)) setMenu(false); });

  function updateScroll() {
    scrollFrame = 0;
    const scrollable = document.documentElement.scrollHeight - innerHeight;
    root.style.setProperty('--reading', scrollable > 0 ? Math.max(0, Math.min(1, scrollY / scrollable)).toFixed(4) : '0');
    $('#site-header').classList.toggle('scrolled', scrollY > 30);
    if (motion && heroVisible && innerWidth > 760) hero.style.setProperty('--hero-shift', Math.min(50, scrollY * .13) + 'px');
  }
  function requestScrollUpdate() { if (!scrollFrame) scrollFrame = requestAnimationFrame(updateScroll); }
  window.addEventListener('scroll', requestScrollUpdate, { passive: true });
  window.addEventListener('resize', () => { requestScrollUpdate(); if (innerWidth > 760 && menuOpen) setMenu(false); }, { passive: true });
  hero.addEventListener('pointermove', event => {
    if (!motion || !finePointer.matches || innerWidth <= 760 || !heroVisible) return;
    const rect = hero.getBoundingClientRect();
    const x = (event.clientX - rect.left) / rect.width - .5;
    const y = (event.clientY - rect.top) / rect.height - .5;
    if (tiltFrame) cancelAnimationFrame(tiltFrame);
    tiltFrame = requestAnimationFrame(() => { hero.style.setProperty('--tilt-y', (x * 5).toFixed(2) + 'deg'); hero.style.setProperty('--tilt-x', (-y * 4).toFixed(2) + 'deg'); tiltFrame = 0; });
  });
  hero.addEventListener('pointerleave', () => { if (tiltFrame) cancelAnimationFrame(tiltFrame); hero.style.setProperty('--tilt-x', '0deg'); hero.style.setProperty('--tilt-y', '0deg'); });

  if ('IntersectionObserver' in window) {
    const revealObserver = new IntersectionObserver(entries => {
      entries.forEach(entry => { if (entry.isIntersecting) { if (motion) entry.target.classList.add('revealed'); revealObserver.unobserve(entry.target); } });
    }, { threshold: .12 });
    $$('.reveal').forEach(element => revealObserver.observe(element));
    const chapterObserver = new IntersectionObserver(entries => {
      if (innerWidth <= 760) return;
      const visible = entries.filter(entry => entry.isIntersecting).sort((a, b) => b.intersectionRatio - a.intersectionRatio);
      if (visible[0]) setChapter(visible[0].target.dataset.story);
    }, { rootMargin: '-25% 0px -25% 0px', threshold: [0, .2, .5] });
    $$('[data-story]').forEach(element => chapterObserver.observe(element));
    const heroObserver = new IntersectionObserver(entries => { heroVisible = entries[0].isIntersecting; }, { threshold: 0 });
    heroObserver.observe(hero);
    const navObserver = new IntersectionObserver(entries => {
      const visible = entries.filter(entry => entry.isIntersecting);
      if (!visible.length) return;
      const id = visible[visible.length - 1].target.id;
      root.dataset.atmosphere = id;
      $$('#main-nav a').forEach(link => { if (link.hash === '#' + id) link.setAttribute('aria-current', 'true'); else link.removeAttribute('aria-current'); });
    }, { rootMargin: '-15% 0px -65% 0px', threshold: 0 });
    ['design', 'experience', 'studio', 'gallery', 'project', 'hub', 'resources', 'home', 'download'].forEach(id => navObserver.observe(document.getElementById(id)));
  }
  if (window.AetherDesktop) window.AetherDesktop.init({ language: language, appearance: appearance });
  if (window.AetherStudio) window.AetherStudio.init({language: language});
  if (window.AetherGallery) window.AetherGallery.init({language: language});
  if (window.AetherHub) window.AetherHub.init({language: language});
  setSiteTheme(siteTheme);
  setLanguage(language);
  syncAppearance(appearance);
  updateScroll();
  if (window.AetherReleases) window.AetherReleases.init(language);
})();
