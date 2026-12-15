> **Rapporto storico RC1.** Per il candidato attuale consultare il
> [rapporto RC4](releases/RC4-QUALIFICATION.it.md). I risultati e gli hash
> riportati sotto appartengono esclusivamente alle immagini RC1.

# Aether OS 1.0.0-rc.1 — rapporto di collaudo

**14 dicembre 2026 · x86-64 · Debian 13 · Plasma 6 / Wayland**

**La ISO corrente ha superato audit, ricomposizione, avvio Live UEFI e BIOS,
installazione UEFI offline e avvio del disco installato senza ISO. Login,
desktop, Aether Control, quattro verifiche funzionali e backup dall'interfaccia
sono passati. La prova S3 resta parziale: kernel e servizi riprendono, ma il
display della VM rimane inattivo/nero con timeout virtio_gpu. La versione
rimane una release candidate; hardware fisico e autonomia non sono qualificati.**
Le prove storiche e il recupero mirato della precedente installazione restano
separati dagli esiti di questa immagine.

## Identità dell'immagine corrente

| Voce | Valore |
|---|---|
| File | `Aether-OS-1.0.0-rc.1-amd64.iso` |
| Versione | `1.0.0-rc.1` |
| Dimensione | **1.610.119.168 byte** |
| Volume | `AETHER_OS_100_RC1` |
| Stato | **Collaudo virtuale concluso con limite S3; hardware fisico non qualificato** |

SHA-256 dell'intera ISO corrente:

```text
7b31e200f346ab47f052d0354ac5e14c0539176bd6b07ae2b4478344c0311aa1
```

Questa ricostruzione integra anche la correzione della collisione
`dpkg-divert`. La stessa dimensione delle build precedenti non implica
contenuti identici: tutte le verifiche della consegna devono riferirsi al
checksum corrente.

## Esiti della ISO corrente

| Percorso | Stato | Ambito osservato o ancora da verificare |
|---|---|---|
| Audit statico dei contenuti | **PASS** | Checksum, firme, pacchetti, correzioni e residui sulla ISO corrente |
| Ricomposizione delle quattro parti | **PASS** | Script `.sh` eseguito, SHA-256 e confronto byte per byte con `cmp` |
| Live UEFI da USB virtuale, entry standard | **PASS** | Desktop completamente renderizzato, installer visibile e tre servizi desktop attivi |
| Acquisizione dell'inibitore nel guest | **PASS** | Lock logind reale `shutdown:sleep:idle`, `Aether Installer`, modalità `block` |
| Rilascio dell'inibitore dopo l'installer | **PASS** | Nessun inibitore Aether rimasto; unità `inactive/dead`, `MainPID=0`, `Result=success` |
| Installazione UEFI offline completa | **PASS** | Tutte le 38 operazioni concluse, `completion:succeeded` e schermata di successo |
| Riavvio dal disco installato senza Live | **PASS** | Boot UEFI dallo stesso disco, root Btrfs, login dell'utente installato e nessuna ISO collegata |
| Desktop e Aether Control installati | **PASS** | Sessione Wayland, rendering effettivo di Control e chiamata D-Bus `Show` riuscita |
| Servizi, snapshot, profili e telemetria installati | **4 verifiche PASS** | Servizi avviati al boot, snapshot RO, Ultra → Efficienza, misure assenti rappresentate correttamente |
| Backup dall'interfaccia | **PASS** | Copia locale avviata dai dialoghi e dal pulsante reali; tre file, symlink e copia precedente verificati |
| Sospensione/ripresa S3 nella VM | **PARZIALE** | Kernel e servizi PASS; ripresa grafica FAIL con schermo nero e timeout di pageflip virtio_gpu |
| Live BIOS da USB, entry diagnostica | **PASS** | Stessa ISO corrente, desktop visibile, cinque servizi di sistema e tre desktop attivi; nessuna installazione BIOS eseguita |
| Computer fisico e batteria | **NON ESEGUITO** | Nessuna qualificazione di autonomia, periferiche o sospensione |

