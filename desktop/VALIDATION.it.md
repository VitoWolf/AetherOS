# Verifica del desktop Aether

**Versione:** 1.0.0-rc.1  
**Base verificata:** pacchetti Debian 13, Plasma 6.3.6 e Qt 6.  
**Data del rapporto:** 14 dicembre 2026.  
**Ambito:** strato desktop; questo rapporto non certifica l'intera ISO.

## Esiti riproducibili

| Verifica | Esito osservato | Limite |
|---|---|---|
| Suite iniziale `python3 desktop/tests/test_desktop.py` | 11 test superati | Sono prove di policy, formato e installazione in una directory temporanea |
| Regressione mirata del fattore animazioni | **1 caso superato**, successivo alla suite iniziale | Configurazioni iniziali e 16 combinazioni profilo/effetti a zero; blur invariato. Il caso statico è distinto dal collaudo runtime della ISO |
| Sintassi Python, shell e JavaScript | Superata | Non sostituisce l'esecuzione di una sessione |
| Installazione mediante `install-desktop.sh` | File, riferimenti e preferenze iniziali presenti nella destinazione di staging | Non modifica account già esistenti |
| Desktop nella ISO UEFI avviata in QEMU | **PASS visivo:** wallpaper, barra superiore, orologio e dock con tutti e sei i collegamenti visibili nella sessione Wayland | Avvio iniziale lento con TCG e rendering software; non è una misura di prestazioni del computer fisico |
| Wallpaper Stillwater | Visualizzato sia nel test nested sia nel framebuffer reale della VM | Non è una misura del costo GPU su hardware |
| Palette e policy effetti | Passaggio scuro/chiaro, blur disattivato/automatico e notifiche di configurazione riusciti | Il compositing nested presenta errori OpenGL |
| Aether Island in Plasma | QML originale caricato, metadati e artwork visualizzati | Fixture MPRIS, senza riproduzione audio fisica |
| Comandi MPRIS | Sequenza `Pause`, `Play`, `Next`, `Previous`, `Raise` ricevuta correttamente dal player di prova | Non copre ogni player disponibile |
| Pannelli nel framebuffer nested | Non visibili nelle immagini iniziali acquisite, anche con blur disattivato | La successiva VM ha mostrato correttamente entrambi i pannelli |
| Giunzioni degli SVG di superficie | **192 render KSvg superati** dopo correzione di una fessura visibile nel dock | Verifica della geometria degli asset, non una qualificazione di tutte le GPU |
| Boot ISO e login UEFI | Desktop raggiunto nella VM | Installer, altri modi di avvio e lock screen appartengono al collaudo generale |
| Candidata finale: installazione e boot dal disco | **PASS:** 38 operazioni, avvio senza ISO, sessione Wayland e Control renderizzato | Perimetro QEMU; nessuna certificazione dell'hardware fisico |
| Candidata finale: Live USB in BIOS | **PASS:** desktop visibile, cinque servizi di sistema e tre desktop attivi | Entry diagnostica, 2 CPU virtuali/3072 MiB assegnati; nessuna installazione BIOS o misura di risorse minime |
| S3/deep nella VM installata | **PARZIALE:** kernel e servizi riprendono, display inattivo/nero con timeout virtio_gpu | Ripresa grafica FAIL anche dopo sblocco; non attribuita automaticamente alle GPU fisiche |
| Consumi, sospensione, touchpad, più monitor | Non misurati su hardware fisico | Nessuna promessa di watt, RAM o autonomia derivata da questi test |

I test statici verificano anche l'assenza di polling nella Island, le maschere
nine-slice del tema, l'assenza di script e riferimenti esterni negli SVG, la
limitazione degli effetti in Ultra, l'uso di argomenti espliciti nei processi
avviati e la scrittura atomica delle preferenze. L'installer rifiuta `/` come
destinazione.

`qmllint` termina senza errori bloccanti ma non risolve completamente i tipi
registrati dinamicamente da Plasma. Per questo il risultato utile per la Island
è il successivo caricamento nell'effettivo runtime Plasma, non il solo lint.

## Prova MPRIS effettivamente eseguita

`tests/mpris-smoke.py` avvia un bus di prova e un player MPRIS controllato,
carica una copia temporanea del QML di produzione con callback di osservazione,
e verifica le chiamate arrivate al player. Non installa dati simulati o
strumentazione nel widget distribuito. L'esito registrato è:

