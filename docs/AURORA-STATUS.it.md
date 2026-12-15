# Aurora · stato verificabile dello sviluppo

Questa integrazione di sviluppo ha versione **Aether OS 1.0.0-rc.4+aurora.1**,
basata sui sorgenti RC4. Il nome
Aurora identifica il lavoro sul desktop e sulle applicazioni: non trasforma
automaticamente RC4 in una release stabile o in un'immagine ISO collaudata.
La versione Debian è `1.0.0~rc4+aurora.1`: distingue questi pacchetti dagli
archivi RC4 immutabili, senza modificare il canale APT o promuovere Stable.
L’identificatore del layout RC4 nel migratore resta invariato, così aggiornare
il pacchetto non ripete una migrazione già eseguita.

La pagina web può mostrare le nuove interfacce perché sono finestre Qt realmente
compilate e renderizzate. Le immagini del test usano preferenze isolate e
documenti/note di prova; non raffigurano un avvio completo dell'ISO. Quando una
schermata mostra RAM, CPU o sensori, quei dati appartengono all'host del test.

## Cosa aggiunge questa integrazione

| Area | Risultato concreto | Come verificarlo |
|---|---|---|
| Aether Note | Applicazione Qt/C++/QML, ricerca nel titolo e nel testo, note in evidenza, archivio reversibile, importazione UTF-8 ed esportazione Markdown | `aether-control --app notes`; test `native-notes-persistence` |
| Persistenza Note | Salvataggio automatico atomico dopo una pausa di 700 ms, blocco di scrittura fra processi, conflitti esterni rilevati, testo non salvato conservato in memoria | `apps/src/Notes.cpp`, `apps/tests/test_notes.cpp` |
| Catalogo | 27 capacità con ricerca, categorie, motore dichiarato e disponibilità locale; avvio di app o pannelli reali | Sezione Applicazioni; `apps/qml/pages/Apps.qml` |
| Salute e consigli | Diagnostica locale su richiesta, suggerimenti deterministici con fonte e stato osservato/da valutare/da verificare | `aether-control --page health`; `aether-diagnostics` |
| Performance Lab nativo | Misurazioni passive di 15/30/60 secondi, annullabili, con CPU media e watt batteria solo quando misurabili | Salute e consigli; `aether-power benchmark --duration 30` |
| Report privato | JSON con campi consentiti espliciti, senza log grezzi, nomi account, percorsi personali o URL privati dei repository; esportazione senza sovrascrittura | `system/aether_diagnostics.py`, test `test_diagnostics_aurora.py` |
| Spaces e ricerca desktop | Collegamenti al helper della sessione KWin/KRunner, con verifica delle capacità disponibili; nessun nuovo compositor | `desktop/bin/aether-workspaces`, guida dedicata del desktop |
| Assistant opzionale | Pannello Qt con consenso per domanda, modelli Ollama locali già presenti, prompt su stdin e risposte come testo semplice | `aether-control --page assistant`; [guida Assistant](ASSISTANT.it.md) |
| Verifica visiva | Rendering delle app reali nei temi luce/notte/OLED e manifest degli esiti, senza telemetria inventata | `apps/tests/render_native.py`; artefatto CI `aether-native-gallery` |

Il catalogo non presenta 27 applicazioni nuove scritte da Aether. Alcune schede
aprono pannelli di Control; altre aprono componenti KDE/Debian con il loro nome
e la loro licenza. La disponibilità dell'eseguibile non dimostra che un telefono
sia già associato, un NAS sia raggiungibile o un gioco sia compatibile.

## Aether Note: dati e limiti

Le note risiedono in `$XDG_DATA_HOME/aether/notes/notebook.json`, normalmente
`~/.local/share/aether/notes/notebook.json`. La directory è privata (`0700`),
il file è privato (`0600`). Sono **testi locali, non un vault cifrato**: la
protezione da accesso fisico al disco richiede una configurazione separata,
per esempio una cifratura del volume verificata.

Le modifiche vengono salvate con `QSaveFile`, senza ripiego a una riscrittura
diretta del file esistente. Un lock evita due scrittori contemporanei; una
verifica SHA-256 rileva modifiche esterne all'archivio. Se il salvataggio fallisce,
la finestra resta aperta e permette di esportare il testo. Un archivio corrotto
viene preservato e aperto in stato bloccato, senza "riparazioni" che cancellino
silenziosamente i dati.

I limiti espliciti sono 500 note, 1 MiB UTF-8 per nota, 240 caratteri per titolo
e 16 MiB per archivio. L'archivio reversibile conserva le note nel conteggio
totale: non è un cestino che cancella automaticamente. Importazione e lettura
accettano soltanto file regolari, con descrittore non bloccante e senza seguire
link simbolici. Le esportazioni richiedono un nome nuovo e non sovrascrivono
file esistenti. Non vengono caricati HTML, script o risorse remote.