Il runner è in `.build/qa-uefi-deliverable/`: **4 CPU virtuali,
4096 MiB di RAM e disco vuoto da 24 GiB**, firmware UEFI, USB virtuale ed
entry Live standard. Il desktop e l'installer sono stati osservati nel
framebuffer reale. KWin (**PID 1968**), Plasma (**PID 2115**) e PowerDevil
(**PID 2155**) risultavano attivi. `busctl` ha confermato il lock dell'installer,
associato al **PID 2182**, con la terna `shutdown:sleep:idle` e modalità `block`.
Il run ha completato copia, cleanup e rigenerazione dell'initramfs, superando
anche il punto della precedente collisione `dpkg-divert`. Alle **13:50:58
CET** il blocco `AETHER_INSTALL_FINISHED` ha registrato tutte le **38
operazioni** e **`completion:succeeded`**. La schermata `install-success.png`
mostra il completamento. Questa prova non ha richiesto riparazioni manuali
del target o esecuzioni sostitutive degli helper.

Dopo il completamento, KWin ha mantenuto il **PID 1968** e i tre servizi
desktop sono rimasti attivi. L'installer è stato chiuso con **Fatto**, lasciando
il riavvio automatico non selezionato. Il controllo `INSTALL_UNLOCK` ha
confermato che `busctl` non elencava più l'inibitore Aether e che l'unità era
`inactive/dead`, con `MainPID=0` e `Result=success`. La VM Live è stata poi
fermata con uscita **0**.

Prima del riavvio, `installation.json` sul target riportava installazione
offline, verifica della firma del repository e firmware EFI. Per raccogliere
il log di avvio è stato aggiunto **solo il collegamento del getty seriale QA**
dopo l'installazione già conclusa, poi sono stati eseguiti unmount e sync.
Il runner `.build/qa-installed-deliverable/` ha avviato lo stesso disco con
**4 CPU virtuali e 4096 MiB di RAM**, senza alcuna ISO e conservando le
variabili OVMF. L'avvio e il login dell'utente installato sono riusciti;
i relativi risultati sono descritti sotto.

Una minimizzazione e un ripristino reali della finestra dell'installer hanno
mantenuto **KWin al PID 1968**. Sono stati osservati il desktop e l'installer
ripristinato al **77%**; quella percentuale non equivale al completamento.

Evidenze: `.build/qa-uefi-deliverable/serial.log`, blocco
`AETHER_INSTALL_FINISHED`, `partitions.png`, `summary.png`, `install-start.png`
e `install-success.png`.

### Sistema installato: avvio e funzioni verificate

Il sistema ha avviato il kernel **`6.12.121+deb13-amd64`** tramite la voce EFI
**Aether**, con root **`/dev/vda2[/@]` Btrfs** e `is_live:false`. Sono presenti
i subvolumi `@`, `@home`, `@cache` e `@log`, la partizione EFI VFAT da 600 MiB
e la swap su `/dev/vda3`. Il manifest d'installazione conferma modalità
offline, firma del repository verificata e firmware EFI.

`dpkg --audit` restituisce **0 senza output** e non risultano unità fallite.
L'utente installato `aetherqa` ha effettuato il login; l'account root è
bloccato. Account Live, pacchetti Live/Calamares e percorsi dell'installer
controllati sono assenti. **TLP e `aether-power` sono partiti automaticamente**,
entrambi `active/exited`, con `Result=success` e `ExecMainStatus=0`; il test
non li ha riavviati e non rileva gestori energetici concorrenti.

La sessione Wayland mantiene attivi KWin (**PID 1954**), Plasma (**PID 2197**)
e PowerDevil (**PID 2248**). I valori KDE letti sono fattore animazioni **0**,
blur **attivo** e intensità **3** in Efficienza; KWin elenca l'effetto blur
fra quelli caricati. Aether Control è stato lanciato realmente come utente,
ha renderizzato la pagina Panoramica e ha risposto alla chiamata D-Bus `Show`
con codice **0**. Lo screenshot `control-overview-ready.png` mostra anche lo
sfondo completo; `control-overview.png` era una cattura precedente durante
il caricamento, con lo sfondo ancora nero.

| Verifica funzionale installata | Esito e limite |
|---|---|
| Servizi energetici | **PASS** dell'avvio automatico; nessun riavvio del servizio imposto dal test |
| Snapshot Btrfs | **PASS:** creato dal helper, proprietà di sola lettura verificata e scrittura respinta con `EROFS`; snapshot conservato. Rollback non provato né implementato come avvio automatico |
| Cambio profili | **PASS:** Ultra ed Efficienza applicati senza conflitti; profilo finale Efficienza. Non è una misura dei watt |
| Telemetria non disponibile | **PASS:** batteria assente e controlli di frequenza CPU non esposti restano assenti/null, senza letture inventate; nessuna misura di autonomia |

