# Aether OS 1.0.0-rc.4 — qualifica prepubblicazione

> **QUALIFICA PREPUBBLICAZIONE COMPLETATA — 15 DICEMBRE 2026.**
>
> Aggiornamento, recupero, applicazioni native, avvio Live da USB virtuale,
> installazione fresca e avvio indipendente dal disco hanno superato le prove
> descritte. Il collaudo si è concluso con lo spegnimento ordinato della VM.
> Questo rapporto identifica i byte qualificati e i limiti delle verifiche;
> firma e distribuzione pubblica costituiscono gate successivi. RC4 resta una
> release candidate e non viene presentata come 1.0.0 stabile.

## Esito sul candidato definitivo

Il sorgente `f08b132149748a39af3d20f3e267350c8a6ae9f6` ha superato **271 test
automatici**. Gli stessi sei DEB prodotti dalla CI hanno superato nella VM
l'aggiornamento protetto, il rollback esplicito, il recupero automatico dopo
errore iniettato e il recupero offline al boot dopo l'interruzione del processo
updater. Ogni ritorno ha ripristinato i sei pacchetti RC3 configurati, con audit
dpkg pulito e conservazione dei dati e delle preferenze di prova.

È riuscito anche il **primo aggiornamento eseguito dal client RC3 originale**:
APT ha installato automaticamente la nuova dipendenza `gpgv`, inizialmente
assente. Al normale accesso successivo, la migrazione grafica è partita senza
comandi manuali. Aether Control è stato aperto dal Launchpad e File dal dock,
con il binario installato dell'artifact definitivo. Le icone con scala
frazionaria e la posizione dei widget risultano corrette nelle schermate reali.

La ISO definitiva è stata assemblata dal trasferimento degli artifact originali
e verificata integralmente: **1622841344 byte**, SHA256
`71f07434b07d6d4adc0f272da1bf470fa1774d39074c590e15801457573fab82`.
L'avvio Live standard tramite USB virtuale e i 38 job della nuova installazione
sono riusciti. Il sistema installato ha effettuato il boot UEFI senza ISO,
aperto la sessione e le applicazioni native con il proprio binario verificato
e completato lo spegnimento ordinato, con QEMU terminato con codice zero.
Questo collaudo è separato dalle prove OTA.
La [matrice strutturata](evidence/vm-results.json) e gli estratti
collegati sotto riportano i risultati osservati.

### Rapporto immutabile e distribuzione

Questo rapporto di **qualifica prepubblicazione** è chiuso. Il suo contenuto
e il relativo hash devono essere vincolati dai manifesti di promozione. La pipeline
successiva firmerà e pubblicherà gli stessi DEB qualificati, senza ricompilarli,
e verificherà il repository pubblico prima della distribuzione dell'immagine.
L'esito di firma, deploy e verifica pubblica sarà documentato nei rispettivi
run e nella consegna all'utente, senza modificare il rapporto già qualificato.
Il successo di questi passaggi successivi non è anticipato qui.

## Identità degli artifact