Scorciatoie: `Ctrl+N` nuova nota, `Ctrl+S` salva, `Ctrl+F` cerca,
`Ctrl+Shift+E` esporta. Un backup della directory delle note permette di
conservarne una copia; la sincronizzazione cloud e la collaborazione simultanea
non sono implementate.

## Intelligenza locale: cosa significa

La sezione **Salute e consigli** usa regole leggibili nei sorgenti. Non è un
modello linguistico e non sostiene di prevedere problemi non misurati.
Interpreta, fra gli altri, carica bassa, profilo Prestazioni a batteria,
conflitti fra gestori energetici, pressione della memoria, spazio necessario
agli aggiornamenti, registrazione del repository, riavvio richiesto,
manutenzione interrotta e dispositivi senza un driver collegato.

Le fonti sono due comandi locali fissi: `aether-power doctor --json` e
`aether-system status --json`. Il controllo non aggiorna gli indici APT, non
interroga server remoti e non installa nulla. La presenza del repository è
separata dalla disponibilità effettiva di aggiornamenti nuovi. Le condizioni
senza prova rimangono **da verificare**, senza un punteggio di "salute 100%".

La misurazione di potenza campiona l'uso corrente, senza stress test. I watt di
scarica della batteria descrivono l'intero computer; i contatori RAPL, quando
presenti, descrivono soltanto i domini CPU. Nessun dato di una VM diventa una
promessa di autonomia su un portatile fisico.

Il report `aether-diagnostics` usa lo schema 2 (`aurora-local-diagnostics`).
I campi sono selezionati anche nelle strutture annidate; nuovi campi sconosciuti
dei componenti non vengono esportati automaticamente. Ogni rapporto resta
locale finché la persona non sceglie di condividerlo. La destinazione indicata
con `--output` viene creata con permessi privati e non viene sovrascritta.

## Applicazioni proposte: implementazione e motore

| Proposta | Integrazione utilizzabile | Limite da non nascondere |
|---|---|---|
| File | Aether File nativo, con fallback espliciti a Dolphin | Operazioni avanzate e rete usano Dolphin |
| Control | Centro Qt con sezioni, ricerca e comandi allowlist | Non sostituisce ogni modulo KDE |
| Store | KDE Discover | Repository e licenze restano quelli del software installato |
| Monitor | Pannello Aether basato su `/proc` | Non misura un benchmark dell'intera distribuzione |
| Clean | Pannello Archiviazione, pulizia cache APT confermata | Non cancella automaticamente dati personali |
| Backup | Copia `rsync` in una nuova directory | Non è un'immagine avviabile né una verifica di ripristino completo |
| Connect | KDE Connect | Associazione e permessi espliciti richiesti |
| Share | Strumenti di KDE Connect | Nessun nuovo protocollo Aether di trasferimento |
| Notes | Aether Note nativa | Testo locale, senza cloud o cifratura propria |
| Capture | Spectacle se installato | Motore KDE; registrazione dipende dalla sessione |
| Photos | Gwenview | Nessuna nuova libreria fotografica Aether |
| Terminal | Konsole | Shell e strumenti mantengono le autorizzazioni normali |
| Archive | Ark | Formati supportati dai backend installati |
| Disk | KDE Partition Manager | Modifiche disco affidate al suo flusso di autorizzazione |
| Passwords | KWallet Manager se installato | Non è un gestore password multipiattaforma sviluppato da Aether |
| Security | Pannello nativo e controlli locali | LUKS/firewall non vengono dichiarati verificati senza prove |
| Migration | Migrazione del layout desktop Aether con backup | Non importa integralmente un altro sistema operativo |
| Support | Salute, rapporto locale, guide e cronologia | Nessun invio automatico a un servizio di assistenza |

## Proposte desktop e infrastruttura: matrice completa

