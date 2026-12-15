# Aether OS 1.0.0-rc.3 — rapporto di collaudo

**Versione dei componenti:** `1.0.0~rc3`

**Base:** Debian 13 amd64, kernel 6.12.121+deb13-amd64, Plasma 6.3.6 e Qt 6.8.2

**Stato del rapporto:** verifiche dei componenti, aggiornamento installato,
avvio Live BIOS/UEFI, installazione grafica UEFI e avvio dal disco conclusi.
Restano esterne a questo collaudo la qualifica dell'hardware fisico e la
pubblicazione OTA con la chiave privata del manutentore.

Questo rapporto distingue gli esiti osservati per RC3 dalle verifiche storiche
della RC1. Il bundle di aggiornamento e la nuova installazione sono stati
eseguiti realmente in due percorsi di prova separati.

## Verifiche concluse

| Ambito | Esito osservato | Evidenza |
|---|---|---|
| Motore energetico, manutenzione, migrazione del profilo, identità del sistema e installer del bundle | **113 test superati** | `.build/evidence/system-rc3-tests.log`, [rapporto del sistema](../system/VALIDATION-RC3.md) |
| Desktop, asset e migrazione delle preferenze | **25 test superati** | `.build/evidence/desktop-rc3-tests.log`, [rapporto del desktop](../desktop/VALIDATION-RC3.it.md) |
| Gestore aggiornamenti, protocollo di avanzamento e ciclo eventi Qt | **26 test superati** | `.build/evidence/update-rc3-tests.log` |
| Componente C++ nativo: metriche e comportamento del backend | **2 test CTest superati** | `.build/evidence/native-rc3/ctest.log` |
| Installer Calamares, guardie sui dischi, repository offline e conservazione del canale Aether | **30 test superati** | `.build/evidence/installer-rc3-tests.log` |
| Dodici pagine QML nei temi scuro, chiaro e OLED | **Caricamento riuscito, senza warning QML** | `.build/evidence/native-rc3/validation.json`, `smoke-dark.log`, `smoke-light.log`, `smoke-oled.log` |
| UI alla dimensione minima 820 × 640 | **Rendering e ispezione completati** | Catture native nella stessa cartella delle prove |
| Quick Center nel runtime Plasma | **Sei collegamenti risolti e un avvio reale della fixture verificato** | `.build/desktop-runtime/result.json` |
| Island e trasporto MPRIS | **Metadati e sequenza Pause, Play, Next, Previous, Raise verificati** | `.build/desktop-runtime/result.json` |
| Pacchetti Debian coordinati | **Sei pacchetti, 162 file di payload, validatore superato** | `dist/rc3/PACKAGE-VALIDATION.json` |
| Integrità dei sei archivi | **Tutti gli SHA-256 corrispondono al manifest** | `dist/rc3/SHA256SUMS`, `.build/release-review/review.json` |
| Binario distribuito | **Identico al binario nativo collaudato; nessun RPATH/RUNPATH o percorso di build incorporato rilevato** | `.build/release-review/review.json` |

Il totale delle cinque suite è **196 test automatizzati superati**. Le prove
grafiche e di protocollo riportate separatamente non sono sommate a questo numero.
I log presenti nella directory di lavoro documentano le esecuzioni concluse;
il pacchetto di consegna conserva le relative evidenze.

Il test grafico nativo usa il renderer software Qt offscreen. Il test Plasma
usa un bus D-Bus temporaneo e un lettore MPRIS controllato. Sono verifiche del
runtime e dei comportamenti osservabili, con dati di prova dichiarati; non
misurano l'efficienza del compositor su una GPU fisica o la compatibilità di
ogni applicazione multimediale.

## Identità dell'aggiornamento verificato

| Pacchetto | Architettura | Versione |
|---|---|---|
| `aether-control` | amd64 | `1.0.0~rc3` |
| `aether-desktop` | all | `1.0.0~rc3` |
| `aether-power` | all | `1.0.0~rc3` |
| `aether-release` | all | `1.0.0~rc3` |
| `aether-runtime` | all | `1.0.0~rc3` |
| `aether-update` | all | `1.0.0~rc3` |

Il manifest della release e il modulo dell'updater dichiarano
`1.0.0-rc.3`. Le dipendenze fra componenti richiedono le versioni coordinate e
formano un grafo privo di cicli. Il validatore controlla anche proprietà root del
payload, assenza di file condivisi fra pacchetti e presenza dei maintscript
previsti. Il file modificabile del profilo energetico non fa parte del payload.

Il binario `aether-control` incluso nel DEB corrisponde al file che ha superato
CTest e le prove QML. Il suo SHA-256 è:

```text
684099ff691633d3fd961f2e091a62ee3b7abcc059f3741cd98d93c53f03a6b4
```

Il manifest dei sei DEB è l'autorità per l'integrità del bundle consegnato.
La sua verifica rileva differenze rispetto agli archivi forniti; la firma degli
indici del repository APT è una verifica separata della provenienza online.

## Verifiche della distribuzione

| Verifica | Stato attuale |
|---|---|
| Baseline RC1 recuperato, poi avviato dal solo disco | **PASS — recupero manuale dichiarato dell’installazione interrotta; nessuna ISO collegata** |
| Esecuzione del bundle RC3 reale su RC1/RC2.1 installata | **PASS — sei versioni esatte installate e configurate, audit DPKG pulito** |
| Conservazione di profilo e preferenze nella sessione installata | **PASS — balanced conservato e preferenze light byte-identiche** |
| Snapshot Btrfs preventivo realmente creato e in sola lettura | **PASS — proprietà ro=true verificata** |
| Migrazione del desktop nella sessione Plasma | **PASS — pannello riconosciuto, backup privato, centro rapido presente; seconda esecuzione senza modifiche** |
| Sandbox del downloader APT | **PASS — residuo RC1 riconosciuto e rimosso; utente _apt ripristinato** |
| Avvio dal disco dopo aggiornamento e riavvio | **PASS — nuovo boot_id, sei componenti RC3, DPKG pulito e zero unità fallite** |
| Repository Preview dopo aggiornamento | **PASS — URL, fingerprint e file di configurazione conservati** |
| Riavvio pianificato e annullamento | **PASS — pianificazione reale a 15 minuti annullata; successivo riavvio esplicito riuscito** |
| Nuova ISO RC3: contenuto e integrità | **PASS — 131.850 percorsi SquashFS e 22 file del manifest verificati** |
| Struttura ibrida della ISO | **PASS — BIOS/UEFI, GPT primario e backup con CRC validi, partizioni senza sovrapposizioni** |
| Avvio Live da USB virtuale in BIOS | **PASS — desktop e Control reali, sei componenti RC3, DPKG pulito e zero unità fallite** |
| Avvio Live da USB virtuale in UEFI | **PASS — desktop completo, sei versioni corrette, DPKG pulito e zero unità fallite** |
| Installazione grafica completa RC3 su disco vuoto in UEFI | **PASS — tutti i 38 job Calamares conclusi e schermata finale osservata, senza recuperi manuali** |
| Avvio dal solo disco dopo nuova installazione | **PASS — voce UEFI Aether, GRUB, SDDM e login; nessuna ISO collegata né correzione manuale del disco** |
| Sistema appena installato: pacchetti, servizi e repository | **PASS — sei RC3, audit DPKG/APT puliti, zero unità di sistema fallite, Debian + Aether conservati con fingerprint corretto** |
| Control e Update nel desktop appena installato | **PASS — entrambe le finestre reali osservate; versione RC3 e canale corretto; navigazione Control e avvio di Konsole dal dock verificati** |
| Ricomposizione delle quattro parti della ISO | **PASS — esecuzione shell reale e SHA-256 completo identico; CMD Windows revisionato, non eseguito su Windows** |
| Pipeline GitHub Actions sul commit `23b73d472c4f59e3da59b4c435d8a947a57070fd` | **PASS — [run 49417654482](https://github.com/VitoWolf/AetherOS/actions/runs/49417654482), compilazione, test e pacchetti in Debian 13 pulito** |
| Pubblicazione firmata dei pacchetti RC3 nel canale Preview | **PENDING — chiave privata nella WSL del manutentore** |

La precedente prova VM si è fermata per disconnessione dell'ambiente durante
il job 12/37 di Calamares, mentre copiava il filesystem della base RC1. Alla ripresa è stato completato un recupero manuale della base, con copia
dei file mancanti, configurazione del bootloader e verifica di DPKG. La base
si avvia dal disco Btrfs senza ISO, senza unità systemd fallite. Questo verifica
il baseline usato per l’upgrade. La successiva prova della nuova ISO RC3 ha
eseguito separatamente tutti i 38 job Calamares su un disco virtuale vuoto,
senza recuperi manuali, e ha raggiunto SDDM e il desktop dal solo disco installato.

Il primo tentativo dell'upgrade ha rilevato un errore nello script di
configurazione di `aether-power`: il nome installato usato da DPKG non veniva
riconosciuto. Il pacchetto è stato corretto e sono stati aggiunti test di
regressione sulle invocazioni reali. La prova finale è ripartita dallo snapshot
pre-upgrade ripristinato, verificando nuovamente le versioni RC1/RC2.1 prima di
eseguire l'intero installer. Non è stata conteggiata come riuscita una semplice
riconfigurazione del sistema parzialmente aggiornato.

La revisione del percorso di nuova installazione ha inoltre rilevato che la
pulizia dei sorgenti APT dell'ambiente Live avrebbe rimosso anche il canale
Aether. Il finalizzatore Calamares ora verifica e conserva la tripletta sorgente,
metadati e chiave pubblica già presente nell'immagine. Sono state aggiunte quattro
regressioni, e l'intera suite dell'installer è inclusa nella pipeline GitHub.
Il collaudo della nuova installazione verifica anche l'iscrizione effettiva
al repository sul sistema installato.

Il sistema appena installato conserva esattamente i sorgenti Debian e Aether,
con la chiave pubblica prevista; `installation.json` conferma
`aether_repository_preserved=true`. Le verifiche DPKG e APT risultano pulite;
SDDM, NetworkManager, TLP e il servizio Aether sono attivi, senza unità di sistema
fallite. Il profilo iniziale è `efficiency`. La migrazione del desktop ha superato
un timeout iniziale sotto emulazione grazie al proprio retry automatico, senza
correzioni manuali e senza unità utente fallite al controllo conclusivo.

Le applicazioni sono state osservate nel desktop installato: Control e Update
mostrano la versione corretta e il repository originale. Un primo mancato avvio
dal dock è stato ricondotto alla pressione mouse troppo lunga generata dalla
strumentazione QA. Corretto il ritmo degli eventi del solo test, l'avvio normale
di Konsole, il ripristino di Control dal dock e la navigazione fra pagine sono
riusciti. Nessun pacchetto o configurazione del prodotto è stato modificato.

## Identità della ISO e della consegna

L'immagine **Aether-OS-1.0.0-rc.3-amd64.iso** contiene gli stessi sei pacchetti
verificati nel bundle, con il finalizzatore Calamares corretto. La dimensione è
**1.656.256.512 byte** e lo SHA-256 è:

```text
24fb095f5eb2aa1fd9bd038bbf13eab1067d1b7a6ac587ee9fd2650e238fffc4
```

La consegna divide l'immagine in quattro parti; il kit include gli script per
ricomporla e controllare ogni parte e il risultato completo. La ricomposizione
shell è stata eseguita realmente e ha prodotto l'identico SHA-256. Lo script
Windows CMD è stato revisionato, ma non eseguito su Windows in questo collaudo.
Le quattro parti restano byte della stessa ISO: non sono immagini separate.

La prova di avvio collega l'immagine come dispositivo USB virtuale in sola
lettura. I controlli della struttura ibrida verificano anche GPT primario e di
backup, immagini EFI, riferimenti GRUB e layout delle partizioni. L'integrità del
file e il suo avvio sono evidenze distinte, entrambe riportate nella tabella.

## Firma e pubblicazione

Il repository Preview esistente usa il fingerprint pubblico verificato:

```text
1206944B41278832B3DF6568BA712D1AD1ABBC23
```

La chiave privata resta sulla WSL del manutentore. Gli script di pubblicazione
riutilizzano quella chiave, conservano le versioni precedenti, rifiutano di
sovrascrivere un pacchetto pubblicato con byte differenti e usano un push Git
normale. Il completamento della build o della revisione dello script non prova
che RC3 sia già stata firmata e resa disponibile da GitHub Pages.

## Limiti pratici

Il banner testuale della console `/etc/issue` conserva il riferimento RC1 della
base. È un residuo cosmetico osservato durante il test UEFI; GRUB, `/etc/os-release`,
Aether Control e i sei pacchetti riportano correttamente RC3. Per verificare la
versione installata, usare Informazioni o `/etc/os-release`.

RC3 è una candidata al rilascio. Restano da misurare su hardware fisico consumi
in idle e sotto carico, autonomia, sospensione e ripresa, comportamento termico,
Wi-Fi/Bluetooth e combinazioni di GPU/monitor. Non vengono dichiarati consumo
nullo, un numero universale di ore di autonomia o una certificazione Stable.

Gli snapshot Btrfs riguardano il subvolume root secondo la guida di recupero;
non equivalgono a un backup completo di ogni volume o a un ripristino automatico
dal menu GRUB. I software integrati conservano l'identità e gli aggiornamenti
dei rispettivi progetti. La [guida RC3](RC3-UPGRADE.it.md) descrive installazione,
preferenze conservate e uso del canale già configurato.
