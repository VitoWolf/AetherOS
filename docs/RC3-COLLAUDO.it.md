# Aether OS 1.0.0-rc.3 — rapporto di collaudo

**Versione dei componenti:** `1.0.0~rc3`

**Base:** Debian 13 amd64, kernel 6.12.121+deb13-amd64, Plasma 6.3.6 e Qt 6.8.2

**Stato del rapporto:** verifiche dei componenti concluse; qualificazione della
distribuzione e della consegna ancora da completare.

Questo rapporto distingue gli esiti osservati per RC3 dalle verifiche storiche
della RC1. Un test superato del componente non implica che l'intero aggiornamento
sia già stato eseguito su una macchina installata.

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
il pacchetto di consegna deve conservare le relative evidenze.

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

## Verifiche della distribuzione da completare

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
| Nuova ISO RC3: contenuto, integrità, avvio Live e installazione | **PENDING** |
| Pipeline GitHub Actions sul commit `b6993fa961b75aaeb9a7f663401a3e3ce4765b4d` | **PASS — [run 49416577527](https://github.com/VitoWolf/AetherOS/actions/runs/49416577527), compilazione, test e pacchetti in Debian 13 pulito** |
| Pubblicazione firmata dei pacchetti RC3 nel canale Preview | **PENDING — chiave privata nella WSL del manutentore** |

La precedente prova VM si è fermata per disconnessione dell'ambiente durante
il job 12/37 di Calamares, mentre copiava il filesystem della base RC1. Alla ripresa è stato completato un recupero manuale della base, con copia
dei file mancanti, configurazione del bootloader e verifica di DPKG. La base
si avvia dal disco Btrfs senza ISO, senza unità systemd fallite. Questo verifica
il baseline usato per l’upgrade e non costituisce una nuova prova completa
della procedura grafica Calamares. Le righe PENDING saranno aggiornate soltanto
dopo l’osservazione delle rispettive prove complete.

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

RC3 è una candidata al rilascio. Restano da misurare su hardware fisico consumi
in idle e sotto carico, autonomia, sospensione e ripresa, comportamento termico,
Wi-Fi/Bluetooth e combinazioni di GPU/monitor. Non vengono dichiarati consumo
nullo, un numero universale di ore di autonomia o una certificazione Stable.

Gli snapshot Btrfs riguardano il subvolume root secondo la guida di recupero;
non equivalgono a un backup completo di ogni volume o a un ripristino automatico
dal menu GRUB. I software integrati conservano l'identità e gli aggiornamenti
dei rispettivi progetti. La [guida RC3](RC3-UPGRADE.it.md) descrive installazione,
preferenze conservate e uso del canale già configurato.