| Elemento | Identità verificata |
| --- | --- |
| Sorgente del prodotto | `f08b132149748a39af3d20f3e267350c8a6ae9f6` |
| Run dei pacchetti | [49529232018](https://github.com/VitoWolf/AetherOS/actions/runs/49529232018), tentativo `1` osservato tramite API, conclusione `success` |
| Artifact dei pacchetti | `16872632245`, ZIP di 444242 byte |
| SHA256 dello ZIP pacchetti | `27cbc7a53ff5be84f965c83bb46bbf293c7745ee3aed09d10f9af26225028eb5` |
| Sei DEB e due sidecar | Hash e dimensioni registrati in [ci-packages-f08.json](evidence/ci-packages-f08.json) |
| Run della ISO | [49529231708](https://github.com/VitoWolf/AetherOS/actions/runs/49529231708), tentativo `1` osservato tramite API, conclusione `success` |
| Artifact originale ISO | `16873286710`, ZIP di 1622915601 byte |
| SHA256 dello ZIP ISO | `4592262169e041b4bdb15a6ef3332b3d36bd9b56eaa0be254a55599408b0ccfc` |
| File ISO estratto | `Aether-OS-1.0.0-rc.4-amd64.iso`, 1622841344 byte |
| SHA256 del file ISO | `71f07434b07d6d4adc0f272da1bf470fa1774d39074c590e15801457573fab82` |
| Trasferimento per QA | [49530887920](https://github.com/VitoWolf/AetherOS/actions/runs/49530887920), tentativo `1`; sette parti verificate e rilette come ISO completa |

La [prova di trasferimento](evidence/image-transport-f08.json) distingue
l'artifact ZIP, le parti e il file ISO. I tre sidecar sono identici agli
originali; nessun file del prodotto è stato ricompilato durante il trasferimento.
La [provenance dell'immagine](evidence/image-provenance-f08.json) descrive la fine
della costruzione: i suoi campi relativi al boot restano immutati. Le prove
successive su firmware e installer vengono registrate separatamente nel rapporto.

Gli [hash rilevati nel guest](evidence/installed-bytes-f08.json) corrispondono
ai file contenuti nei DEB qualificati. Fra questi:

| File | SHA256 installato |
| --- | --- |
| Binario Aether Control / File | `ab1935826dc080c537dbe48953dcb765eec61abc7922d9ee3e2f7826f2e57d52` |
| Launcher della sessione | `da81a20ce339a226d32e142a4f97168a0604fadb5b96e0f3fff7304008684d3f` |
| Guardia di recupero conservata | `101e180722123589b7beb2ed60d233b46e9448feee4b0dcb92f73d8472b7ec82` |
| Helper desktop inverso conservato | `4fbb87bba58f3d87f0fc67ec579d8f6a48d946a35256d7454dc80fc639519368` |

La ISO è un artifact compilato separatamente dal pacchetto OTA, pur usando lo
stesso sorgente. Il suo binario nativo rilevato nel Live ha SHA256
`2daaf71f53094b2ff266af1f3960f4dde3185e864a715816e9cb6cd2b8155dd1`;
non viene affermata l'identità binaria fra le due compilazioni. Entrambi gli
artifact sono identificati e sottoposti al rispettivo collaudo.

## Ambiente e metodo

La VM di aggiornamento usa QEMU TCG, firmware OVMF UEFI, due CPU virtuali,
2048 MiB di RAM, virtio-vga con rendering software e un disco virtio QCOW2
da 24 GiB dedicato al collaudo. La baseline RC3 originale è stata installata
con Calamares: 38 job completati, Btrfs con sottovolumi `@`, `@home`, `@cache`
e `@log`, partizione EFI FAT32 separata e swap. È stato verificato l'avvio
dal disco senza ISO, con l'account creato dall'installer e senza autologin.
Una console seriale aggiunta per il QA permette di raccogliere stato e risultati.

La fixture usa un repository locale in sola lettura, firmato con una chiave
temporanea separata da quella di produzione. Firma, scadenza dell'indice,
SHA256, identità dei DEB, APT e dpkg sono reali. I dodici archivi sono i sei
RC3 originali e i sei RC4 provenienti dalla CI definitiva; la loro identità è
registrata in [qa-repository-f08.json](evidence/qa-repository-f08.json).
Questo trasporto locale non dimostra da solo il download HTTPS dal repository
pubblico, che costituisce un gate distinto della pipeline di distribuzione.

Per provare il recupero, il motore RC4 viene caricato in una directory di
proprietà root sulla baseline RC3. **La prova non attribuisce protezione
retroattiva al client RC3 originale.** Il suo primo aggiornamento è stato
provato separatamente usando il programma RC3 effettivamente installato.

La nuova ISO è stata avviata in una [VM separata](evidence/fresh-iso-provenance-f08.json)
con disco vuoto da 24 GiB,
due CPU virtuali, 2048 MiB di RAM e OVMF UEFI. I byte originali sono collegati
come dispositivo USB mass-storage virtuale in sola lettura. L'avvio Live
standard ha raggiunto il desktop con sei RC4 configurati e audit dpkg vuoto.
Calamares ha completato i 38 job sul disco vuoto: Btrfs, EFI FAT32 separata e
swap, senza cifratura e senza autologin. Il precedente errore RC3 relativo a
`hwclock` non si è ripetuto. Il successivo boot senza ISO, il normale accesso
SDDM/PAM e l'avvio automatico della sessione Light sono riusciti. L'account e
la sua autenticazione sono quelli creati dall'installer, senza modifiche alla
politica di autorizzazione.

## Matrice delle prove definitive

| Caso | Esito osservato | Evidenza |
| --- | --- | --- |
| Aggiornamento protetto RC3 → RC4 | Sei RC4 `ii`, audit vuoto, ricevuta `succeeded`, dati e preferenze conservati | [upgrade-f08.txt](evidence/upgrade-f08.txt) |
| Rollback esplicito RC4 → RC3 | Sei RC3 `ii`, audit vuoto, ricevuta `restored`, `changed:true` | [rollback-f08.txt](evidence/rollback-f08.txt) |
| Errore iniettato dopo unpack reale | Recupero automatico verificato; sei RC3 `ii`, audit vuoto, ricevuta `restored` | [fault-after-unpack-f08.txt](evidence/fault-after-unpack-f08.txt) |
| Interruzione dell'updater e recupero al boot | Prima del boot: exit77, sei RC4 `iU`, ricevuta `installing`. Dopo il boot: servizio riuscito, un solo tentativo, `changed:true`, sei RC3 `ii`, audit vuoto | [Prima del boot](evidence/interruption-before-boot-f08.txt); [recupero](evidence/interrupted-boot-recovery-f08.txt) |
| Recupero grafico dopo rollback | Helper XDG automatico al login: due launcher compatibili RC3, zero Launchpad orfani, marker RC3, pin e preferenze conservati | [automatic-shell-recovery-f08.txt](evidence/automatic-shell-recovery-f08.txt) |
| Primo OTA con client RC3 originale | `gpgv` inizialmente assente; APT aggiorna i sei Aether e installa la dipendenza. Audit pulito; sorgenti e chiave di produzione preservate | [legacy-bootstrap-f08.txt](evidence/legacy-bootstrap-f08.txt) |
| Accesso normale e migrazione RC4 | Servizio avviato automaticamente, `NRestarts=0`, due pannelli migrati; nessun avvio manuale | [automatic-startup-f08.txt](evidence/automatic-startup-f08.txt); [sessione dopo bootstrap](evidence/bootstrap-session-f08.txt) |
| Integrazione delle applicazioni | Control aperto dal Launchpad e File dal dock; binario CI installato, icone corrette a DPR 1,05, barra e widget leggibili | [Control](evidence/control-f08.png); [File](evidence/files-f08.png); [hash installati](evidence/installed-bytes-f08.json) |
| Avvio Live della ISO RC4 | USB virtuale in sola lettura, percorso UEFI standard, sei RC4 `ii`, audit vuoto; fallback grafico automatico dopo rilevamento llvmpipe | [live-usb-f08.txt](evidence/live-usb-f08.txt); [schermata](evidence/live-usb-f08.png) |
| Installazione fresca RC4 | 38 job Calamares completati, Btrfs con home su sottovolume distinto, EFI e swap; senza autologin | [fresh-install-f08.txt](evidence/fresh-install-f08.txt); [risultato](evidence/fresh-install-result-f08.json) |
| Boot indipendente e sessione installata | Avvio UEFI senza ISO, sei RC4 `ii`, audit vuoto, ELF identico al Live qualificato; accesso e migrazione Light automatici | [fresh-installed-state-f08.txt](evidence/fresh-installed-state-f08.txt); [migrazione](evidence/fresh-automatic-session-f08.txt); [sessione](evidence/fresh-session-f08.txt); [Control installato](rc4-desktop.png) |
| Automazione opzionale dalla UI installata | `Controlla` con polkit reale abilita modalità `check` e timer; `Decido io` ripristina `off` e timer disabilitato/inattivo. Nessuna installazione avviata | [automation-ui-f08.txt](evidence/automation-ui-f08.txt); [risultato](evidence/automation-ui-f08.json) |
| Persistenza e chiusura del collaudo | Modalità `off` conservata dopo il riavvio; versioni e hash invariati; spegnimento ordinato con exit QEMU `0`, nessuna sessione di comando residua | [Persistenza](evidence/automation-persisted-f08.txt); [stato finale](evidence/fresh-final-state-f08.txt); [spegnimento](evidence/fresh-shutdown-f08.json) |

Le schermate finali di [Control](rc4-desktop.png),
[File](evidence/fresh-files-f08.png) e [Benvenuto](evidence/fresh-welcome-f08.png)
provengono dal guest installato: non sono mockup. Il
[manifesto delle schermate](evidence/presentation-f08.json) registra hash,
risoluzione, rendering e sorgente della build.

Nel test di errore, i sei pacchetti sono stati realmente estratti da dpkg
prima dell'iniezione controllata del guasto. Non si tratta di un errore
spontaneo osservato nel pacchetto. Nel test di interruzione, il processo updater
termina dopo l'unpack e viene poi effettuato un riavvio ordinato dell'ospite.
**Non è una prova di taglio fisico dell'alimentazione o di filesystem corrotto.**
Il ripristino successivo non ha richiesto rete, share montata, comando manuale
di riconciliazione o riparazione APT. L'helper grafico è partito al login senza
invocazione manuale.

### Evento dell'ambiente di prova e ripresa

Durante la preparazione delle ultime fotografie, dopo le prove di installazione,
boot e automazione, il processo QEMU sull'host è terminato con `SIGKILL`
(exit `-9`). Non erano attive transazioni APT o di aggiornamento e non era
stato richiesto lo spegnimento. **La causa non è stata determinata**; non viene
attribuita a un errore Aether o a un esaurimento della memoria dimostrato.
Lo stesso disco conservato è stato riavviato senza riparazioni: login,
versioni, hash, applicazioni e impostazione `off` sono stati verificati di nuovo.
Il collaudo finale è poi terminato con poweroff ordinato ed exit QEMU `0`.
L'[evento e la ripresa](evidence/external-host-event-f08.json) sono registrati
separatamente dal test di recupero delle transazioni.

## Test automatici

Il [run pacchetti](https://github.com/VitoWolf/AetherOS/actions/runs/49529232018)
e il [run ISO](https://github.com/VitoWolf/AetherOS/actions/runs/49529231708)
hanno eseguito sul medesimo sorgente le seguenti suite:

| Suite | Test riusciti per run |
| --- | ---: |
| Native CTest | 7 |
| Sistema | 140 |
| Desktop | 42 |
| Updater | 26 |
| Installer | 33 |
| Strumenti di build | 23 |
| **Totale** | **271** |

I conteggi dei due run e delle esecuzioni locali precedenti non vengono sommati:
sono ripetizioni delle stesse suite. La CI pacchetti valida sei DEB con 197
file e confronta i due sidecar senza modificarli. Sono riuscite anche le prove
di firma reale, candidati APT firmati e rifiuto di archivi alterati.
La regressione APT usa APT reale con un esecutore dpkg che non modifica il
builder; le transazioni effettive sono verificate separatamente nella VM.

La [CI dell'immagine](evidence/ci-image-f08.json) registra inoltre audit dpkg
vuoto, preflight offline BIOS/EFI e `hwclock --version` riusciti. Il preflight
conferma la disponibilità degli strumenti nel target: non equivale a una prova
di avvio attraverso entrambi i tipi di firmware.

## Primo aggiornamento e dipendenze

La vecchia ISO RC3 non contiene `gpgv`; RC4 lo dichiara come dipendenza di
`aether-power`. L'esecuzione diretta del motore RC4 senza quel prerequisito si
era fermata prima di modificare Aether. Per le prove protette, il prerequisito
è stato fornito mediante un DEB Debian autenticato. Per il **bootstrap reale**,
la condizione iniziale senza `gpgv` è stata ripristinata e verificata dopo il
ritorno pulito a RC3; il programma RC3 installato ha poi effettuato l'upgrade.

APT ha aggiornato sei pacchetti Aether, installato
`gpgv_2.4.7-21+deb13u1+b5_amd64.deb` e non ha rimosso altri pacchetti.
L'archivio della dipendenza è stato verificato contro l'indice e la firma
Debian, come registrato nella [prova di provenienza](evidence/gpgv-dependency-provenance.json).
Le sorgenti di prova erano firmate, senza opzioni per accettare archivi non
autenticati. A fine test l'override temporaneo è stato eliminato e gli hash
delle sorgenti e della chiave di produzione risultavano identici agli iniziali.

Il bootstrap utilizza ancora il vecchio percorso di aggiornamento e **non è
protetto retroattivamente dal nuovo recupero a sei pacchetti**. La ricevuta
`restored` del precedente test non viene attribuita a quell'installazione.
La creazione osservata di uno snapshot Btrfs di preflight non dimostra un
ripristino automatico dell'intera radice.

## Perimetro del recupero e conservazione dei dati

Il recupero riguarda esclusivamente `aether-release`, `aether-runtime`,
`aether-desktop`, `aether-control`, `aether-power` e `aether-update`. Richiede
una transazione protetta registrata, archivi precedenti verificati e un
sistema ancora avviabile con database pacchetti utilizzabile. È un recupero
compensativo di pacchetti, non una transazione atomica del sistema.
Kernel, firmware, bootloader, partizioni, aggiornamenti Debian separati e
contenuto della cartella personale restano fuori da questo meccanismo.

In ogni passaggio sono stati controllati un file personale tramite SHA256,
proprietà del file e preferenze esplicite: tema scuro ed effetti disattivati.
Le prove di sessione hanno verificato anche pannelli, launcher e pin. Questo
riscontro non equivale a una verifica esaustiva di ogni possibile dato utente.
Il recupero grafico modifica soltanto i widget Aether riconosciuti e mantiene
i collegamenti personali; il servizio privilegiato non ripristina una copia
precedente della home.

Gli aggiornamenti automatici sono **disattivati per impostazione iniziale**.
L'installazione automatica richiede i gate documentati di alimentazione, rete,
inattività, spazio e preflight, oltre alla disponibilità del recupero.
Dopo un ripristino l'automazione viene disattivata. Il servizio non riavvia
automaticamente il computer: i riavvii del collaudo sono azioni esplicite del
test. Il recupero al boot attende l'alimentazione compatibile e limita i
tentativi; non è una garanzia contro ogni guasto del disco o dell'alimentazione.

Nel guest installato, [NetworkManager](evidence/network-state-f08.json) ha
raggiunto i valori `State=70`, `Connectivity=4`, `Metered=4` dopo una prima
lettura transitoria `60/3`. Il controllo HTTP di connettività era disattivato:
questi valori di stato non attestano una richiesta Internet riuscita. Una
sonda accessoria tramite il comando `ip` non era disponibile e non è stata
usata come prova della route. Il client verifica comunque trasporto HTTPS,
firme e archivi prima delle modifiche; la raggiungibilità del repository
pubblico è un gate separato della pipeline di distribuzione.

## Firmware, hardware ed energia

L'avvio UEFI della baseline e del Live definitivo è stato osservato. Nel guest
di aggiornamento le variabili
`SecureBoot` e `SetupMode` restano assenti anche dopo il montaggio di efivarfs
in sola lettura. [Secure Boot non è qualificato](evidence/uefi-state.json):
non se ne deduce lo stato dal solo successo dell'avvio UEFI.
Il percorso BIOS della nuova immagine dispone del preflight CI, ma non di una
prova di boot reale registrata in questo rapporto. Nessuna prova VM certifica
tutti i firmware dei PC fisici.

Il renderer software `llvmpipe` attiva correttamente il percorso grafico
conservativo: superfici solide, blur disattivato e decorazione Breeze. Le
schermate documentano questa modalità, non la resa Liquid Glass su una GPU
fisica con accelerazione. Le preferenze scuro/effetti disattivati sono state
preservate durante upgrade e recuperi.

TCG e rendering software non permettono conclusioni su watt, autonomia,
sospensione, ripresa o consumo a riposo del computer dell'utente. Non vengono
dichiarati consumo zero, un minimo universale di RAM o CPU, oppure compatibilità
completa con Wi-Fi, Bluetooth, audio e GPU reali. Servono prove sui relativi
dispositivi e misure proprie.

Sono disponibili due [campioni descrittivi della memoria](evidence/memory-observations-f08.json)
con una sola applicazione nativa aperta per volta. Il guest disponeva di
`MemTotal=2012932 KiB` e usava llvmpipe con superfici solide:

| Applicazione aperta | RSS del processo | Memoria disponibile nel guest |
| --- | ---: | ---: |
| Control | 278380 KiB | 770916 KiB |
| File | 260100 KiB | 748432 KiB |

RSS include pagine condivise. Questi campioni non misurano il consumo minimo
del sistema a riposo, non vanno sommati fra loro e non sono benchmark di
hardware fisico o misure energetiche. Cifratura, LVM, dual boot e sospensione
su dispositivi reali non fanno parte del collaudo registrato.

## Diagnostica precedente: candidati superati

I candidati a4, e0 e b91 hanno permesso di osservare e correggere quattro difetti:

- **Acquisizione APT 3:** la simulazione passava, ma i DEB esterni alla cache
  con `--no-download` causavano un errore di percorso nell'installazione reale.
  La cache privata con nomi canonici conserva firma, hash, assenza di download
  e piano limitato ai sei pacchetti. Upgrade, downgrade e recuperi f08 ne
  verificano il comportamento effettivo.
- **Icone con scala frazionaria:** una retroazione fra dimensione implicita,
  layout e DPR ingrandiva le icone. I test ora verificano le dimensioni previste
  a DPR 1, 1,05 e 2; la sessione f08 conferma la resa del binario distribuito.
- **Posizione e contrasto dei widget:** `Widget.index` non forniva un indice
  utile in Plasma 6.3. Migrazione e inversa inseriscono il nuovo widget alla
  geometria precedente; il tema icone segue lo schema colori della barra.
- **Timeout di applicazione dell'aspetto:** nel guest b91 lento, `set -e`
  interrompeva il launcher prima della migrazione. Il fix f08 e due regressioni
  aggiunte sono confermati dall'avvio automatico nelle sessioni finali.

Le prove diagnostiche e i conteggi dei candidati precedenti non sono sommati
alle prove finali e non qualificano artifact diversi, anche se la stringa di
versione visualizzata è la stessa. La consegna è vincolata ai soli hash f08
elencati sopra.

## Evidenze e chiusura

Gli estratti in [evidence/](evidence/) contengono risultati selezionati,
versioni, hash e schermate del guest di prova. I file testuali dichiarano
l'hash del rispettivo log sorgente sanitizzato quando ne riportano un estratto.
Non sono inclusi log seriali integrali, credenziali, chiavi private o URL
temporanei firmati. La matrice usa riferimenti relativi a file effettivamente
presenti nel repository, senza dipendere dalla directory di lavoro locale.

**Qualifica prepubblicazione chiusa.** Gli otto casi definitivi e le due
prove della baseline sono riportati separatamente nella matrice; l'avviso
non fatale dell'installer RC3 storico resta documentato. Non ci sono prove
funzionali pendenti nell'ambito descritto. Il rapporto resta immutabile dopo
questa chiusura: l'esito successivo della distribuzione pubblica va consultato
nei run di promozione e verifica, senza alterare questi risultati.