Le evidenze sanitizzate sono in `.build/qa-installed-deliverable/proofs/`,
indicizzate da `proof-index.json`: controlli root, utente e Control, più
`aether-installed-services.txt`, `aether-installed-snapshot.txt`,
`aether-installed-power.txt` e `aether-installed-telemetry.txt`. Lo screenshot
di riferimento è `control-overview-ready.png`. Gli avvisi UTF-8 dei comandi Qt di lettura della
configurazione derivano da `LC_ALL=C` imposto dallo script QA; la sessione del
sistema è configurata in italiano. Non sono un difetto osservato della
localizzazione del prodotto.

### Backup dall'interfaccia: prova completa

Nel sistema installato sono state selezionate origine e destinazione tramite
i **dialoghi nativi delle cartelle**, poi è stato premuto **Crea backup** in
Aether Control. La fixture aveva soltanto preparato i dati di prova; la copia
è stata avviata dall'interfaccia reale. È stata creata una nuova destinazione
datata e il blocco `AETHER_BACKUP_VERIFY` ha registrato **PASS**.

Per **tre file**, dimensioni e SHA-256 di origine e destinazione corrispondono
ai valori attesi. Il collegamento simbolico è conservato. Una copia precedente
in sola lettura è rimasta invariata, inclusi contenuti e permessi. Evidenze:
`.build/qa-installed-deliverable/backup-create-button.png` e il blocco
`AETHER_BACKUP_VERIFY` nel log della stessa prova, da cui sono estratte le
evidenze sanitizzate.

Il test usa cartelle locali del disco virtuale. **Ripristino dei dati,
destinazioni su disco esterno e NAS non sono stati provati**; questo PASS
non è una verifica di recupero completo del sistema.

### Sospensione S3: ripresa dei servizi, display non ripristinato

È stato eseguito **un ciclo S3/deep nel guest QEMU**. QMP ha registrato
`running → suspended → running`; `systemd-suspend` è terminato con successo
e codice **0**. KWin, Plasma, PowerDevil e Control risultavano attivi dopo
la ripresa e non risultavano unità di sistema fallite. Questo verifica la
transizione del guest e la ripresa dei servizi.

**La ripresa grafica è fallita nella VM:** dopo oltre due minuti e input da
tastiera/mouse, il framebuffer è rimasto nero. Il controllo
`AETHER_RESUME_DISPLAY` mostrava inizialmente ScreenSaver attivo e output
abilitato. Dopo lo sblocco con le credenziali QA corrette, ScreenSaver
risultava **`false`**, ma il display rimaneva inattivo/nero ed erano ancora
presenti errori ripetuti:

```text
Pageflip timed out! This is a bug in the virtio_gpu kernel driver
```

L'esito complessivo è **PARZIALE**, non un PASS di sospensione/ripresa
utilizzabile del desktop. I log individuano il problema nel percorso grafico
virtio_gpu della VM; non stabiliscono il comportamento di una GPU fisica.
Non è stato applicato un workaround al prodotto o ricostruita la ISO per
questa prova. Sospensione, display al risveglio e consumo del computer reale
restano da collaudare. La VM installata è stata poi fermata con uscita **0**.

Evidenze: `.build/qa-installed-deliverable/suspend-qmp.json`,
`proofs/aether-suspend-request.txt`, `proofs/aether-resume-check.txt` e
`proofs/aether-resume-display.txt`, `proofs/aether-resume-final.txt`, con gli esiti consolidati in `RESULT.md`
e `RESULT.json` della stessa sessione.

### Avvio Live BIOS della ISO corrente

La stessa ISO **7b31…11aa1** è stata avviata separatamente da USB virtuale
in sola lettura, con firmware BIOS tradizionale, **2 CPU virtuali e 3072 MiB
assegnati**, QEMU TCG e l'entry **diagnostica**. Il guest conferma BIOS e il
supporto Live montato da **`/dev/sda3`**, partizione HFS+ della ISO ibrida.

