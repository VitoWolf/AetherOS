/* Aether Resource Center · RC4 baseline and Aurora development preview, 15 December 2026.
 * Dependencies: none. Inline hub.html, hub.css and this script in index.html.
 * API: AetherHub.init({language:'it'}), setLanguage('en'), open('install'), close().
 * All search and preparation happen locally. GitHub reports are drafts opened
 * by the visitor; this module never submits a report or collects hardware data.
 */
(function () {
  'use strict';
  const REPO = 'https://github.com/VitoWolf/AetherOS';
  const DOC = REPO + '/blob/550a62dd6e8f7e6b36eac3e13c5b037afb3db7ad/';
  const AURORA = REPO + '/blob/2db47f465648ad401562f63d143c62162b63ddc6/';
  const QUALIFIED = REPO + '/blob/90710f20c962a0919bfeee31fc0668edf006765f/';
  const SOURCES = {
    qualified: { name: ['Qualifica RC4 · ISO e aggiornamenti in VM', 'RC4 qualification · ISO and updates in VM'], url: QUALIFIED + 'docs/releases/RC4-QUALIFICATION.it.md' },
    aurora: { name: ['Stato e collaudo Aurora', 'Aurora status and validation'], url: AURORA + 'docs/AURORA-STATUS.it.md' },
    spaces: { name: ['Spaces e ricerca nativi', 'Native Spaces and search'], url: AURORA + 'docs/SPACES.it.md' },
    assistant: { name: ['Assistente locale opzionale', 'Optional local assistant'], url: AURORA + 'docs/ASSISTANT.it.md' },
    quick: { name: ['Guida rapida RC4', 'RC4 getting started guide'], url: QUALIFIED + 'docs/QUICKSTART.it.md' },
    features: { name: ['Funzioni e limiti RC4', 'RC4 features and limitations'], url: DOC + 'docs/FEATURES.it.md' },
    upgrade: { name: ['Aggiornamento RC4', 'RC4 upgrade guide'], url: QUALIFIED + 'docs/RC4-UPGRADE.it.md' },
    power: { name: ['Energia e metodologia', 'Power and measurement method'], url: DOC + 'system/README.md' },
    api: { name: ['API e diagnostica', 'API and diagnostics'], url: DOC + 'system/API.md' },
    recovery: { name: ['Guida al ripristino', 'Recovery guide'], url: DOC + 'system/RECOVERY.md' },
    rc3: { name: ['Rapporto storico RC3', 'Historical RC3 test report'], url: DOC + 'docs/RC3-COLLAUDO.it.md' },
    rc1: { name: ['Rapporto storico RC1', 'Historical RC1 test report'], url: DOC + 'docs/QA.it.md' },
    design: { name: ['Design Aether', 'Aether design'], url: DOC + 'docs/DESIGN.it.md' },
    build: { name: ['Ricostruire la ISO', 'Build the ISO'], url: DOC + 'docs/BUILD.it.md' },
    overview: { name: ['Il progetto Aether', 'The Aether project'], url: DOC + 'README.md' },
    rufus: { name: ['Rufus ufficiale', 'Official Rufus website'], url: 'https://rufus.ie/' },
    etcher: { name: ['Etcher ufficiale', 'Official Etcher website'], url: 'https://etcher.io/' },
    shasum: { name: ['Manuale shasum', 'shasum manual'], url: 'https://perldoc.perl.org/shasum' },
    filehash: { name: ['Get-FileHash · Microsoft', 'Get-FileHash · Microsoft'], url: 'https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/get-filehash?view=powershell-5.1' }
  };
  const PANELS = ['install', 'help', 'roadmap', 'hardware', 'lab', 'apps', 'community'];
  const CATEGORIES = { all: ['Tutte', 'All'], start: ['Primi passi', 'Getting started'], system: ['Sistema', 'System'], apps: ['App e desktop', 'Apps & desktop'] };
  const DOCS = [
    {"id": "aurora-notes", "category": "apps", "title": ["Le mie Note rimangono sul computer?", "Do my Notes stay on the computer?"], "summary": ["Scrittura locale, ricerca e archivio nella nuova app nativa Aurora.", "Local writing, search and archive in the new native Aurora app."], "keywords": "aurora note notes scrittura testo markdown locale privacy archive ricerca", "paragraphs": [["Aether Note è una nuova applicazione Qt dell’anteprima di sviluppo Aurora. Salva le note localmente, permette di cercarle, metterle in evidenza e archiviarle. Importazione ed esportazione permettono di spostare i tuoi testi.", "Aether Notes is a new Qt application in the Aurora development preview. It saves notes locally and lets you search, pin and archive them. Import and export let you move your text."], ["Le Note native e gli Appunti della demo web hanno archivi separati. La demo salva solo in questo browser; non sincronizza le note del sistema e non richiede un account.", "Native Notes and the web demo use separate storage. The demo only saves in this browser; it does not sync system notes or require an account."]], "sources": ["aurora"], "action": "apps"},
    {"id": "aurora-health", "category": "system", "title": ["Che cosa controlla Salute?", "What does Health check?"], "summary": ["Segnali reali, raccomandazioni spiegabili e report locale da rivedere.", "Real signals, explainable recommendations and a local report to review."], "keywords": "aurora salute health intelligence diagnostica privacy consumo smart locale", "paragraphs": [["Il pannello Salute di Aurora interpreta segnali locali tramite regole esplicite. Un sensore o un servizio assente viene indicato come non disponibile: non viene inventato un valore. La raccolta passiva può essere avviata e annullata dall’utente.", "Aurora Health interprets local signals using explicit rules. A missing sensor or service is shown as unavailable: no value is invented. Passive collection can be started and cancelled by the user."], ["Il report esportabile conserva le misure e le condizioni del controllo e omette nomi account, percorsi personali e contenuti dei log. Rivedi comunque il file prima di condividerlo. La diagnosi non applica correzioni automaticamente.", "The exportable report keeps measurements and check conditions while omitting account names, personal paths and log contents. Review the file before sharing it. Diagnostics do not apply fixes automatically."]], "sources": ["aurora"], "action": "lab"},
    {"id": "aurora-spaces", "category": "apps", "title": ["Come funzionano gli Spazi nativi?", "How do native Spaces work?"], "summary": ["Desktop virtuali e ricerca collegati a KWin e KRunner.", "Virtual desktops and search connected to KWin and KRunner."], "keywords": "aurora spaces spazi desktop virtuali overview spotlight krunner ricerca", "paragraphs": [["Il componente Spaces di Aurora usa le interfacce del desktop Plasma per leggere gli spazi disponibili, cambiarli, crearli e rinominarli. Panoramica e ricerca aprono le funzioni reali di KWin e KRunner nella sessione grafica.", "Aurora Spaces uses Plasma desktop interfaces to read available spaces, switch, create and rename them. Overview and search open actual KWin and KRunner functions in the graphical session."], ["Una sessione non compatibile o un servizio assente produce uno stato non disponibile. Gli Spazi nel sito organizzano soltanto le finestre della demo web.", "An incompatible session or missing service results in an unavailable state. Spaces on this website only organize web demo windows."]], "sources": ["spaces", "aurora"], "action": "apps"},
    {"id": "aurora-assistant", "category": "system", "title": ["L’assistente usa un servizio cloud?", "Does the assistant use a cloud service?"], "summary": ["Un collegamento opzionale al motore locale, disattivato finché non lo scegli.", "An optional connection to a local engine, inactive until you choose it."], "keywords": "aurora assistente ai ollama locale privacy modello cloud intelligence", "paragraphs": [["L’integrazione Aurora richiede Ollama e un modello locale già presenti sul computer. Solo dopo un’azione e un consenso espliciti invia il testo digitato al servizio locale. Non scarica modelli e non configura un fornitore cloud.", "Aurora integration requires Ollama and a local model already present on the computer. It sends typed text to the local service only after an explicit action and consent. It does not download models or configure a cloud provider."], ["Non legge automaticamente file personali, non esegue comandi e non applica le risposte al sistema. Se il motore o un modello locale mancano, mostra il motivo. L’inferenza su un modello reale richiede una prova nell’ambiente configurato.", "It does not automatically read personal files, execute commands or apply responses to the system. If the engine or a local model is missing, it explains why. Inference with a real model requires a test in the configured environment."]], "sources": ["assistant", "aurora"], "action": "apps"},
    { id: 'first-steps', category: 'start', title: ['Da dove comincio?', 'Where do I start?'], summary: ['ISO, macchina virtuale o sessione Live: il percorso per la prima prova.', 'ISO, virtual machine or Live session: your path to a first try.'], keywords: 'inizio installazione download iso vm virtualbox vmware qemu boot try install first start', paragraphs: [
      ['Aether OS è una distribuzione Debian 13 per PC Intel/AMD x86-64. RC4 è una release candidate. Per iniziare, scegli una prova in macchina virtuale o la sessione Live e consulta le note della specifica ISO.', 'Aether OS is a Debian 13 distribution for Intel/AMD x86-64 PCs. RC4 is a release candidate. Start in a virtual machine or a Live session and check the notes for that specific ISO.'],
      ['La guida del progetto consiglia 4 GB di RAM per una prima prova. Una USB deve avere almeno 8 GB. La presenza dei sorgenti non implica che la ISO sia già pubblicata: i file disponibili sono quelli della sezione Download.', 'The project guide recommends 4 GB of RAM for a first try. A USB drive should have at least 8 GB. Source code availability does not mean an ISO has been published: available files appear in the Download section.']
    ], sources: ['quick'], action: 'install' },
    { id: 'checksum', category: 'start', title: ['Come verifico la ISO?', 'How do I verify the ISO?'], summary: ['Confronta SHA-256 prima di preparare la USB o la VM.', 'Compare SHA-256 before preparing your USB drive or VM.'], keywords: 'sha256 hash checksum integrita iso download rufus etcher windows linux mac', paragraphs: [
      ['Scarica il checksum dalla stessa release della ISO. Calcola SHA-256 sul file che hai ricevuto e confronta l’intera stringa. Devono corrispondere tutti i caratteri.', 'Download the checksum from the same release as the ISO. Calculate SHA-256 for the downloaded file and compare the entire string. Every character must match.'],
      ['La guida interattiva prepara il comando per Windows, Linux o macOS. Sostituisci sempre il nome di esempio con il file effettivo. Il sito non legge la ISO dal tuo computer e non dichiara di averne verificato i byte.', 'The interactive guide provides the command for Windows, Linux or macOS. Always replace the example filename with the actual file. This website does not read the ISO on your computer or claim to have verified its bytes.']
    ], sources: ['quick', 'filehash', 'shasum'], action: 'install' },
    { id: 'live-install', category: 'start', title: ['Live o installazione?', 'Live session or installation?'], summary: ['Capisci cosa cambia sul disco e quali modifiche rimangono.', 'Understand disk changes and which changes persist.'], keywords: 'live installazione calamares disco dati backup usb temporaneo password login aether live persistence', paragraphs: [
      ['“Prova senza installare” avvia una sessione Live: non avvia automaticamente l’installazione sul disco. L’utente Live è aether; la password, se richiesta nell’ambiente Live, è live.', '“Try without installing” starts a Live session: it does not automatically install to the disk. The Live user is aether; if the Live environment asks for a password, it is live.'],
      ['Per installare, apri Calamares e controlla disco, partizioni e conferma finale. Esegui prima un backup dei dati. Gli aggiornamenti del sistema sono disabilitati nella sessione Live e non aggiornano permanentemente il file ISO sulla USB.', 'To install, open Calamares and check the disk, partitions and final confirmation. Back up your data first. System updates are disabled in the Live session and do not permanently update the ISO file on the USB drive.']
    ], sources: ['quick', 'upgrade'], action: 'install' },
    { id: 'updates', category: 'system', title: ['Aggiornare senza reinstallare', 'Update without reinstalling'], summary: ['Il percorso previsto per un sistema già iscritto al canale firmato.', 'The update path for an installed system on the signed channel.'], keywords: 'aggiornamenti ota update automatici reinstallare controllo online rc3 rc4 firma signed', paragraphs: [
      ['Su un sistema installato e già iscritto al repository Preview, apri Aether Control → Aggiornamenti → Controlla online. Una nuova versione appare dopo la pubblicazione firmata del relativo aggiornamento.', 'On an installed system already enrolled in the Preview repository, open Aether Control → Updates → Check online. A version appears after its signed update has been published.'],
      ['RC4 offre controllo, download e installazione automatica opzionali; la modalità iniziale è disattivata. Il sistema applica condizioni di alimentazione, rete e inattività e non impone un riavvio. Il primo passaggio da RC3 usa ancora il client RC3.', 'RC4 offers optional automatic checks, downloads and installation; automation is off by default. Power, network and idle conditions apply, and the system does not force a restart. The first upgrade from RC3 still uses the RC3 client.']
    ], sources: ['upgrade'] },
    { id: 'recovery', category: 'system', title: ['Che cosa protegge il recupero?', 'What does recovery protect?'], summary: ['Pacchetti Aether, snapshot Btrfs e backup hanno ambiti distinti.', 'Aether packages, Btrfs snapshots and backups have different scopes.'], keywords: 'rollback recovery recupero ripristino backup btrfs snapshot kernel disco a b', paragraphs: [
      ['Le transazioni protette del client RC4 conservano e verificano i sei pacchetti Aether precedenti e nuovi. In caso di errore o interruzione, il recupero cerca di ripristinare i componenti Aether coinvolti.', 'Protected RC4 client transactions keep and verify the previous and new versions of all six Aether packages. If a transaction fails or is interrupted, recovery attempts to restore the affected Aether components.'],
      ['Questo percorso non equivale a un ripristino completo del disco: kernel, aggiornamenti Debian separati e documenti personali hanno procedure proprie. Gli snapshot disponibili su Btrfs non sostituiscono un backup su un altro supporto.', 'This is not whole-disk recovery: the kernel, separate Debian updates and personal documents have their own procedures. Available Btrfs snapshots do not replace a backup on a separate device.']
    ], sources: ['upgrade', 'recovery'] },
    { id: 'power', category: 'system', title: ['Quale profilo energetico scelgo?', 'Which power profile should I choose?'], summary: ['Ultra, Efficienza, Bilanciato e Prestazioni: scelte, non promesse di autonomia.', 'Ultra, Efficiency, Balanced and Performance: choices, not battery-life promises.'], keywords: 'batteria energia consumo autonomia watt watts ram cpu ultra efficienza efficiency balanced performance power', paragraphs: [
      ['Efficienza è il profilo iniziale. Ultra privilegia opzioni conservative disponibili e riduce gli effetti; Bilanciato adatta le preferenze all’alimentazione; Prestazioni dà priorità alla reattività. Le opzioni effettive dipendono da ciò che l’hardware espone.', 'Efficiency is the initial profile. Ultra favors available conservative options and reduces effects; Balanced adapts preferences to the power source; Performance favors responsiveness. Actual settings depend on the capabilities exposed by the hardware.'],
      ['TLP gestisce i parametri energetici; PowerDevil gestisce schermo, luminosità e sessione. I watt compaiono solo quando esiste una misura valida. Un sensore assente rimane non disponibile. Per confronti reali, usa il protocollo del Performance Lab.', 'TLP manages power settings; PowerDevil handles the display, brightness and session. Watts are shown only when a valid measurement exists. A missing sensor remains unavailable. For meaningful comparisons, use the Performance Lab protocol.']
    ], sources: ['power', 'quick'], action: 'lab' },
    { id: 'compatibility', category: 'start', title: ['Funziona sul mio computer?', 'Will it work on my computer?'], summary: ['Architettura, driver, Secure Boot e confini delle prove pubblicate.', 'Architecture, drivers, Secure Boot and the limits of published tests.'], keywords: 'hardware compatibilita intel amd nvidia gpu mac apple silicon arm secure boot wifi bluetooth driver laptop', paragraphs: [
      ['La build è per Intel/AMD x86-64. Driver, firmware e periferiche determinano la compatibilità effettiva. La guida non certifica modelli specifici di Mac Intel, Apple T2 o GPU NVIDIA con driver proprietari. Non è un’immagine ARM per Apple Silicon.', 'The build targets Intel/AMD x86-64. Drivers, firmware and peripherals determine actual compatibility. The guide does not certify specific Intel Mac models, Apple T2 or NVIDIA proprietary drivers. It is not an ARM image for Apple Silicon.'],
      ['I risultati delle VM valgono per la versione e la configurazione descritte nel rapporto. Wi-Fi, Bluetooth, audio, trackpad, sospensione e batteria richiedono prove sul computer reale. La build non dichiara una catena Secure Boot certificata.', 'VM results apply to the version and configuration described in the report. Wi-Fi, Bluetooth, audio, trackpad, suspend and battery require testing on the physical machine. The build does not claim a certified Secure Boot chain.']
    ], sources: ['quick', 'qualified', 'rc3'], action: 'hardware' },
    { id: 'files-nas', category: 'apps', title: ['File locali e cartelle NAS', 'Local files and NAS folders'], summary: ['Usa Aether File per i file locali e Dolphin per SMB e operazioni avanzate.', 'Use Aether File locally and Dolphin for SMB and advanced operations.'], keywords: 'files file cartelle nas rete smb dolphin copia spostare rinomina network share', paragraphs: [
      ['Aether File offre navigazione locale, griglia e lista, ordinamento, anteprime raster, nuove cartelle, copia di file, spostamento, rinomina e cestino.', 'Aether File offers local navigation, grid and list views, sorting, raster previews, new folders, file copying, moving, renaming and trash.'],
      ['Per cartelle NAS apri Dolphin e usa smb://indirizzo-del-nas nella barra del percorso. Anche copie ricorsive di cartelle e operazioni avanzate restano affidate a Dolphin. Credenziali e permessi dipendono dal server.', 'For NAS folders, open Dolphin and enter smb://your-nas-address in its location bar. Recursive folder copies and advanced operations also use Dolphin. Credentials and permissions depend on the server.']
    ], sources: ['quick', 'features'], action: 'apps' },
    { id: 'apps', category: 'apps', title: ['Quali app sono incluse?', 'Which apps are included?'], summary: ['Le applicazioni Aether e il software dei progetti Linux integrati.', 'Aether applications and software from integrated Linux projects.'], keywords: 'app applicazioni software store discover firefox elisa auralith veltris musica linux steam flatpak', paragraphs: [
      ['Control, File e Benvenuto sono applicazioni originali native Qt/C++/QML. Il sistema integra programmi come Firefox ESR, Dolphin, Konsole, Kate, Gwenview, Okular, Ark, Elisa e Discover mantenendone identità e licenze.', 'Control, File and Welcome are original native Qt/C++/QML applications. The system integrates programs such as Firefox ESR, Dolphin, Konsole, Kate, Gwenview, Okular, Ark, Elisa and Discover under their own identities and licenses.'],
      ['AURALITH non è portato su Linux in questa versione: il lettore locale incluso è Elisa. La disponibilità di Wine o Proton non certifica ogni applicazione o gioco Windows. Il catalogo distingue ciò che è presente da ciò che richiede installazione o lavoro futuro.', 'AURALITH is not ported to Linux in this version: the included local music player is Elisa. Wine or Proton availability does not certify every Windows app or game. The catalog separates included software from optional installations and future work.']
    ], sources: ['features'], action: 'apps' },
    { id: 'desktop', category: 'apps', title: ['Trovare app e cambiare aspetto', 'Find apps and change the appearance'], summary: ['Ricerca, panoramica, temi e preferenze del desktop Prism.', 'Search, overview, themes and Prism desktop preferences.'], keywords: 'desktop dock launchpad ricerca cerca scorciatoie tasti tema chiaro scuro oled appearance prism', paragraphs: [
      ['Apri la ricerca con Alt+Spazio. Meta+W apre la panoramica delle finestre e dei desktop. Aether Control include una ricerca interna con Ctrl+K e la pagina Aspetto per temi, sfondo ed effetti.', 'Open search with Alt+Space. Meta+W opens the window and desktop overview. Aether Control includes internal search with Ctrl+K and an Appearance page for themes, wallpaper and effects.'],
      ['Prism offre modalità Chiaro, Scuro e OLED. Il profilo Ultra usa superfici opache e riduce la sfocatura. Per le impostazioni dettagliate restano disponibili le Impostazioni di sistema KDE.', 'Prism offers Light, Dark and OLED modes. Ultra uses opaque surfaces and reduces blur. KDE System Settings remains available for detailed configuration.']
    ], sources: ['quick', 'design'] },
    { id: 'diagnostics', category: 'system', title: ['Preparare una segnalazione utile', 'Prepare a useful report'], summary: ['Versione, passi per riprodurre e un rapporto locale da controllare.', 'Version, reproduction steps and a local report you can review.'], keywords: 'diagnostica bug errore problema log report segnalazione issue privacy dati', paragraphs: [
      ['Indica versione Aether, hardware, tipo di sessione e passi per riprodurre il problema. Distingui quello che è successo da quello che ti aspettavi. Il comando aether-diagnostics --help descrive il rapporto locale disponibile.', 'Include your Aether version, hardware, session type and steps to reproduce the issue. Describe the observed and expected behavior separately. The aether-diagnostics --help command describes the available local report.'],
      ['Rivedi il rapporto prima di condividerlo. La pagina Community prepara una bozza su GitHub: la pubblicazione avviene solo quando invii la segnalazione su GitHub. Il sito non invia automaticamente messaggi e non scandisce il tuo dispositivo.', 'Review the report before sharing. The Community page prepares a GitHub draft: publication happens only when you submit it on GitHub. This website does not automatically send messages or scan your device.']
    ], sources: ['api'], action: 'community' },
    { id: 'source', category: 'system', title: ['Sorgenti e ricostruzione', 'Source code and rebuilding'], summary: ['Esplora i componenti e la procedura documentata per generare una ISO.', 'Explore the components and the documented ISO build procedure.'], keywords: 'sorgenti source build open source gpl licenza github compilare iso codice contribuire', paragraphs: [
      ['Il repository raccoglie applicazioni, desktop, servizi, strumenti di build e pubblicazione. La guida di build descrive l’ambiente Debian e la ricostruzione dell’immagine.', 'The repository contains applications, desktop components, services, build tools and publishing tools. The build guide describes the Debian environment and image rebuilding process.'],
      ['I componenti originali Aether usano GPL-3.0-or-later salvo indicazioni locali. Debian, KDE, Qt, firmware e software integrati conservano le proprie licenze. Il manifest della release identifica i componenti inclusi.', 'Original Aether components use GPL-3.0-or-later unless locally stated otherwise. Debian, KDE, Qt, firmware and integrated software retain their own licenses. The release manifest identifies included components.']
    ], sources: ['overview', 'build'], action: 'community' }
  ];
  const ROADMAP = [
    {"id": "rc4-qualification", "state": "verified", "title": ["RC4 · qualifica in macchina virtuale", "RC4 · virtual-machine qualification"], "body": ["Il rapporto del 15 dicembre documenta Live UEFI, installazione fresca, boot dal disco, aggiornamento e recupero per gli artifact f08b132. Le prove non riguardano il nuovo codice Aurora e non sono una certificazione dell’hardware fisico.", "The December 15 report documents UEFI Live, fresh installation, disk boot, update and recovery for the f08b132 artifacts. The tests do not cover the new Aurora code and do not certify physical hardware."], "sources": ["qualified"], "action": "hardware"},
    {"id": "aurora-apps", "state": "preview", "title": ["Aurora · Note, catalogo e Salute", "Aurora · Notes, catalog and Health"], "body": ["Nuovi componenti nativi con persistenza delle note, catalogo delle capacità reali e diagnostica locale spiegabile. Sono sviluppati sul ramo Aurora; non indicano che una nuova ISO o un aggiornamento firmato siano già distribuiti.", "New native components with note persistence, a catalog of actual capabilities and explainable local diagnostics. They are developed on the Aurora branch; they do not mean a new ISO or signed update is already distributed."], "sources": ["aurora"], "action": "apps"},
    {"id": "aurora-spaces", "state": "preview", "title": ["Aurora · Spaces e ricerca", "Aurora · Spaces and search"], "body": ["Gestione dei desktop virtuali tramite le interfacce native KWin e accesso alla ricerca KRunner. Le verifiche del codice restano distinte dal collaudo di una sessione grafica completa.", "Virtual desktop management through native KWin interfaces and access to KRunner search. Code checks remain separate from full graphical-session testing."], "sources": ["spaces", "aurora"]},
    {"id": "aurora-local-ai", "state": "preview", "title": ["Aurora · assistente locale opzionale", "Aurora · optional local assistant"], "body": ["Pannello e client per un motore Ollama e modelli locali già installati. Richiede consenso, non scarica modelli, non esegue comandi e non accede automaticamente ai file. L’assenza del motore viene dichiarata.", "A panel and client for an existing Ollama engine and local models. It requires consent, downloads no models, runs no commands and does not automatically access files. Missing engine availability is stated."], "sources": ["assistant", "aurora"]},
    { id: 'foundation', state: 'implemented', title: ['Base Debian e desktop Plasma', 'Debian foundation and Plasma desktop'], body: ['Debian 13, Plasma 6, KWin e strumenti Linux costituiscono la base presente nei sorgenti RC4. La disponibilità di una ISO resta legata alla singola release pubblicata.', 'Debian 13, Plasma 6, KWin and Linux tools form the foundation present in the RC4 sources. ISO availability remains tied to each published release.'], sources: ['features'] },
    { id: 'prism', state: 'implemented', title: ['Prism e VITO DESIGN SYSTEM', 'Prism and VITO DESIGN SYSTEM'], body: ['Palette, dock, Launchpad, centro rapido, temi e accesso coordinati. Le modalità opache e gli effetti riducibili fanno parte dell’implementazione RC4.', 'Coordinated palettes, Dock, Launchpad, quick center, themes and login. Opaque modes and reduced effects are part of the RC4 implementation.'], sources: ['design', 'upgrade'] },
    { id: 'native', state: 'implemented', title: ['Applicazioni native Aether', 'Native Aether applications'], body: ['Control, File e Benvenuto sono implementati in Qt/C++/QML. I programmi KDE restano disponibili per le funzioni avanzate e mantengono le proprie identità.', 'Control, File and Welcome are implemented in Qt/C++/QML. KDE programs remain available for advanced functions under their own identities.'], sources: ['features'] },
    { id: 'ota', state: 'implemented', title: ['OTA e recupero dei pacchetti', 'OTA and package recovery'], body: ['Il client RC4 verifica i sei componenti Aether e prevede recupero delle transazioni e automazione opzionale. Richiede un canale firmato con i pacchetti necessari: presenza del codice e pubblicazione sono due passaggi distinti.', 'The RC4 client verifies all six Aether components and provides transaction recovery and optional automation. It needs a signed channel with the required packages: implementation and publication are distinct steps.'], sources: ['upgrade'] },
    { id: 'hardware', state: 'validation', title: ['Qualifica dell’hardware fisico', 'Physical hardware qualification'], body: ['Restano da raccogliere prove riproducibili di rete, audio, GPU, input e sospensione su computer reali. I rapporti storici delle VM conservano l’indicazione della propria versione.', 'Reproducible tests of networking, audio, GPU, input and suspend on physical computers remain to be collected. Historical VM reports retain their original version labels.'], sources: ['quick', 'qualified', 'rc3'], action: 'hardware' },
    { id: 'benchmarks', state: 'validation', title: ['Misure pubbliche di efficienza', 'Published efficiency measurements'], body: ['La raccolta delle misure è disponibile nel sistema. Risultati comparabili di RAM, CPU, watt e autonomia richiedono protocolli e hardware dichiarati. Il sito offre un modello da compilare, senza valori dimostrativi.', 'Measurement collection exists in the system. Comparable RAM, CPU, power and battery results require declared protocols and hardware. This website provides a report template without example measurements.'], sources: ['power'], action: 'lab' },
    { id: 'stable', state: 'planned', title: ['Qualifica della versione Stable', 'Stable release qualification'], body: ['L’obiettivo è arrivare a una versione qualificata con evidenze di installazione, aggiornamento e utilizzo reale. RC4 non viene presentata come Stable. Non è pubblicata una data garantita.', 'The goal is a qualified version supported by installation, update and real-use evidence. RC4 is not presented as Stable. No guaranteed release date is published.'], sources: ['overview'] },
    { id: 'ecosystem', state: 'planned', title: ['Evoluzione delle app e del recupero', 'App and recovery development'], body: ['Porting di altre app e ripristino dell’intero sistema sono direzioni da progettare e verificare. Non fanno parte delle garanzie RC4; AURALITH Linux e un rollback atomico dell’intero disco non sono disponibili in questa build.', 'Additional app ports and whole-system recovery are directions to design and validate. They are outside RC4 guarantees; AURALITH for Linux and atomic whole-disk rollback are not available in this build.'], sources: ['features', 'power'], action: 'apps' }
  ];
  const HARDWARE = [
    {"id": "rc4-ota", "name": ["RC4 · aggiornamento e recupero", "RC4 · update and recovery"], "scope": ["Sei pacchetti qualificati; upgrade, rollback e recupero al boot in VM", "Six qualified packages; upgrade, rollback and boot recovery in VM"], "state": "verified", "detail": ["Verificato in VM · RC4", "VM-tested · RC4"], "source": "qualified", "keywords": "rc4 ota upgrade rollback recupero recovery boot pacchetti"},
    { id: 'qemu-live', name: ['QEMU · Live BIOS / UEFI', 'QEMU · BIOS / UEFI Live'], scope: ['RC3 · avvio e desktop in VM', 'RC3 · VM boot and desktop'], state: 'verified', detail: ['Verifica storica RC3', 'Historical RC3 verification'], source: 'rc3', keywords: 'qemu vm bios uefi live virtual machine' },
    { id: 'qemu-install', name: ['QEMU · installazione UEFI', 'QEMU · UEFI installation'], scope: ['RC3 · installer e avvio dal disco virtuale', 'RC3 · installer and virtual-disk boot'], state: 'verified', detail: ['Verifica storica RC3', 'Historical RC3 verification'], source: 'rc3', keywords: 'qemu installazione calamares uefi vm virtual disk' },
    {"id": "rc4-image", "name": ["QEMU · ISO RC4 e installazione UEFI", "QEMU · RC4 ISO and UEFI installation"], "scope": ["Sorgente f08b132 · Live, Calamares e boot dal disco senza ISO", "Source f08b132 · Live, Calamares and disk boot without ISO"], "state": "verified", "detail": ["Verificato in VM · RC4", "VM-tested · RC4"], "source": "qualified", "keywords": "rc4 iso current nuova build report qemu uefi live installazione calamares"},
    { id: 'physical', name: ['PC Intel / AMD x86-64', 'Intel / AMD x86-64 PCs'], scope: ['Architettura target; modelli fisici non qualificati', 'Target architecture; physical models not qualified'], state: 'pending', detail: ['Prove fisiche richieste', 'Physical tests required'], source: 'quick', keywords: 'laptop portatile desktop pc intel amd wifi bluetooth audio trackpad rete battery batteria' },
    { id: 'mac', name: ['Mac Intel / Apple T2', 'Intel Mac / Apple T2'], scope: ['Nessuna certificazione per un modello specifico', 'No model-specific certification'], state: 'pending', detail: ['Non certificato', 'Not certified'], source: 'quick', keywords: 'mac intel macbook apple t2 macos' },
    { id: 'nvidia', name: ['NVIDIA · driver proprietario', 'NVIDIA · proprietary driver'], scope: ['Compatibilità e accelerazione da verificare sul PC', 'Compatibility and acceleration need physical testing'], state: 'pending', detail: ['Non certificato', 'Not certified'], source: 'quick', keywords: 'nvidia rtx gtx gpu proprietary driver graphics video wayland' },
    { id: 'secure-boot', name: ['Secure Boot', 'Secure Boot'], scope: ['La build non dichiara una catena di avvio certificata', 'The build does not claim a certified boot chain'], state: 'pending', detail: ['Non certificato', 'Not certified'], source: 'quick', keywords: 'secure boot uefi firma signed chain firmware' },
    { id: 'arm', name: ['Apple Silicon / ARM', 'Apple Silicon / ARM'], scope: ['La ISO pubblicizzata è x86-64, non una build ARM', 'The advertised ISO is x86-64, not an ARM build'], state: 'unsupported', detail: ['Nessuna ISO ARM', 'No ARM ISO'], source: 'quick', keywords: 'apple silicon arm aarch64 m1 m2 m3 m4 m5 macbook arm64' }
  ];
  const APPS = [
    {"name": "Aether Note", "mark": "An", "state": "preview", "description": ["Nuova app Qt Aurora: note locali, ricerca, preferite, archivio, importazione ed esportazione.", "New Aurora Qt app: local notes, search, pins, archive, import and export."], "source": "aurora", "keywords": "aurora notes note markdown text testo locale"},
    {"name": "Salute · Aether Control", "mark": "Ah", "state": "preview", "description": ["Regole locali spiegabili, raccolta passiva cancellabile e report privato. Nessuna correzione automatica.", "Explainable local rules, cancellable passive collection and a private report. No automatic fixes."], "source": "aurora", "keywords": "health salute diagnostica report privacy smart intelligence"},
    {"name": "Aether Spaces · Ricerca", "mark": "As", "state": "preview", "description": ["Desktop virtuali reali via KWin e ricerca KRunner. La sessione grafica deve esporre i servizi necessari.", "Real virtual desktops through KWin and KRunner search. The graphical session must expose the required services."], "source": "spaces", "keywords": "spaces spotlight krunner kwin workspace ricerca spazi"},
    {"name": "Assistente locale", "mark": "Ai", "state": "preview", "description": ["Integrazione opzionale Ollama. Motore e modello locale richiesti; testo inviato solo su tua scelta, senza esecuzione di comandi.", "Optional Ollama integration. Engine and local model required; text sent only on your action, with no command execution."], "source": "assistant", "keywords": "ai assistant locale ollama modello model intelligence"},
    { name: 'Aether Control', mark: 'Ac', state: 'native', description: ['Il centro nativo per energia, aggiornamenti, hardware, aspetto e manutenzione.', 'The native center for power, updates, hardware, appearance and maintenance.'], source: 'features', keywords: 'impostazioni sistema settings monitor battery' },
    { name: 'Aether File', mark: 'Af', state: 'native', description: ['File locali, viste griglia/lista, anteprime raster e operazioni essenziali.', 'Local files, grid/list views, raster previews and essential file operations.'], source: 'features', keywords: 'files cartelle explorer manager' },
    { name: 'Benvenuto / Welcome', mark: 'Aw', state: 'native', description: ['Introduzione ad Aether con scelte reali di aspetto e profilo.', 'An introduction to Aether with actual appearance and profile choices.'], source: 'features', keywords: 'welcome benvenuto guida first start' },
    { name: 'Aether Island', mark: 'Ai', state: 'native', description: ['Widget del desktop con informazioni e controlli dai lettori MPRIS compatibili.', 'A desktop widget with information and controls from compatible MPRIS players.'], source: 'features', keywords: 'media mpris musica music player pause' },
    { name: 'Firefox ESR', mark: 'Fx', state: 'included', description: ['Il browser Mozilla integrato, con la propria identità e manutenzione.', 'The integrated Mozilla browser, under its own identity and maintenance.'], source: 'features', keywords: 'browser internet web firefox' },
    { name: 'Dolphin', mark: 'Do', state: 'included', description: ['File manager KDE per NAS/SMB, cartelle e operazioni avanzate.', 'KDE file manager for NAS/SMB, folders and advanced operations.'], source: 'features', keywords: 'files nas smb network share rete' },
    { name: 'Elisa', mark: 'El', state: 'included', description: ['Lettore di musica locale incluso nella base Aether.', 'Local music player included in the Aether base.'], source: 'features', keywords: 'musica music audio player mp3 flac' },
    { name: 'Konsole · Kate', mark: '>_', state: 'included', description: ['Terminale, SSH ed editor di testo e codice mantenuti da KDE.', 'Terminal, SSH and text/code editing tools maintained by KDE.'], source: 'features', keywords: 'terminal ssh coding code editor text testo' },
    { name: 'Gwenview · Okular · Ark', mark: 'K', state: 'included', description: ['Immagini, PDF e archivi compressi con le applicazioni KDE.', 'Images, PDFs and compressed archives through KDE applications.'], source: 'features', keywords: 'foto image photos pdf zip documenti archive' },
    { name: 'Discover', mark: 'Di', state: 'included', description: ['Accesso al software disponibile tramite i backend configurati nel sistema.', 'Access to software through the backends configured in the system.'], source: 'features', keywords: 'store install software app flatpak apt' },
    { name: 'Steam · strumenti VM', mark: '+', state: 'optional', description: ['Componenti richiesti dall’utente tramite la pagina Gaming e compatibilità. Nessuna certificazione universale dei giochi.', 'User-requested components through Gaming & compatibility. No universal game certification.'], source: 'features', keywords: 'gaming games giochi steam proton vmware tools mesa flatpak optional' },
    { name: 'AURALITH · Linux', mark: 'Au', state: 'planned', description: ['Porting non disponibile in RC4. Elisa rimane il lettore locale incluso; nessun download Linux viene simulato.', 'A Linux port is not available in RC4. Elisa remains the included local player; no Linux download is simulated.'], source: 'features', keywords: 'auralith music musica linux port futuro' }
  ];
  const LABELS = {
    roadmap: { all: ['Tutto', 'All'], verified: ['Provato in VM', 'VM-tested'], preview: ['Anteprima Aurora', 'Aurora preview'], implemented: ['Nel codice RC4', 'In RC4 source'], validation: ['Da validare', 'To validate'], planned: ['Prossimi obiettivi', 'Future goals'] },
    hardware: { all: ['Tutto', 'All'], verified: ['Provato in VM', 'VM-tested'], pending: ['Da verificare', 'To verify'], unsupported: ['Non disponibile', 'Unavailable'] },
    apps: { all: ['Tutte', 'All'], preview: ['Anteprima Aurora', 'Aurora preview'], native: ['Native Aether', 'Native Aether'], included: ['Integrate', 'Included'], optional: ['Su richiesta', 'Optional'], planned: ['Non disponibile', 'Unavailable'] }
  };
  const state = {
    language: 'it', panel: 'install', helpQuery: '', helpCategory: 'all', article: '',
    hardwareQuery: '', hardwareFilter: 'all', roadmapFilter: 'all', appQuery: '', appFilter: 'all',
    host: 'windows', mac: 'intel', mode: 'vm', step: 0, read: new Set(),
    profile: 'efficiency', duration: 600, issueType: 'bug', issueTitle: '', issueBody: '',
    stamp: new Date().toISOString().replace(/[-:.]/g, '').slice(0, 15)
  };
  let initialized = false;
  let dialog = null;
  let content = null;
  let returnFocus = null;
  let previousOverflow = '';
  const $ = id => document.getElementById(id);
  const tr = (it, en) => state.language === 'en' ? en : it;
  const txt = pair => Array.isArray(pair) ? pair[state.language === 'en' ? 1 : 0] : pair;
  const normalize = value => String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const matches = (query, values) => normalize(query).trim().split(/\s+/).filter(Boolean)
    .every(term => normalize(values.flat(Infinity).join(' ')).includes(term));

  function el(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== null && text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
  }
  function icon(name) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('class', 'icon');
    svg.setAttribute('aria-hidden', 'true');
    const use = document.createElementNS('http://www.w3.org/2000/svg', 'use');
    use.setAttribute('href', '#i-' + name);
    svg.append(use);
    return svg;
  }
  function button(label, fn, className = 'hub-button') {
    const b = el('button', label, className);
    b.type = 'button';
    b.addEventListener('click', fn);
    return b;
  }
  function link(label, url, className = 'hub-inline-link') {
    const a = el('a', label, className);
    a.href = url;
    if (url.startsWith('https://')) {
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      a.setAttribute('aria-label', label + tr(' · si apre in una nuova scheda', ' · opens in a new tab'));
    }
    if (url === '#download') a.addEventListener('click', event => {
      event.preventDefault();
      close();
      const target = $('download');
      if (target) target.scrollIntoView({ block: 'start', behavior: 'auto' });
    });
    return a;
  }
  function intro(kicker, title, description) {
    const box = el('div', null, 'hub-panel-intro');
    box.append(el('span', kicker, 'hub-kicker'));
    const heading = el('h3', title);
    heading.id = 'hub-panel-title';
    heading.tabIndex = -1;
    box.append(heading);
    if (description) box.append(el('p', description));
    return box;
  }
  function sources(keys) {
    const box = el('div', null, 'hub-sources');
    box.append(el('span', tr('Approfondisci alla fonte', 'Read the source')));
    [...new Set(keys)].forEach(key => {
      if (SOURCES[key]) box.append(link(txt(SOURCES[key].name), SOURCES[key].url));
    });
    return box;
  }
  function notice(title, body, warm = false) {
    const box = el('div', null, 'hub-notice' + (warm ? ' hub-notice--warm' : ''));
    box.append(el('strong', title), el('p', body));
    return box;
  }
  function badge(text, kind) { return el('span', text, 'hub-badge hub-badge--' + kind); }
  function filters(options, selected, onChange, name = '') {
    const group = el('div', null, 'hub-filters');
    group.setAttribute('role', 'group');
    group.setAttribute('aria-label', name || tr('Filtra i risultati', 'Filter results'));
    Object.entries(options).forEach(([key, value]) => {
      const b = button(txt(value), () => {
        Array.from(group.children).forEach(child => child.setAttribute('aria-pressed', String(child === b)));
        onChange(key, b);
      }, '');
      b.dataset.hubFilter = key;
      b.setAttribute('aria-pressed', String(key === selected));
      group.append(b);
    });
    return group;
  }
  function searchField(id, labelText, placeholder, initial, onInput) {
    const wrap = el('div', null, 'hub-search');
    const label = el('label', labelText, 'sr-only');
    label.htmlFor = id;
    const input = el('input');
    input.id = id;
    input.type = 'search';
    input.maxLength = 160;
    input.autocomplete = 'off';
    input.placeholder = placeholder;
    input.value = initial;
    input.addEventListener('input', () => onInput(input.value.slice(0, 160)));
    wrap.append(icon('search'), label, input);
    return wrap;
  }
  function empty(message) {
    const box = el('div', null, 'hub-empty');
    box.append(el('h4', tr('Nessun risultato.', 'No results.')), el('p', message));
    return box;
  }
  function countNode() {
    const node = el('p', '', 'hub-result-count');
    node.setAttribute('role', 'status');
    node.setAttribute('aria-live', 'polite');
    return node;
  }
  function codeBox(command, title) {
    const box = el('div', null, 'hub-code');
    const top = el('div', null, 'hub-code-top');
    const field = el('textarea');
    field.value = command;
    field.readOnly = true;
    field.rows = 2;
    field.spellcheck = false;
    field.setAttribute('aria-label', title);
    const status = el('span', '', 'hub-code-status');
    status.setAttribute('role', 'status');
    const copy = button(tr('Copia', 'Copy'), async () => {
      try {
        if (!navigator.clipboard || !navigator.clipboard.writeText) throw new Error('Clipboard unavailable');
        await navigator.clipboard.writeText(command);
        status.textContent = tr('Comando copiato.', 'Command copied.');
      } catch (_) {
        field.focus();
        field.select();
        status.textContent = tr('Comando selezionato. Copialo con Ctrl+C o ⌘C.', 'Command selected. Copy it with Ctrl+C or ⌘C.');
      }
    }, 'hub-copy');
    copy.setAttribute('aria-label', tr('Copia il comando: ', 'Copy command: ') + title);
    top.append(el('span', title), copy);
    box.append(top, field, status);
    return box;
  }
  function openAction(panel) {
    const labels = {
      install: ['Apri la guida interattiva', 'Open the interactive guide'],
      hardware: ['Esplora la compatibilità', 'Explore compatibility'],
      lab: ['Entra nel Performance Lab', 'Open Performance Lab'],
      apps: ['Esplora il catalogo', 'Explore the catalog'],
      community: ['Prepara una segnalazione', 'Prepare a report']
    };
    return button(txt(labels[panel] || ['Continua', 'Continue']), () => switchPanel(panel), 'hub-button hub-button--primary');
  }

  function renderHelp() {
    const doc = DOCS.find(item => item.id === state.article);
    if (doc) {
      content.append(button(tr('Torna alle guide', 'Back to guides'), () => { state.article = ''; renderPanel(true); }, 'hub-back'));
      content.append(intro(txt(CATEGORIES[doc.category]), txt(doc.title), txt(doc.summary)));
      const article = el('article', null, 'hub-article');
      doc.paragraphs.forEach(paragraph => article.append(el('p', txt(paragraph), 'hub-body-copy')));
      if (doc.action) { const actions = el('div', null, 'hub-actions'); actions.append(openAction(doc.action)); article.append(actions); }
      article.append(sources(doc.sources));
      content.append(article);
      return;
    }
    content.append(intro('HELP CENTER', tr('Trova la tua risposta.', 'Find your answer.'), tr('Guide brevi, percorsi pratici e collegamenti alla documentazione del progetto.', 'Short guides, practical paths and links to the project documentation.')));
    const results = el('div', null, 'hub-doc-list');
    const count = countNode();
    const update = () => {
      const list = DOCS.filter(item => (state.helpCategory === 'all' || item.category === state.helpCategory) &&
        matches(state.helpQuery, [item.title, item.summary, item.keywords]));
      count.textContent = list.length + tr(list.length === 1 ? ' guida trovata' : ' guide trovate', list.length === 1 ? ' guide found' : ' guides found');
      results.replaceChildren();
      list.forEach(item => {
        const row = button('', () => { state.article = item.id; renderPanel(true); }, 'hub-doc-result');
        row.dataset.hubArticle = item.id;
        row.append(el('span', txt(CATEGORIES[item.category])), el('strong', txt(item.title)), el('small', txt(item.summary)), icon('chevron'));
        results.append(row);
      });
      if (!list.length) results.append(empty(tr('Prova un’altra parola, oppure scegli tutte le categorie. Puoi anche chiedere aiuto nella sezione Community.', 'Try another word or select all categories. You can also ask for help in Community.')));
    };
    content.append(searchField('hub-help-query', tr('Cerca nelle guide', 'Search guides'), tr('USB, aggiornamenti, batteria…', 'USB, updates, battery…'), state.helpQuery, value => { state.helpQuery = value; update(); }));
    content.append(filters(CATEGORIES, state.helpCategory, value => { state.helpCategory = value; update(); }));
    content.append(count, results);
    update();
  }

  function hostLabel() { return state.host === 'windows' ? 'Windows' : state.host === 'linux' ? 'Linux' : state.mac === 'intel' ? 'Mac Intel' : 'Apple Silicon'; }
  function checksumCommand() {
    if (state.host === 'windows') return "Get-FileHash -LiteralPath '.\\Aether-OS-VERSION-amd64.iso' -Algorithm SHA256";
    if (state.host === 'mac') return "shasum -a 256 'Aether-OS-VERSION-amd64.iso'";
    return "sha256sum 'Aether-OS-VERSION-amd64.iso'";
  }
  function guideSteps() {
    const vm = state.mode === 'vm';
    const preparation = vm
      ? [['Crea una VM Linux x86-64 nel tuo hypervisor e collega la ISO come supporto di avvio. Per il primo test assegna la RAM consigliata dalla guida Aether e un disco virtuale vuoto dedicato.', 'Create an x86-64 Linux VM in your hypervisor and attach the ISO as its boot media. For a first test, use the RAM recommended in the Aether guide and a dedicated empty virtual disk.'], ['Seleziona un firmware supportato dal tuo hypervisor. Segui la sua documentazione per le impostazioni grafiche e di virtualizzazione. Una prova in VM non misura l’autonomia della batteria del computer.', 'Select firmware supported by your hypervisor. Follow its documentation for graphics and virtualization settings. A VM test does not measure your physical computer’s battery life.']]
      : state.host === 'windows'
        ? [['Apri Rufus, seleziona la ISO e una chiavetta vuota da almeno 8 GB. Se viene chiesta la modalità di scrittura, scegli DD come indicato nella guida Aether.', 'Open Rufus, select the ISO and an empty USB drive of at least 8 GB. If asked for a write mode, choose DD as specified in the Aether guide.'], ['Controlla il dispositivo selezionato prima di avviare: la scrittura cancella la chiavetta. Attendi che l’operazione termini.', 'Check the selected device before starting: writing the image erases the USB drive. Wait for the operation to finish.']]
        : [['Apri Etcher e seleziona la ISO, poi la chiavetta vuota da almeno 8 GB. Controlla il dispositivo prima di avviare la scrittura e la verifica.', 'Open Etcher and select the ISO, then an empty USB drive of at least 8 GB. Check the target device before starting writing and validation.'], state.host === 'mac' ? ['La scrittura cancella la chiavetta selezionata. Su Mac Intel, avvio e periferiche del modello specifico restano da verificare: questa procedura non certifica il computer.', 'Writing erases the selected USB drive. On Intel Macs, boot and peripherals still need model-specific testing: this procedure does not certify the computer.'] : ['La scrittura cancella la chiavetta selezionata. Attendi che la verifica termini prima di rimuovere il supporto.', 'Writing erases the selected USB drive. Wait for validation to finish before removing the drive.']];
    return [
      { title: ['Scarica e verifica.', 'Download and verify.'], short: ['La ISO', 'The ISO'], paragraphs: [
        ['Scegli una ISO pubblicata nella sezione Download e leggi le sue note. Se non è disponibile, attendi una pubblicazione ufficiale: il codice sorgente e gli artefatti di sviluppo non sono una release pubblica.', 'Choose an ISO published in Download and read its notes. If none is available, wait for an official publication: source code and development artifacts are not a public release.'],
        ['Scarica il checksum della stessa release. Sostituisci il nome di esempio nel comando con quello del file scaricato e confronta l’intero SHA-256.', 'Download the checksum from the same release. Replace the example filename in the command with the actual downloaded file and compare the entire SHA-256.']
      ], code: checksumCommand(), source: state.host === 'windows' ? ['quick', 'filehash'] : state.host === 'mac' ? ['quick', 'shasum'] : ['quick'] },
      { title: vm ? ['Prepara uno spazio di prova.', 'Prepare a test space.'] : ['Prepara la chiavetta.', 'Prepare the USB drive.'], short: vm ? ['La VM', 'The VM'] : ['La USB', 'The USB'], paragraphs: preparation, source: vm ? ['quick', 'rc3'] : state.host === 'windows' ? ['quick', 'rufus'] : ['quick', 'etcher'] },
      { title: ['Entra nel desktop Live.', 'Enter the Live desktop.'], short: ['Il primo avvio', 'First boot'], paragraphs: [
        vm ? ['Avvia la VM dalla ISO e scegli “Prova senza installare”. La sessione Live permette di esplorare il desktop prima di installarlo nel disco virtuale.', 'Boot the VM from the ISO and choose “Try without installing”. The Live session lets you explore the desktop before installing it on the virtual disk.'] : ['Riavvia il computer, apri il suo menu di avvio e scegli la chiavetta. Seleziona “Prova senza installare”. La sessione non installa automaticamente Aether sul disco.', 'Restart the computer, open its boot menu and select the USB drive. Choose “Try without installing”. The session does not automatically install Aether on the disk.'],
        ['L’accesso Live è automatico come aether. Se il solo ambiente Live richiede una password, usa live. La build non dichiara Secure Boot certificato: per un mancato avvio consulta la guida e le impostazioni del produttore.', 'The Live session logs in automatically as aether. If the Live environment asks for a password, use live. The build does not claim certified Secure Boot: for boot failures, consult the guide and your manufacturer’s settings.']
      ], source: ['quick'] },
      { title: ['Prova. Poi decidi.', 'Try it. Then decide.'], short: ['La tua scelta', 'Your choice'], paragraphs: [
        ['Controlla grafica, rete, audio e dispositivi di input. Su hardware fisico verifica anche Bluetooth, sospensione e ripresa. Prendi nota del modello e della versione provata.', 'Check graphics, networking, audio and input devices. On physical hardware, also check Bluetooth, suspend and resume. Record the model and version you tested.'],
        vm ? ['Se vuoi installare nella VM, apri Calamares e seleziona il disco virtuale vuoto preparato per la prova. Controlla il riepilogo prima della conferma. Al primo avvio dal disco, scollega la ISO virtuale.', 'To install in the VM, open Calamares and select the empty virtual disk you prepared. Check the summary before confirming. Disconnect the virtual ISO when first booting from the installed disk.'] : ['Per installare sul PC, esegui prima un backup. In Calamares controlla destinazione, partizioni, utente e conferma finale: il partizionamento può cancellare dati. La sessione Live resta una buona scelta per una semplice prova.', 'Before installing on the PC, back up your data. In Calamares, check the destination, partitions, user and final confirmation: partitioning can erase data. A Live session remains a good choice for a simple trial.']
      ], source: ['quick', 'rc3'] }
    ];
  }
  function renderInstall() {
    content.append(intro(tr('PER INIZIARE', 'GET STARTED'), tr('Un passo alla volta.', 'One step at a time.'), tr('Scegli il tuo computer e come vuoi provare Aether. La guida adatta i passaggi; le operazioni vengono eseguite da te sul tuo dispositivo.', 'Choose your computer and how you want to try Aether. The guide adapts the steps; you carry out the operations on your own device.')));
    const hostGroup = el('fieldset', null, 'hub-field-group');
    hostGroup.append(el('legend', tr('Il tuo computer', 'Your computer')));
    hostGroup.append(filters({ windows: 'Windows', linux: 'Linux', mac: 'macOS' }, state.host, (value, b) => {
      state.host = value; state.step = 0; state.read.clear(); renderPanel(false, '[data-hub-host="' + value + '"]');
    }, tr('Sistema del computer', 'Computer operating system')));
    Array.from(hostGroup.querySelectorAll('button')).forEach(b => b.dataset.hubHost = b.dataset.hubFilter);
    content.append(hostGroup);
    if (state.host === 'mac') {
      const group = el('fieldset', null, 'hub-field-group');
      group.append(el('legend', tr('Processore del Mac', 'Mac processor')));
      group.append(filters({ intel: 'Intel', apple: 'Apple Silicon' }, state.mac, value => {
        state.mac = value; state.step = 0; state.read.clear(); renderPanel(false, '[data-hub-mac="' + value + '"]');
      }, tr('Architettura Mac', 'Mac architecture')));
      Array.from(group.querySelectorAll('button')).forEach(b => b.dataset.hubMac = b.dataset.hubFilter);
      content.append(group);
    }
    if (state.host === 'mac' && state.mac === 'apple') {
      content.append(notice(tr('Questa ISO è per x86-64.', 'This ISO is for x86-64.'), tr('Aether non pubblicizza una build ARM per Apple Silicon. Questa guida non propone un’installazione o una virtualizzazione nativa sul tuo Mac. Puoi esplorare la demo web e seguire gli sviluppi della compatibilità.', 'Aether does not advertise an ARM build for Apple Silicon. This guide does not propose installation or native virtualization on your Mac. You can explore the web demo and follow compatibility developments.'), true));
      const actions = el('div', null, 'hub-actions'); actions.append(openAction('hardware')); content.append(actions, sources(['quick']));
      return;
    }
    const modeGroup = el('fieldset', null, 'hub-field-group');
    modeGroup.append(el('legend', tr('Come vuoi iniziare?', 'How would you like to start?')));
    modeGroup.append(filters({ vm: ['Macchina virtuale', 'Virtual machine'], live: ['USB Live', 'Live USB'] }, state.mode, value => {
      state.mode = value; state.step = 0; state.read.clear(); renderPanel(false, '[data-hub-mode="' + value + '"]');
    }, tr('Modalità di prova', 'Trial method')));
    Array.from(modeGroup.querySelectorAll('button')).forEach(b => b.dataset.hubMode = b.dataset.hubFilter);
    content.append(modeGroup);
    const steps = guideSteps();
    const stepnav = el('ol', null, 'hub-guide-stepnav');
    stepnav.setAttribute('aria-label', tr('Passaggi della guida', 'Guide steps'));
    steps.forEach((step, index) => {
      const li = el('li');
      const b = button('', () => { state.step = index; renderPanel(false, '[data-hub-step="' + index + '"]'); }, '');
      b.dataset.hubStep = String(index);
      if (index === state.step) b.setAttribute('aria-current', 'step');
      b.append(el('span', '0' + (index + 1)), el('span', txt(step.short)));
      li.append(b); stepnav.append(li);
    });
    content.append(stepnav);
    const step = steps[state.step];
    const card = el('article', null, 'hub-guide-card');
    card.append(el('h4', txt(step.title)));
    step.paragraphs.forEach(paragraph => card.append(el('p', txt(paragraph))));
    if (step.code) card.append(codeBox(step.code, tr('Verifica SHA-256 · ', 'Verify SHA-256 · ') + hostLabel()));
    if (state.step === 0) card.append(link(tr('Vai al download ufficiale', 'Go to the official download'), '#download'));
    card.append(sources(step.source));
    const checkLine = el('label', null, 'hub-checkline');
    const checked = el('input');
    checked.type = 'checkbox'; checked.id = 'hub-step-read'; checked.checked = state.read.has(state.step);
    const progress = el('span', '', 'hub-guide-progress');
    progress.setAttribute('role', 'status');
    const updateProgress = () => progress.textContent = state.read.size + '/4 ' + tr('passaggi letti', 'steps read');
    checked.addEventListener('change', () => { checked.checked ? state.read.add(state.step) : state.read.delete(state.step); updateProgress(); });
    checkLine.append(checked, el('span', tr('Ho letto questo passaggio. La checklist resta in questa sessione del sito.', 'I have read this step. This checklist stays in the current website session.')));
    card.append(checkLine); content.append(card);
    const footer = el('div', null, 'hub-guide-footer');
    const actions = el('div', null, 'hub-actions');
    const prev = button(tr('Indietro', 'Previous'), () => { state.step = Math.max(0, state.step - 1); renderPanel(false, '[data-hub-step="' + state.step + '"]'); });
    prev.disabled = state.step === 0;
    const next = button(state.step === 3 ? tr('Esplora hardware', 'Explore hardware') : tr('Continua', 'Continue'), () => {
      if (state.step === 3) switchPanel('hardware'); else { state.step++; renderPanel(false, '[data-hub-step="' + state.step + '"]'); }
    }, 'hub-button hub-button--primary');
    actions.append(prev, next); footer.append(progress, actions); content.append(footer); updateProgress();
  }

  function renderRoadmap() {
    content.append(intro('ROADMAP', tr('Quello che c’è. Quello che verrà.', 'What exists. What comes next.'), tr('Una vista trasparente del progetto: implementazioni nei sorgenti, prove da completare e direzioni future.', 'A transparent view of the project: source implementations, validation still needed and future directions.')));
    const list = el('div', null, 'hub-roadmap');
    const count = countNode();
    const update = () => {
      list.replaceChildren();
      const items = ROADMAP.filter(item => state.roadmapFilter === 'all' || item.state === state.roadmapFilter);
      count.textContent = items.length + tr(' aree del progetto', ' project areas');
      items.forEach(item => {
        const details = el('details');
        const summary = el('summary');
        summary.append(el('span', String(ROADMAP.indexOf(item) + 1).padStart(2, '0')), el('strong', txt(item.title)), badge(txt(LABELS.roadmap[item.state]), item.state), icon('chevron'));
        const body = el('div', null, 'hub-roadmap-body');
        body.append(el('p', txt(item.body)), sources(item.sources));
        if (item.action) { const actions = el('div', null, 'hub-actions'); actions.append(openAction(item.action)); body.append(actions); }
        details.append(summary, body); list.append(details);
      });
    };
    content.append(filters(LABELS.roadmap, state.roadmapFilter, value => { state.roadmapFilter = value; update(); }), count, list);
    content.append(el('p', tr('Quadro editoriale del 15 dicembre 2026: base RC4 e componenti di sviluppo Aurora. “Nel codice” descrive un’implementazione, non una certificazione Stable. Gli obiettivi futuri non hanno una data di consegna garantita.', 'Editorial snapshot from 15 December 2026: RC4 baseline and Aurora development components. “In source” describes an implementation, not Stable certification. Future goals have no guaranteed delivery date.'), 'hub-editorial-note'));
    update();
  }

  function renderHardware() {
    content.append(intro('HARDWARE', tr('Compatibilità, con le prove.', 'Compatibility, with evidence.'), tr('Ogni risultato mantiene il proprio ambito e la propria versione. Cerca una configurazione o filtra lo stato delle verifiche.', 'Each result retains its scope and version. Search for a configuration or filter by verification status.')));
    content.append(notice(tr('Nessun elenco di PC certificati.', 'No certified-PC list.'), tr('Le prove RC4 in macchina virtuale sono documentate per artifact precisi; non certificano un portatile reale. La tabella riporta solo evidenze documentate e limiti dichiarati.', 'RC4 virtual-machine tests are documented for specific artifacts; they do not certify a physical laptop. This table includes only documented evidence and stated limitations.')));
    const count = countNode();
    const scroller = el('div', null, 'hub-table-scroll');
    scroller.tabIndex = 0;
    scroller.setAttribute('aria-label', tr('Tabella compatibilità, scorribile orizzontalmente', 'Compatibility table, horizontally scrollable'));
    const table = el('table', null, 'hub-hardware-table');
    table.append(el('caption', tr('Evidenze del progetto · Qualifica RC4 / storico RC3', 'Project evidence · RC4 qualification / RC3 history')));
    const head = el('thead'); const header = el('tr');
    [tr('Configurazione', 'Configuration'), tr('Ambito', 'Scope'), tr('Stato', 'Status'), tr('Fonte', 'Source')].forEach(value => { const th = el('th', value); th.scope = 'col'; header.append(th); });
    head.append(header); const body = el('tbody'); table.append(head, body); scroller.append(table);
    const update = () => {
      const rows = HARDWARE.filter(item => (state.hardwareFilter === 'all' || item.state === state.hardwareFilter) && matches(state.hardwareQuery, [item.name, item.scope, item.detail, item.keywords]));
      count.textContent = rows.length + tr(rows.length === 1 ? ' voce trovata' : ' voci trovate', rows.length === 1 ? ' entry found' : ' entries found');
      body.replaceChildren();
      rows.forEach(item => {
        const row = el('tr');
        const status = el('td'); status.append(badge(txt(item.detail), item.state));
        const source = el('td'); source.append(link(tr('Rapporto', 'Evidence'), SOURCES[item.source].url));
        row.append(el('td', txt(item.name)), el('td', txt(item.scope)), status, source); body.append(row);
      });
      if (!rows.length) { const row = el('tr'); const td = el('td', tr('Nessuna evidenza corrispondente. Una voce assente non significa compatibilità né incompatibilità.', 'No matching evidence. An absent entry means neither compatibility nor incompatibility.')); td.colSpan = 4; row.append(td); body.append(row); }
    };
    content.append(searchField('hub-hardware-query', tr('Cerca hardware o configurazioni', 'Search hardware or configurations'), tr('Intel, NVIDIA, Mac, UEFI…', 'Intel, NVIDIA, Mac, UEFI…'), state.hardwareQuery, value => { state.hardwareQuery = value; update(); }));
    content.append(filters(LABELS.hardware, state.hardwareFilter, value => { state.hardwareFilter = value; update(); }), count, scroller);
    content.append(el('p', tr('Sui display piccoli puoi scorrere la tabella. Consulta il rapporto della ISO scaricata per verifiche più recenti. Hai un risultato riproducibile? Condividilo come segnalazione hardware.', 'On small displays, scroll the table horizontally. Check the downloaded ISO’s report for newer tests. Have a reproducible result? Share it as a hardware report.'), 'hub-table-help'));
    const actions = el('div', null, 'hub-actions');
    actions.append(button(tr('Prepara una prova hardware', 'Prepare a hardware report'), () => { state.issueType = 'hardware'; switchPanel('community'); }, 'hub-button hub-button--primary'));
    content.append(actions, sources(['quick', 'rc3'])); update();
  }

  function reportTemplate() {
    return {
      schema_version: 1,
      kind: 'aether-community-performance-template',
      status: 'template-not-measured',
      prepared_at_utc: new Date().toISOString(),
      planned_profile: state.profile,
      planned_duration_seconds: state.duration,
      release: { version: null, iso_sha256: null, kernel: null, installation: null },
      hardware: { model: null, cpu: null, gpu: null, ram_gib: null, firmware: null, battery_design_wh: null, battery_full_wh: null },
      conditions: { display_brightness: null, display_refresh_hz: null, network: null, bluetooth: null, peripherals: null, ambient_temperature_c: null, workload: null },
      measurement_source: null,
      measurements: [{ run: 1, duration_seconds: null, idle_ram_mib: null, mean_cpu_percent: null, mean_battery_discharge_w: null, energy_wh: null, notes: null }],
      evidence_files: [],
      note: 'Template only. Null means not supplied, never zero consumption. Do not mix battery, CPU-package and wall measurements. Review personal information before publishing.'
    };
  }
  function markdownTemplate() {
    const it = state.language === 'it';
    return [
      '# Aether OS · Performance report', '',
      it ? '> Modello da compilare. Nessuna misura è stata eseguita da questo sito.' : '> Template to complete. This website has not performed any measurement.', '',
      '## ' + tr('Identità della prova', 'Test identity'),
      '- ' + tr('Versione Aether / commit', 'Aether version / commit') + ': ',
      '- ISO SHA-256: ', '- Kernel / firmware: ',
      '- ' + tr('Sessione (installato / Live / VM)', 'Session (installed / Live / VM)') + ': ',
      '- ' + tr('Modello, CPU, GPU, RAM', 'Model, CPU, GPU, RAM') + ': ',
      '- ' + tr('Batteria: capacità nominale / attuale (Wh)', 'Battery: design / current capacity (Wh)') + ': ', '',
      '## ' + tr('Condizioni pianificate', 'Planned conditions'),
      '- ' + tr('Profilo previsto', 'Planned profile') + ': ' + state.profile,
      '- ' + tr('Durata prevista per prova', 'Planned duration per run') + ': ' + state.duration + ' s',
      '- ' + tr('Luminosità e refresh dello schermo', 'Display brightness and refresh rate') + ': ',
      '- ' + tr('Rete, Bluetooth, periferiche', 'Network, Bluetooth, peripherals') + ': ',
      '- ' + tr('Carico di lavoro e temperatura ambiente', 'Workload and ambient temperature') + ': ',
      '- ' + tr('Origine della misura (batteria / package CPU / presa)', 'Measurement source (battery / CPU package / wall outlet)') + ': ', '',
      '## ' + tr('Risultati reali', 'Actual results'),
      '| ' + tr('Prova', 'Run') + ' | ' + tr('Durata (s)', 'Duration (s)') + ' | RAM (MiB) | CPU (%) | ' + tr('Scarica batteria (W)', 'Battery discharge (W)') + ' | Wh |',
      '| --- | --- | --- | --- | --- | --- |', '| 1 | — | — | — | — | — |', '| 2 | — | — | — | — | — |', '| 3 | — | — | — | — | — |', '',
      tr('Un trattino indica un dato non compilato. Non sostituirlo con zero. RAPL misura il package CPU, non il computer intero. Una VM non misura l’autonomia fisica.', 'A dash means no value was supplied. Do not replace it with zero. RAPL measures the CPU package, not the whole computer. A VM does not measure physical battery life.'), '',
      '## ' + tr('Evidenze e limiti', 'Evidence and limitations'),
      '- ' + tr('File del benchmark e diagnostica verificati prima di condividere', 'Benchmark and diagnostic files reviewed before sharing') + ': ',
      '- ' + tr('Metodo, ripetizioni, anomalie e limiti', 'Method, repetitions, anomalies and limitations') + ': ', '',
      tr('Riferimento metodologia: ', 'Method reference: ') + SOURCES.power.url, ''
    ].join('\n');
  }
  function downloadFile(name, data, mime, status) {
    try {
      const blob = new Blob([data], { type: mime });
      const url = URL.createObjectURL(blob);
      const anchor = el('a'); anchor.href = url; anchor.download = name; anchor.hidden = true;
      document.body.append(anchor); anchor.click(); anchor.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      status.textContent = tr('Download del modello avviato. Compilalo con misure reali prima di condividerlo.', 'Template download started. Fill it with actual measurements before sharing.');
    } catch (_) {
      status.textContent = tr('Il browser non ha avviato il download. Consulta la metodologia e riprova.', 'The browser could not start the download. Check the method and try again.');
    }
  }
  function renderLab() {
    content.append(intro('PERFORMANCE LAB', tr('Le misure fanno la differenza.', 'Measurements make the difference.'), tr('Un metodo comune per risultati confrontabili. Prepara la tua prova e conserva il contesto insieme ai numeri.', 'A shared method for comparable results. Prepare your test and keep the context alongside the numbers.')));
    const blank = el('div', null, 'hub-lab-empty');
    const sign = el('span', '—', 'hub-lab-sign'); sign.setAttribute('aria-hidden', 'true');
    const words = el('div'); words.append(el('strong', tr('Risultati fisici da pubblicare.', 'Physical results await publication.')), el('p', tr('Non mostriamo valori dimostrativi di RAM, watt o autonomia. Le prove in VM e i test del codice non sostituiscono una misura sul dispositivo reale.', 'We do not display demonstration RAM, power or battery-life values. VM and code tests do not replace a physical-device measurement.')));
    blank.append(sign, words); content.append(blank);
    const method = [
      [['Dichiara il sistema.', 'Identify the system.'], ['Registra versione, SHA-256 della ISO, hardware e tipo di sessione. Tieni separate prove Live, installate e virtuali.', 'Record the version, ISO SHA-256, hardware and session type. Keep Live, installed and virtual tests separate.']],
      [['Mantieni le condizioni.', 'Keep conditions consistent.'], ['Usa lo stesso schermo, luminosità, refresh, rete, periferiche e carico di lavoro. Indica lo stato della batteria.', 'Use the same display, brightness, refresh rate, network, peripherals and workload. Record battery condition.']],
      [['Lascia finire l’avvio.', 'Let startup work finish.'], ['Attendi le attività iniziali. Per misurare la scarica della batteria, scollega l’alimentatore. Usa una durata di almeno dieci minuti.', 'Wait for initial tasks to finish. Disconnect AC when measuring battery discharge. Use a duration of at least ten minutes.']],
      [['Conserva i dati originali.', 'Keep the original data.'], ['Ripeti la prova nelle stesse condizioni e riporta il metodo. I dati non disponibili restano tali: RAPL e watt della batteria misurano ambiti diversi.', 'Repeat under the same conditions and report the method. Unavailable data stays unavailable: RAPL and battery watts measure different scopes.']]
    ];
    const list = el('ol', null, 'hub-method-list');
    method.forEach(item => { const li = el('li'); const body = el('div'); body.append(el('strong', txt(item[0])), el('p', txt(item[1]))); li.append(body); list.append(li); });
    content.append(list, el('h4', tr('Prepara la raccolta.', 'Prepare data collection.'), 'hub-subheading'));
    const row = el('div', null, 'hub-form-row');
    const profileField = el('div', null, 'hub-form-field'); const profileLabel = el('label', tr('Profilo da impostare in Aether', 'Profile to select in Aether')); profileLabel.htmlFor = 'hub-lab-profile';
    const profile = el('select'); profile.id = 'hub-lab-profile';
    [['efficiency', ['Efficienza', 'Efficiency']], ['balanced', ['Bilanciato', 'Balanced']], ['ultra', 'Ultra'], ['performance', ['Prestazioni', 'Performance']]].forEach(([value, name]) => { const opt = el('option', txt(name)); opt.value = value; profile.append(opt); });
    profile.value = state.profile; profileField.append(profileLabel, profile);
    const durationField = el('div', null, 'hub-form-field'); const durationLabel = el('label', tr('Durata della raccolta', 'Collection duration')); durationLabel.htmlFor = 'hub-lab-duration';
    const duration = el('select'); duration.id = 'hub-lab-duration';
    [600, 900, 1800].forEach(value => { const opt = el('option', (value / 60) + tr(' minuti', ' minutes')); opt.value = String(value); duration.append(opt); }); duration.value = String(state.duration); durationField.append(durationLabel, duration);
    row.append(profileField, durationField); content.append(row);
    const command = el('div');
    const drawCommand = () => {
      const filename = 'aether-' + state.profile + '-' + state.stamp + '.json';
      command.replaceChildren(codeBox('aether-power benchmark --duration ' + state.duration + " --output '" + filename + "'", tr('Da eseguire nel terminale Aether', 'Run in the Aether terminal')));
    };
    profile.addEventListener('change', () => { if (['efficiency', 'balanced', 'ultra', 'performance'].includes(profile.value)) state.profile = profile.value; drawCommand(); });
    duration.addEventListener('change', () => { if ([600, 900, 1800].includes(Number(duration.value))) state.duration = Number(duration.value); drawCommand(); });
    content.append(command, el('p', tr('Imposta prima il profilo in Aether Control. Il comando raccoglie dati, non cambia il profilo. Eseguilo come utente normale; il file di output deve essere nuovo. Il sito prepara il comando e non avvia il benchmark.', 'Select the profile in Aether Control first. This command collects data; it does not change the profile. Run it as a normal user; the output file must be new. This website prepares the command and does not run the benchmark.'), 'hub-small-copy'));
    content.append(el('h4', tr('Un report pronto da compilare.', 'A report ready to fill in.'), 'hub-subheading'));
    content.append(el('p', tr('Scarica un modello locale. I campi delle misure sono vuoti e nessun dato viene inviato.', 'Download a local template. Measurement fields are empty and no data is sent.'), 'hub-small-copy'));
    const status = el('p', '', 'hub-download-status'); status.id = 'hub-template-status'; status.setAttribute('role', 'status');
    const actions = el('div', null, 'hub-actions');
    const md = button(tr('Modello Markdown', 'Markdown template'), () => downloadFile('Aether-Performance-Report.md', markdownTemplate(), 'text/markdown;charset=utf-8', status), 'hub-button hub-button--primary'); md.id = 'hub-download-markdown';
    const json = button(tr('Modello JSON', 'JSON template'), () => downloadFile('Aether-Performance-Report.json', JSON.stringify(reportTemplate(), null, 2) + '\n', 'application/json;charset=utf-8', status)); json.id = 'hub-download-json';
    actions.append(md, json); content.append(actions, status, sources(['power', 'quick', 'api'])); drawCommand();
  }

  function renderApps() {
    content.append(intro(tr('APP ED ECOSISTEMA', 'APPS & ECOSYSTEM'), tr('Gli strumenti, al loro posto.', 'Tools in their place.'), tr('Applicazioni originali Aether e software Linux integrato. Le etichette distinguono la base RC4 dalle novità del ramo di sviluppo Aurora.', 'Original Aether applications and integrated Linux software. Labels separate the RC4 baseline from new components on the Aurora development branch.')));
    const count = countNode(); const list = el('div', null, 'hub-app-list');
    const update = () => {
      list.replaceChildren();
      const items = APPS.filter(item => (state.appFilter === 'all' || item.state === state.appFilter) && matches(state.appQuery, [item.name, item.description, item.keywords]));
      count.textContent = items.length + tr(' voci nel catalogo', ' catalog entries');
      items.forEach(item => {
        const row = el('article', null, 'hub-app'); const mark = el('span', item.mark, 'hub-app-icon'); mark.setAttribute('aria-hidden', 'true');
        const body = el('div'); body.append(el('h4', item.name), badge(txt(LABELS.apps[item.state]), item.state), el('p', txt(item.description)), link(tr('Funzioni documentate', 'Documented features'), SOURCES[item.source].url));
        row.append(mark, body); list.append(row);
      });
      if (!items.length) list.append(empty(tr('Prova il nome dell’app, una funzione o un’altra categoria.', 'Try an app name, a function or another category.')));
    };
    content.append(searchField('hub-app-query', tr('Cerca app o funzioni', 'Search apps or features'), tr('File, musica, browser…', 'Files, music, browser…'), state.appQuery, value => { state.appQuery = value; update(); }));
    content.append(filters(LABELS.apps, state.appFilter, value => { state.appFilter = value; update(); }), count, list);
    content.append(el('p', tr('Catalogo informativo dei componenti documentati, non uno store web. I programmi si installano e si aprono nel sistema operativo. Le app dei progetti esterni conservano nome, manutenzione e licenze.', 'An informational catalog of documented components, not a web store. Programs are installed and launched in the operating system. External projects retain their names, maintenance and licenses.'), 'hub-editorial-note'));
    update();
  }

  function issueDraft() {
    const names = { bug: ['Problema', 'Bug'], feature: ['Proposta', 'Feature'], hardware: ['Prova hardware', 'Hardware report'] };
    const heading = state.issueTitle.trim() || txt(names[state.issueType]) + ' Aether OS';
    const type = state.issueType;
    const template = type === 'feature'
      ? [tr('## Esigenza', '## Need'), state.issueBody.trim() || tr('Descrivi cosa vuoi ottenere.', 'Describe what you want to accomplish.'), '', tr('## Proposta', '## Proposal'), '', tr('## Alternative considerate', '## Alternatives considered'), '']
      : type === 'hardware'
        ? [tr('## Hardware e versione', '## Hardware and version'), '- Aether OS: ', '- ISO SHA-256: ', '- ' + tr('Modello / CPU / GPU', 'Model / CPU / GPU') + ': ', '- ' + tr('Live o installato', 'Live or installed') + ': ', '', tr('## Prova eseguita', '## Test performed'), state.issueBody.trim() || '', '', tr('## Esito e limiti', '## Result and limitations'), '', tr('## Evidenze', '## Evidence'), tr('Allega solo rapporti rivisti da te, senza credenziali o dati personali.', 'Attach only reports you have reviewed, without credentials or personal data.')]
        : [tr('## Ambiente', '## Environment'), '- Aether OS: ', '- ' + tr('Hardware / VM', 'Hardware / VM') + ': ', '', tr('## Cosa succede', '## Observed behavior'), state.issueBody.trim() || '', '', tr('## Passaggi per riprodurre', '## Steps to reproduce'), '1. ', '', tr('## Risultato atteso', '## Expected behavior'), '', tr('## Evidenze', '## Evidence'), tr('Aggiungi eventuali log dopo averli controllati.', 'Add any logs after reviewing them.')];
    return { title: heading.slice(0, 100), body: template.join('\n') };
  }
  function renderCommunity() {
    content.append(intro('COMMUNITY', tr('Facciamolo crescere insieme.', 'Help it grow, together.'), tr('Un problema riproducibile, una proposta concreta, una prova hardware: ogni contributo può migliorare Aether.', 'A reproducible issue, a concrete proposal, a hardware test: every contribution can improve Aether.')));
    const links = el('div', null, 'hub-community-links');
    links.append(link(tr('Codice sorgente', 'Source code'), REPO), link(tr('Issue aperte', 'Open issues'), REPO + '/issues'), link(tr('Ricostruisci Aether', 'Build Aether'), SOURCES.build.url)); content.append(links);
    content.append(el('h4', tr('Prepara una bozza.', 'Prepare a draft.'), 'hub-subheading'));
    content.append(filters({ bug: ['Segnala un problema', 'Report a bug'], feature: ['Proponi una funzione', 'Suggest a feature'], hardware: ['Condividi una prova', 'Share a test'] }, state.issueType, value => { state.issueType = value; update(); }, tr('Tipo di contributo', 'Contribution type')));
    const titleField = el('div', null, 'hub-form-field'); const titleLabel = el('label', tr('Titolo', 'Title')); titleLabel.htmlFor = 'hub-issue-title';
    const title = el('input'); title.id = 'hub-issue-title'; title.type = 'text'; title.maxLength = 100; title.value = state.issueTitle; title.placeholder = tr('Una frase chiara sul tuo contributo', 'One clear sentence about your contribution'); titleField.append(titleLabel, title);
    const bodyField = el('div', null, 'hub-form-field'); const bodyLabel = el('label', tr('Descrizione iniziale', 'Initial description')); bodyLabel.htmlFor = 'hub-issue-body';
    const body = el('textarea'); body.id = 'hub-issue-body'; body.maxLength = 700; body.rows = 5; body.value = state.issueBody; body.placeholder = tr('Scrivi qui i dettagli utili. Puoi completare la bozza su GitHub.', 'Add helpful details here. You can complete the draft on GitHub.'); bodyField.append(bodyLabel, body);
    const fields = el('div', null, 'hub-form-row'); fields.style.flexDirection = 'column'; fields.append(titleField, bodyField); content.append(fields);
    const preview = el('details', null, 'hub-issue-preview'); preview.append(el('summary', tr('Anteprima della bozza', 'Draft preview'))); const pre = el('pre'); preview.append(pre); content.append(preview);
    const actions = el('div', null, 'hub-actions'); const publish = link(tr('Apri la bozza su GitHub', 'Open draft on GitHub'), REPO + '/issues/new', 'hub-button hub-button--primary'); publish.id = 'hub-issue-open'; actions.append(publish); content.append(actions);
    content.append(el('p', tr('La bozza viene preparata nel browser. Il pulsante apre GitHub; la segnalazione viene pubblicata solo quando premi Submit su GitHub. Può essere richiesto l’accesso al tuo account.', 'The draft is prepared in your browser. The button opens GitHub; your report is published only when you press Submit on GitHub. You may need to sign in.'), 'hub-editorial-note'));
    function update() {
      const draft = issueDraft(); const url = new URL(REPO + '/issues/new');
      url.searchParams.set('title', draft.title); url.searchParams.set('body', draft.body);
      publish.href = url.href; pre.textContent = '# ' + draft.title + '\n\n' + draft.body;
    }
    title.addEventListener('input', () => { state.issueTitle = title.value.slice(0, 100); update(); });
    body.addEventListener('input', () => { state.issueBody = body.value.slice(0, 700); update(); }); update();
  }

  function translateStatic() {
    [$('hub'), $('aether-hub')].filter(Boolean).forEach(scope => {
      scope.querySelectorAll('[data-it][data-en]').forEach(node => { node.textContent = node.dataset[state.language]; });
      scope.querySelectorAll('[data-hub-label-it][data-hub-label-en]').forEach(node => {
        node.setAttribute('aria-label', node.getAttribute('data-hub-label-' + state.language));
      });
      scope.querySelectorAll('[data-hub-placeholder-it][data-hub-placeholder-en]').forEach(node => {
        node.setAttribute('placeholder', node.getAttribute('data-hub-placeholder-' + state.language));
      });
    });
  }
  function renderPanel(resetScroll = true, focusSelector = '') {
    if (!content) return;
    const previousScroll = content.scrollTop;
    content.replaceChildren();
    const renderers = { install: renderInstall, help: renderHelp, roadmap: renderRoadmap, hardware: renderHardware, lab: renderLab, apps: renderApps, community: renderCommunity };
    renderers[state.panel]();
    if (dialog) dialog.querySelectorAll('[data-hub-tab]').forEach(node => {
      if (node.dataset.hubTab === state.panel) node.setAttribute('aria-current', 'page'); else node.removeAttribute('aria-current');
    });
    content.scrollTop = resetScroll ? 0 : previousScroll;
    if (dialog && dialog.open) {
      const target = focusSelector ? content.querySelector(focusSelector) : resetScroll ? $('hub-panel-title') : null;
      if (target) target.focus({ preventScroll: true });
    }
  }
  function switchPanel(panel) {
    const next = panel === 'guide' ? 'install' : panel;
    if (!PANELS.includes(next)) return;
    state.panel = next;
    renderPanel(true);
  }
  function setLanguage(value) {
    state.language = (typeof value === 'object' && value !== null ? value.language : value) === 'en' ? 'en' : 'it';
    translateStatic();
    if (dialog && dialog.open) renderPanel(false);
  }
  function open(panel = 'install', options = {}) {
    if (!initialized) init({ language: document.documentElement.lang });
    if (!dialog || !content) return false;
    const next = panel === 'guide' ? 'install' : panel;
    if (!PANELS.includes(next)) return false;
    if (typeof options.query === 'string') { state.helpQuery = options.query.slice(0, 160); state.helpCategory = 'all'; state.article = ''; }
    if (typeof options.article === 'string' && DOCS.some(doc => doc.id === options.article)) state.article = options.article;
    if (!dialog.open) {
      returnFocus = document.activeElement;
      previousOverflow = document.body.style.overflow;
      document.body.style.overflow = 'hidden';
      if (typeof dialog.showModal === 'function') dialog.showModal(); else dialog.setAttribute('open', '');
    }
    switchPanel(next);
    return true;
  }
  function close() {
    if (!dialog || !dialog.open) return;
    if (typeof dialog.close === 'function') dialog.close(); else dialog.removeAttribute('open');
    document.body.style.overflow = previousOverflow;
    if (returnFocus && returnFocus.isConnected && typeof returnFocus.focus === 'function') returnFocus.focus({ preventScroll: true });
  }
  function init(options = {}) {
    if (initialized) { if (options.language) setLanguage(options.language); return; }
    dialog = $('aether-hub'); content = $('hub-content');
    if (!dialog || !content) return;
    initialized = true;
    setLanguage(options.language || document.documentElement.lang);
    document.addEventListener('click', event => {
      const target = event.target instanceof Element ? event.target.closest('[data-hub-open]') : null;
      if (!target) return;
      event.preventDefault(); open(target.dataset.hubOpen);
    });
    dialog.querySelectorAll('[data-hub-tab]').forEach(tab => tab.addEventListener('click', () => switchPanel(tab.dataset.hubTab)));
    dialog.querySelectorAll('[data-hub-close]').forEach(b => b.addEventListener('click', close));
    dialog.addEventListener('cancel', event => { event.preventDefault(); close(); });
    dialog.addEventListener('click', event => { if (event.target === dialog) close(); });
    dialog.addEventListener('keydown', event => {
      if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); close(); }
      if (event.key !== 'Tab' || typeof dialog.showModal === 'function') return;
      const nodes = Array.from(dialog.querySelectorAll('button:not(:disabled),a[href],input,select,textarea,[tabindex="0"]')).filter(node => !node.hidden && node.offsetParent !== null);
      if (!nodes.length) return;
      const first = nodes[0], last = nodes[nodes.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    });
    const home = $('hub-home-search');
    if (home) home.addEventListener('submit', event => {
      event.preventDefault(); const input = $('hub-home-query'); open('help', { query: input ? input.value : '' });
    });
  }
  window.AetherHub = Object.freeze({ init, setLanguage, open, close });
})();