| Proposta | Stato dei sorgenti | Cosa manca per completarla |
|---|---|---|
| Prism Glass 2 | Temi luce/notte/OLED, VDS, blur KWin condizionato e fallback opaco già reali | Rifrazione/riflessi dinamici e nuovi materiali di seconda generazione non implementati |
| Island 2 | Integrazioni precedenti del desktop conservate | Nuova unificazione musica/notifiche/trasferimenti/attività non completata da questa integrazione |
| Control modulare | Sezioni caricabili, catalogo e ricerca, nuovo pannello Salute | Sistema di estensioni esterne non implementato |
| Lock screen | Componenti KDE e configurazione del blocco esistenti | Nuovo layout originale con widget/media non implementato |
| Spotlight | Ricerca comandi Control; collegamento KRunner con capacità reali | Ricerca universale Aether con nuovo indice non implementata; i file dipendono dai plugin/indexer KDE attivi |
| Spaces | Helper per panoramica/desktop virtuali tramite API KWin | Nuovo motore di window management e gesti originali non implementati |
| Tema automatico, sfondi orari, widget | Impostazioni aspetto esistenti | Pianificatore giorno/notte, nuovi widget e automazione degli sfondi non implementati |
| Smart Power | TLP, quattro profili, telemetria e suggerimenti locali | Ottimizzazione predittiva personalizzata e confronti hardware sistematici non eseguiti |
| Smart Gaming | Pannello compatibilità, installazione esplicita Steam/librerie, inventario locale | Profili per gioco, rilevamento carico e ottimizzazione automatica non implementati |
| Smart Focus | Nessuna modalità di concentrazione nuova | Regole su notifiche/app/sessioni ancora da implementare |
| Smart Maintenance / Storage | Preflight, cache APT, cronologia e consigli di salute | Pulizia semantica dei file e pianificazione personalizzata non implementate |
| Smart Diagnostics | Regole locali spiegabili e report minimizzato | Predizione di guasti o diagnosi hardware certificata non disponibili |
| Smart Updates | OTA firmati, opt-in Off/Check/Download/Install e recupero dei pacchetti | Non equivale a rollback dell'intero disco o di un boot non riuscito |
| Smart Search / Workspace | Palette Control e helper nativi KDE | Ranking personale, suggerimenti di spazio e automazione delle finestre non implementati |
| AI locale opzionale | Pannello Qt e helper Ollama loopback, selezione del modello, consenso per ogni domanda, prompt su stdin, testo semplice e annullamento | Un modello non viene incluso o scaricato; inferenza reale richiede runtime/modello locale e hardware adatto |
| Auralith Music | Collegamenti/identità dell'ecosistema; Elisa rimane il lettore Linux disponibile | Port nativo Linux di Auralith non verificato o dichiarato disponibile |
| Veltris NAS | Navigazione SMB attraverso componenti KDE | Client Veltris nativo, provisioning o account condiviso non implementati |
| VDS | Token semantici condivisi e componenti Qt | Non implica compatibilità automatica di ogni prodotto dell'ecosistema |
| Wine/Proton/GameMode/MangoHud/Vulkan | Inventario e componenti disponibili secondo l'installazione; Steam/librerie opzionali | Nessuna garanzia universale per giochi, anti-cheat o controller |
| Firmware e driver | Firmware Debian, osservazione passiva dei driver, rilevamento strumenti | Aggiornamento automatico fwupd e matrice certificata non realizzati |
| HDR/VRR/scaling/schermi multipli | Funzioni esposte da Plasma/KWin/driver | Collaudi specifici su GPU, monitor e combinazioni reali necessari |
| Recovery indipendente | Guide Live, snapshot Btrfs condizionati e recupero dei sei pacchetti Aether | Partizione/ambiente recovery autonomo e rollback avvio completo non implementati |
| Stable/Beta/Development | Flusso di sviluppo e meccanismi repository esistenti | Canali pubblici con politiche e release qualificate non creati implicitamente da questa modifica |
| Secure Boot, LUKS, provenienza | Stato UEFI, componenti firmati Debian, verifica OTA e strumenti cifratura | Validazione end-to-end dell'ISO e del disco installato sul PC reale richiesta |
| Obiettivi 500–850 MiB / 0–1% / 10–15 s / 60–240 Hz | Sono obiettivi sperimentali | Misure ripetibili su hardware dichiarato, condizioni controllate e risultati pubblicati |

Le denominazioni della roadmap restano **Prism RC4 → Aurora → Infinity → Nexus**.
Questa integrazione non sposta automaticamente tutte le proposte future nello
stato "completato". L'assenza di una prova è una voce aperta, non un successo.

## Verifica riproducibile

```sh
cmake -S apps -B .build/native -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build .build/native --parallel 2
ctest --test-dir .build/native --output-on-failure
python3 -m unittest discover -s system/tests -p 'test_*.py' -v
python3 -m unittest discover -s desktop/tests -p 'test_*.py' -v
python3 apps/tests/render_native.py --binary .build/native/aether-control --output dist/native-gallery
```

`--gallery-only` produce le tre immagini più adatte alla presentazione:
Aspetto, File e Note, senza grafici delle risorse dell'host. `--smoke-only`
esegue il caricamento delle applicazioni senza esportare immagini. I fixture
non modificano impostazioni personali, file reali o partizioni.

La CI costruisce il binario Qt, esegue CTest, salva rendering/log/manifest in
`aether-native-gallery`, esegue i test del sistema e prepara i pacchetti
coordinati. Il successo di questi controlli prova quei comportamenti software;
non sostituisce l'avvio UEFI/BIOS della nuova ISO, un'installazione su disco,
la verifica della sospensione o una prova fisica di batteria/GPU/rete.

I default OTA protetti, l'assenza di riavvii automatici e l'autorizzazione
esplicita per modifiche amministrative restano in vigore.