Il blocco `AETHER_BIOS_FINAL` registra NetworkManager, D-Bus, SDDM, TLP e
Aether Power attivi, con **zero unità di sistema fallite**. KWin, Plasma e
PowerDevil sono attivi; fattore animazioni **0**, blur abilitato e
`POWERDEVIL_NO_DDCUTIL=1` sono verificati. Alle **14:12 CET** il framebuffer
mostra effettivamente sfondo, barra superiore e dock. Il launcher installer
è presente ed eseguibile; **non è stata eseguita un'installazione BIOS**.

QEMU è stato arrestato con codice **0**. Le VM del collaudo finale sono tutte
fermate. Evidenze in `.build/qa-bios-deliverable/`: `RESULT.md`, `RESULT.json`,
`desktop.png`, `exit.json` e `proofs/proof-index.json` con i blocchi
`aether-bios-final.txt` e `aether-bios-display.txt`. I 3072 MiB sono la capacità
assegnata alla VM, non un requisito minimo certificato né una misura di
consumo. Questa prova non include sospensione, hardware fisico o Secure Boot.

### Correzioni e ambito della loro verifica

**Animazioni KDE.** L'immagine iniziale **2340…9cdc** aveva prodotto un SIGSEGV
di KWin nel disegno dell'ombra animata Breeze. La configurazione ora imposta
**`AnimationDurationFactor=0` nel gruppo KDE di `kdeglobals`**, sia nei valori
iniziali sia nella policy di ogni profilo. Il
[codice ufficiale di Breeze 6.3.5](https://github.com/KDE/breeze/blob/v6.3.5/kdecoration/breezedecoration.cpp),
installato insieme a **KWin 6.3.6**, legge quel fattore per la durata
`m_shadowAnimation`. La regolazione è globale KDE: azzera le durate governate
da quel fattore, mantenendo invariati sfocatura, intensità del vetro e
palette. Il successivo guest **5993…a3e7** ha superato la conferma e iniziato
la copia senza il precedente crash. La candidata corrente è stata poi
verificata nel nuovo percorso completo UEFI descritto sopra.

**Sospensione durante l'installazione.** Nel guest **5993…a3e7**, durante la
copia, mancava un inibitore attribuito all'installer: logind elencava soltanto
i quattro predefiniti e l'elenco di PowerDevil era vuoto. Il launcher corrente
racchiude `pkexec /usr/bin/calamares` in `systemd-inhibit`, con
`--what=idle:sleep:shutdown --mode=block`. L'inibitore resta nel processo Live
per tutta la durata del comando; il launcher non prosegue se logind non lo
concede. Il ripristino dell'accesso X11 temporaneo resta previsto all'uscita.
La verifica con fixture copre successo, uscita 42 del figlio e mancata
acquisizione con uscita 77. Acquisizione reale e rilascio dopo la conclusione
sono ora **verificati nel guest 7b31…11aa1**.

**Collisione nel cleanup.** La rimozione di `calamares-settings-debian`
tentava di ripristinare `calamares.desktop.orig`, ma il percorso di
destinazione era occupato dal file Aether di **67 byte** con `Hidden=true`.
La configurazione canonica lascia ora libero quel percorso. La migrazione
rimuove esclusivamente il vecchio contenuto Aether esatto, verificando
proprietario e destinazione della diversion e il file `.orig`; dati
sconosciuti vengono rifiutati prima di scrivere. Dopo la correzione, il retry
reale di `remove_live_components` sul target precedente è passato e
`dpkg --audit` ha restituito **0, stdout vuoto e stderr vuoto**. Questo
verifica il recupero del cleanup su quel target, non un'installazione completa
dalla nuova ISO. La successiva installazione completa dalla candidata
**7b31…11aa1** ha ora superato anche il cleanup ed è terminata con successo,
senza ricorrere al recupero manuale usato nella prova precedente.

## Immagine intermedia 15c8…: superata

La build intermedia da **1.610.119.168 byte** aveva questo SHA-256:

```text
15c8d381507285a4dc4ee7eee38682d0edd11d5c68b533f5842a4375ebbbc533
```

Aggiungeva l'inibitore dell'installer, ma condivideva il file responsabile
della collisione nel cleanup osservata sulla build **5993…a3e7**. È stata
sostituita prima del nuovo collaudo completo. Non le viene attribuito un
PASS di installazione o avvio dal disco.

## Immagine precedente 5993…: fallimento al cleanup

Le evidenze in `.build/qa-uefi-candidate/` si riferiscono alla ISO precedente,
di **1.610.119.168 byte**, con questo SHA-256:

```text
599358c9ffebe05e45667b094950ce13a117fe67746c101bab646b8b2845a3e7
```

Il runner usava **4 CPU virtuali e 4096 MiB di RAM**, QEMU TCG, USB mass
storage in sola lettura e l'entry Live standard. Il desktop e Calamares sono
stati raggiunti realmente; il profilo era **Efficienza**, il fattore delle
animazioni **0** e il blur attivo. I tre servizi desktop controllati sono
rimasti attivi e KWin ha mantenuto il **PID 1957** nel percorso osservato.

L'installer era in italiano, con fuso **Europe/Rome**, su un disco virtuale
vuoto **`/dev/vda` da 24 GiB**. Il piano mostrava EFI da **600 MiB**, Btrfs da
circa **21,07 GiB** e swap da circa **2,34 GiB**. Conferma, preflight,
partizionamento, copia completa e operazioni **1–30 di 38** sono passati,
compresa l'installazione dei pacchetti del bootloader. L'operazione **31 di
38**, dedicata al cleanup Live, è invece **FALLITA**: `dpkg-divert` non poteva
ripristinare `calamares.desktop.orig` perché il file Aether occupava la
destinazione. Il run non ha completato l'installazione e non costituisce un
PASS di avvio dal disco.

Il successivo retry mirato, dopo aver rimosso la causa secondo la migrazione
verificata, ha completato `remove_live_components` e lasciato un audit dpkg
vuoto con codice 0. **Il run originale resta fallito**: questo recupero non
lo trasforma in un'installazione completa riuscita. L'intero percorso va
ripetuto da una nuova immagine che includa tutte le correzioni.

Su questo file erano passati audit statico e ricomposizione dello script `.sh`
con confronto byte per byte. I risultati restano associati al checksum
**5993…a3e7**. L'assenza dell'inibitore durante la copia ha motivato la
ricostruzione corrente: non viene presentata come causa dimostrata di un
arresto o di un errore d'installazione.

Evidenze: `.build/qa-uefi-candidate/connection.json`, `serial.log`, `install-failure.png`,
`live-boot.png`, `partition-plan.png`, `summary.png`, `confirmation.png` e
`install-start.png`.

## Immagine precedente 2340…: BIOS e difetto grafico

Le evidenze in `.build/qa-bios-final/` e `.build/qa-uefi-final/` si riferiscono
alla ISO precedente, di **1.609.897.984 byte**, con questo SHA-256:

```text
2340bca0cb4f856e2852aa514b5baba788bd128c0bdc862af5e5cac2d3df9cdc
```

I nomi delle directory storiche contengono «final», ma non identificano la
ISO corrente. I loro PASS non vengono trasferiti automaticamente al nuovo file.

### BIOS precedente: PASS di avvio e desktop

La VM usava **2 CPU virtuali e 3072 MiB di RAM**, SeaBIOS, QEMU TCG,
virtio-vga e Mesa llvmpipe. GRUB ha avviato l'entry diagnostica e il kernel
**`6.12.121+deb13-amd64`**; KWin ha confermato Wayland, DRM e OpenGL su EGL.
Il profilo è rimasto **Efficienza**, senza modifiche manuali al layout o al
profilo per ottenere il desktop completo.

NetworkManager, SDDM e D-Bus erano attivi. **TLP e `aether-power` sono partiti
automaticamente**, entrambi `active/exited` con esito positivo. Le
interrogazioni raccolte non mostravano unità fallite e `dpkg --audit` era
vuoto. Lo smoke iniziale aveva registrato `aether-power` durante `activating`;
il controllo successivo lo ha trovato attivo senza interventi manuali.

Stillwater, barra, dock con sei collegamenti e Aether Control sono stati
osservati nel framebuffer. La UI mostrava correttamente «Non esposto» e
«Non esposta» per capacità CPU non fornite dal guest; batteria e watt assenti
restavano indicati con trattini. `POWERDEVIL_NO_DDCUTIL=1` è stato verificato
nell'ambiente del processo PowerDevil. Il runner e QEMU sono usciti con codice
**0** al termine della prova.

Evidenze: `.build/qa-bios-final/RESULT.md`, `iso-verification.json`,
`connection.json`, `smoke.json`, `basic.json`, `ddc.json`, `gui.txt`,
`serial.log`, `exit.json`, `desktop.png`, `control-overview.png` e
`control-power-hardware.png`.

### UEFI precedente: difetto osservato e retest mirato

La VM in `.build/qa-uefi-final/` usava **4 CPU virtuali e 4096 MiB di RAM**,
USB mass storage in sola lettura e un disco separato. Al clic di conferma
dell'installazione KWin ha ricevuto **SIGSEGV**. Il backtrace comprende
`QPainter::drawImage`, `org.kde.breeze.so`, `QVariantAnimation::valueChanged`
e `QUnifiedTimer::updateAnimationTimers`.

Dopo l'applicazione della mitigazione nel guest e il riavvio della sessione,
**tre cicli Annulla/No nei dialoghi Calamares**, con cambi di fuoco, sono
passati in Efficienza, fattore 0 e blur attivo. KWin ha mantenuto il **PID
3423** e i tre servizi desktop controllati sono rimasti attivi. Questo è un
PASS mirato del guest modificato, non un'installazione completa e non il
retest della nuova ISO, descritto separatamente sopra.

Evidenze: `.build/qa-uefi-final/serial.log`, sezione
`AETHER_KWIN_BACKTRACE`, e `animation-retest.png`.

### Interruzione UEFI ancora precedente

Un tentativo preliminare si era interrotto durante la copia con EOF della
console e reset QMP, senza errore dell'installer o kernel panic registrato.
Sul sistema ospitante `oom_kill` aveva valore **1**, senza baseline: la
pressione sulla memoria è una causa sospetta, non un incremento dimostrato
né una diagnosi definitiva del guest. Il tentativo non costituisce un PASS
d'installazione o riavvio ed è distinto dal SIGSEGV della decorazione.

Le prime catture nere o incomplete nelle prove con TCG precedevano il
completamento del primo rendering. Queste latenze e le letture della VM non
sono benchmark di prestazioni o autonomia del computer fisico.

## Prove automatiche e componenti

| Gruppo | Esito | Cosa copre |
|---|---|---|
| Energia e manutenzione | **53 test PASS** | Capacità e telemetria, policy, limiti dei comandi, snapshot/manutenzione e ordine dei servizi |
| Integrazione installer | **26 test PASS** | Percorsi e guardie, APT, rimozione pacchetti, ordine, migrazione della diversion e durata/uscita/cleanup del launcher con inibitore |
| Desktop | **11 test PASS** | Installazione, metadati, SVG/maschere, preferenze e limiti degli effetti |
| Desktop, mitigazione successiva del crash | **1 test mirato PASS** | Fattore zero nelle due configurazioni iniziali e nelle 16 combinazioni profilo/effetti, con sfocatura invariata; distinto dalle prove runtime |
| Aether Control, C++ | **2 suite PASS** | Contatori CPU/RAM/processi e comportamento del backend, inclusi arresto/ripresa dei timer |
| Aether Control, QML | **10 pagine caricate** | Runtime Qt reale, assenza di errori/avvisi QML di layout e verifica del contrasto delle icone |
| Superfici del desktop | **192 render KSvg PASS** | Dodici asset, due prefissi, quattro fattori di scala e due dimensioni; il vecchio asset fallisce il controllo della fessura |
| Aether Island, runtime MPRIS | **PASS** | Metadati/artwork e chiamate Pausa, Riproduci, Successiva, Precedente, Apri lettore su un player di prova |

I conteggi rimangono separati: casi unitari, suite compilate, pagine caricate e
render grafici non sono una singola misura di affidabilità. Le prove del
repository locale hanno inoltre verificato firme e risoluzione delle
dipendenze BIOS/UEFI con APT; la simulazione di installazione dei pacchetti
non equivale a partizionare e avviare un disco.

Riferimenti: [test e limiti dell'installer](../build-tools/installer/README.md),
`system/validation/unit-tests.log` (53 test),
`build-tools/installer/validation.json` (26 test),
`.build/installer-inhibitor-tests.log` (regressione del launcher),
`.build/installer-diversion-tests.log` (migrazione della diversion),
`artifacts/desktop-tests.log` (11 test),
[verifica dettagliata del desktop](../desktop/VALIDATION.it.md) e
[runtime del centro di controllo](../apps/README.md).

## Funzioni presenti e profili energetici

Il desktop usa **Plasma/KWin nativi**, con disposizione, grafica e strumenti
Aether. Aether Control è un'applicazione originale C++/Qt 6/QML; Aether Island
usa il modello MPRIS nativo. Dolphin, Konsole, Discover e gli altri programmi
integrati mantengono identità e licenze upstream. Il vetro usa SVG e sfocatura
KWin; non incorpora il renderer proprietario di Apple.

| Profilo | Scelta implementata |
|---|---|
| Ultra Endurance | Preferenze conservative disponibili sulla CPU, turbo disabilitato ove supportato, blur e animazioni disattivati |
| Efficienza | Preferenze orientate al risparmio e grafica moderata; profilo usato nei collaudi UEFI e BIOS precedenti |
| Bilanciato | Preferenze più reattive con alimentatore e più conservative a batteria |
| Prestazioni | Preferenze orientate alla reattività; consumo e temperatura possono crescere |

Le policy sono limitate alle capacità esposte dall'hardware. La presenza dei
quattro profili e i test della logica non provano quattro risultati di
autonomia. Per il perimetro completo, inclusi backup, aggiornamenti Debian,
snapshot e limiti del recupero, consultare
[funzioni effettive](FEATURES.it.md), [design](DESIGN.it.md) e
[note di rilascio](RELEASE-NOTES.it.md).

## Audit e consegna della candidata corrente

L'audit `.build/final-iso-audit.json` registra **PASS** sul checksum completo
della candidata **7b31…11aa1**: verifica contenuti, strutture di avvio,
firme del repository offline, pacchetti, coerenza delle correzioni e residui.
Manifest e stato dpkg dell'immagine concordano su **1307 pacchetti**.
Il launcher corrisponde al sorgente con `systemd-inhibit`; il percorso
`calamares.desktop` è assente e il file deviato `.orig` ha il checksum
originale del pacchetto. Il fattore delle animazioni è zero nei due valori
iniziali e in tutte le 16 combinazioni della policy, con blur invariato.

Per la candidata da 1.610.119.168 byte, la consegna verificata contiene tre parti
da **500 MiB** (`524288000` byte ciascuna) e una da **37255168 byte**, circa
**35,529 MiB**. `.build/delivery-final-test.json` registra **PASS** per
l'esecuzione reale di `Crea-ISO-Aether.sh`, i checksum di ogni parte e della
ISO completa, il confronto byte per byte con `cmp` e la verifica indipendente
di dimensione e SHA-256. Tutti gli esiti si riferiscono alla candidata corrente.
`Crea-ISO-Aether.cmd` è stato revisionato nel codice, ma **non eseguito in
un ambiente Windows**.

L'audit statico non sostituisce avvio, installazione e riavvio. Il controllo
dei percorsi ISO/SquashFS e dei contenuti Aether non è una scansione esaustiva
di ogni byte dei pacchetti di terze parti; le firme del repository non sono
una certificazione Secure Boot.

## Criteri per qualificare una versione Stable

La sigla **1.0.0 Stable** richiede risultati riproducibili della ISO esatta
distribuita: avvio nei percorsi dichiarati, installazione completata e
riavvio senza il supporto Live, oltre alla risoluzione dei difetti bloccanti.
Le funzioni quotidiane vanno poi verificate su hardware fisico dichiarato:
grafica, rete, audio, periferiche, blocco/sblocco e ripetuti cicli di
sospensione/ripresa.

Per affermare un risultato energetico occorrono misure sul PC reale con
schermo, luminosità, periferiche e carico documentati, distinguendo idle,
attività e sospensione. **Non sono garantiti zero consumo, un limite universale
di RAM/CPU o un numero di ore di autonomia.** Secure Boot, ibernazione,
cifratura e compatibilità di modelli specifici richiedono le rispettive prove.
Gli esiti in corso o non eseguiti restano tali finché non vengono osservati.