```json
{
  "result": "PASS",
  "widget": "Aether Island",
  "transportCalls": ["Pause", "Play", "Next", "Previous", "Raise"],
  "runtime": "Plasma 6.3 / real MPRIS D-Bus fixture",
  "scope": "metadata and transport API; not a physical audio output test"
}
```

Il widget di produzione usa notifiche MPRIS, senza timer per aggiornare una
posizione, grafici audio simulati o comandi di shell periodici.

## Sessione nested: risultato e limiti

Il test usa Xvfb su TCP, Qt software rendering e un bus D-Bus locale temporaneo.
Questa configurazione serve a esercitare Plasma nell'ambiente di costruzione,
che impedisce la creazione di socket Unix. Non è la configurazione della ISO:
il sistema distribuito mantiene il bus e i servizi standard.

I log mostrano errori di creazione dei socket KIO, assenza del bus di sistema e
dei servizi UDisks, mancata connessione PipeWire, errori del framebuffer OpenGL
usato dal compositor. Nel framebuffer sono visibili il wallpaper e una finestra
di errore KIO; i due pannelli non sono visibili. Disattivare il blur non li ha
resi visibili. Quindi **non è corretto attribuire la loro assenza esclusivamente
al blur**, né considerare quella singola prova un collaudo grafico completo.
La successiva verifica nella VM, descritta sotto, ha mostrato i pannelli.

Il layout interrogato via D-Bus contiene:

- pannello superiore da 40 px con menu applicazioni, menu globale, spacer,
  Island, area di sistema, collegamento al Control Center e orologio;
- dock inferiore da 68 px con gestore delle icone delle applicazioni.

La configurazione del pannello superiore richiede visibilità permanente;
quella del dock richiede di evitare le finestre sovrapposte. Le proprietà usate
sono presenti nell'API di Plasma 6.3. La configurazione dell'area di sistema è
stata verificata nel suo contenitore privato, dove Plasma la legge.

### Diagnosi fondata sul codice upstream

In Plasma 6.3 una finestra pannello viene creata inizialmente invisibile e
mostrata solo quando il contenitore segnala `isUiReady()`. Il valore dipende
dall'avvio del contenitore e dal completamento dei suoi applet. Inoltre
`ShellCorona::createWaitingPanels()` rimanda la creazione della vista se non
trova lo schermo e la corrispondente vista desktop.

Questi due punti spiegano perché un elenco corretto di contenitori non basta a
provare il rendering. **Non dimostrano quale condizione sia fallita nel test
nested.** La successiva VM ha infine visualizzato l'intero desktop senza
modifiche alla geometria del layout o ai collegamenti.

Riferimenti di implementazione:

- [KDE libplasma 6.3, ContainmentView](https://github.com/KDE/libplasma/blob/Plasma/6.3/src/plasmaquick/containmentview.cpp)
- [KDE libplasma 6.3, Containment e stato di inizializzazione](https://github.com/KDE/libplasma/blob/Plasma/6.3/src/plasma/containment.cpp)
- [KDE Plasma Workspace 6.3, creazione pannelli](https://github.com/KDE/plasma-workspace/blob/Plasma/6.3/shell/shellcorona.cpp)
- [KDE Plasma Workspace 6.3, scripting dei pannelli](https://github.com/KDE/plasma-workspace/blob/Plasma/6.3/shell/scripting/panel.cpp)

## Desktop osservato nel guest QEMU

La ISO è stata avviata tramite UEFI in QEMU, con acceleratore CPU TCG,
virtio-vga e rendering Mesa llvmpipe. KWin ha confermato una sessione Wayland
con DRM atomic, OpenGL su EGL e un output attivo. Il framebuffer da 1440 × 900
ha successivamente mostrato Stillwater, la barra superiore completa e il dock
centrato con Dolphin, Firefox ESR, Konsole, Gwenview, Discover e Aether Control.

Le prime catture erano nere, poi mostravano una barra incompleta e un dock
vuoto; il processo stava ancora inizializzando e compilando le risorse. La
cattura completa è arrivata senza cambiare wallpaper o geometria. Non si può
trasformare la latenza di questo ambiente con CPU emulata e rendering software
in una misura dei tempi di avvio o dei consumi di un portatile reale.

### Correzione della giunzione del dock

Nel frame completo era presente una fessura tra gli angoli e i lati del dock.
La stessa fessura è stata riprodotta con la libreria KSvg installata nella
rootfs, usata in sola lettura per il test. Il tratto del bordo estendeva il
rettangolo sorgente da 32 a 33 pixel: lo stiramento dell'elemento amplificava il
mezzo pixel trasparente a ciascun estremo. I bordi sono stati convertiti in
forme riempite contenute nei limiti esatti di ogni elemento.

Il test `tests/frame-render.cpp` ha verificato **192 combinazioni** dei dodici
asset, dei prefissi normale e floating, di due dimensioni e dei fattori di
scala 1, 1,05, 1,25 e 2. Il vecchio asset fallisce il controllo per una fessura
trasparente; tutti gli asset corretti lo superano. Il confronto visivo isolato
prima/dopo conferma la rimozione della discontinuità. Non sono stati aggiunti
shader o processi al tema.

Le immagini e i log della VM appartengono al rapporto generale di build;
gli screenshot isolati KSvg sono in `desktop/.reference/frame-before.png` e
`desktop/.reference/frame-after.png`. La correzione sorgente richiede il
normale staging del desktop prima della ricostruzione finale dell'immagine.

## Crash della decorazione durante la conferma di installazione

Il collaudo UEFI della precedente immagine **2340…9cdc**, identificata nel
[rapporto generale](../docs/QA.it.md), ha rilevato un SIGSEGV di KWin al clic
di conferma dell'installazione.
Il backtrace passa per `QPainter::drawImage`, il plugin Breeze,
`QVariantAnimation::valueChanged` e `QUnifiedTimer::updateAnimationTimers`.
La versione installata della decorazione è **Breeze 6.3.5**, con **KWin 6.3.6**.
Questo difetto è distinto dall'interruzione preliminare della VM associata
alla sospetta pressione sulla memoria dell'host.

La mitigazione sorgente imposta **`kdeglobals [KDE] AnimationDurationFactor=0`**
nello skel, nei valori iniziali del tema e nella policy di ogni profilo.
Il [codice ufficiale di Breeze 6.3.5](https://github.com/KDE/breeze/blob/v6.3.5/kdecoration/breezedecoration.cpp)
usa quel fattore globale per la durata di `m_shadowAnimation`. Non è stata
aggiunta una chiave ipotetica specifica della decorazione. Questa scelta
disattiva le durate governate dal fattore globale KDE, mantenendo identica la
policy di sfocatura e senza cambiare superfici, palette o profili energetici.

Il comando seguente è passato con **1 test**, che verifica lo staging dei due
valori iniziali e tutte le 16 combinazioni profilo/preferenza; include un
controllo esplicito che blur, intensità e contrasto mantengano i valori precedenti:

```sh
python3 desktop/tests/test_desktop.py PackagingTests.test_zero_animation_mitigation_is_seeded_and_preserves_profile_blur
```

Il solo test di configurazione non prova la risoluzione del SIGSEGV. La
successiva candidata **7b31…11aa1** ha però superato la conferma, tutte le
**38 operazioni d'installazione** e l'avvio dal disco Btrfs senza ISO, senza
riparazioni manuali del target. La sessione Wayland e Aether Control sono
stati osservati con fattore zero e blur attivo in Efficienza. Questi esiti
sono registrati nel rapporto generale con il checksum completo.

Il successivo ciclo S3/deep ha un esito distinto: kernel e servizi riprendono,
ma il display QEMU rimane inattivo/nero con timeout di pageflip `virtio_gpu`,
anche dopo che il blocco schermo risulta disattivato. La ripresa grafica è
**FAIL**, l'esito complessivo **PARZIALE**; non è una prova sul computer fisico.

## Verifiche ancora necessarie

Su hardware fisico rimangono da collaudare sospensione e ripresa, blocco e
sblocco, gesti touchpad, inserimento e rimozione di monitor, resa del blur
e consumi a batteria. Il risultato parziale S3 della VM non li sostituisce.
Il tema Plymouth statico è stato
controllato nel formato e rispetto alle API dello script upstream; non è stato
ancora osservato durante un boot da questo sottosistema. Le decorazioni Aurorae
originali sono installate come opzione, ma il valore iniziale rimane Breeze.

Il log della prima sessione mostra inoltre che Plasma ha attivato KDE Connect
durante la creazione iniziale della tray, nonostante l'entry di autostart sia
disabilitata e il widget escluso dalla configurazione finale. Quindi tali
impostazioni non certificano, da sole, l'assenza del relativo processo.

I log, screenshot, binari e copie di riferimento del test rimangono in
`desktop/.reference/`, esclusa dai file installati e da includere nelle
esclusioni dell'archivio sorgente. Nessun risultato di questo rapporto giustifica
da solo l'etichetta **Stable**.
