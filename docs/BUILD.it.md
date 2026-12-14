# Costruire Aether OS da sorgente

Questa procedura genera una ISO Live `amd64` di Aether OS `1.0.0-rc.1` su base
Debian 13, con desktop Plasma, Aether Control compilato, gestione energetica TLP
e installazione Calamares che può usare il repository firmato presente nella
ISO. L'output è una release candidate. Il successo della compilazione non
certifica la stabilità su tutti i PC, la sospensione, l'autonomia o Secure Boot.

## Ambiente del builder

Usare una VM dedicata con **Debian 13 amd64** e accesso ai repository Debian.
Come margine pratico consigliamo 2–4 CPU virtuali, 8 GB di RAM e almeno 40 GB di
spazio libero. Sono risorse consigliate per compilare e conservare rootfs,
pacchetti e ISO; non sono requisiti di RAM del sistema installato né misure di
consumo di Aether. Servono privilegi root nella VM e il supporto ai namespace
dei mount. Un container che vieta mount o namespace non è equivalente a questa
procedura.

Installare i programmi del builder dai repository Debian:

```sh
sudo apt-get update
sudo apt-get install --no-install-recommends \
  mmdebstrap squashfs-tools xorriso grub-common grub-pc-bin \
  grub-efi-amd64-bin mtools dosfstools sq gnupg dpkg-dev python3 git \
  util-linux ca-certificates debian-archive-keyring xz-utils zstd
```

Estrarre i sorgenti in una directory della VM, entrare nella directory che
contiene `VERSION` e `build-tools/`, quindi eseguire:

```sh
sudo ./build-tools/build.sh
```

Lo script controlla distribuzione, architettura e strumenti richiesti. Rifiuta
una precedente directory di lavoro e una ISO finale già esistente. Crea un
namespace privato per i mount, prepara il filesystem dell'immagine e smonta
tutto prima della compressione. Non seleziona un disco del PC e non scrive una
chiavetta USB: produce un file ISO nella directory `artifacts/`.

Non eseguire direttamente `configure-image.sh` o `trim-image.sh` sul sistema in
uso. Questi strumenti richiedono un chroot dell'immagine, la sorgente montata in
`/aether-source`, `AETHER_IMAGE_BUILD=1` e l'assenza di un systemd attivo in quel
chroot. Il builder imposta automaticamente tali condizioni.

## Pipeline effettiva

| Fase | Risultato e controllo |
| --- | --- |
| Bootstrap | `mmdebstrap` installa i manifest runtime e build in un nuovo rootfs Debian. Raccomandazioni APT disabilitate; firme Debian verificate. Gli indici autenticati vengono mantenuti fino al download dei pacchetti dell'installer. |
| Componenti | Gli script di `system/` e `desktop/` installano i file Aether nel rootfs. `configure-installer.py` configura i moduli Calamares e la grafica dell'installer. |
| Repository sul supporto | I pacchetti GRUB vengono scaricati usando gli indici dell'immagine e la versione del `grub-common` già installato. `make-media-repo.sh` crea `pool/` e `dists/`, firma gli indici e inserisce nella root solamente la chiave pubblica. |
| Compilazione | CMake/Ninja compila Aether Control in modalità Release. CTest verifica il codice C++; unittest verifica telemetria, privilegi, desktop, installer e l'ordine di avvio TLP/systemd. Un test fallito interrompe la build. |
| Pacchetti Aether | `build-component-packages.sh` crea `aether-power`, `aether-desktop` e `aether-control`. Il builder li installa con dpkg, rendendo visibile la proprietà dei file e conservando le configurazioni amministrative come conffile. L'installer non è un quarto pacchetto custom. |
| Riduzione dell'immagine | `trim-image.sh` simula la rimozione dei programmi di compilazione e delle dipendenze automatiche inutilizzate, respinge la rimozione di componenti protetti e applica il piano senza download. |
| Finalizzazione | Verifica dpkg/APT e le librerie dell'app; rigenera initramfs con ambiente pulito; rifiuta riferimenti a workspace o fakeroot nell'archivio; rimuove cache, identità macchina e chiavi SSH generate in build. |
| Installer offline | Il medesimo preflight APT usato da Calamares controlla firma e soluzione delle dipendenze del repository locale, sia per BIOS sia per UEFI x86-64. Questo test non partiziona un disco. |
| ISO | Dopo lo smontaggio, `make-iso.sh` produce squashfs, menu di avvio e ISO tramite GRUB, quindi checksum SHA-256 e manifest dei pacchetti. |

Il filesystem è configurato con i mirror Debian HTTPS correnti per gli
aggiornamenti successivi all'installazione. Il piccolo repository nella ISO
serve per l'installazione offline del bootloader; non è un server OTA Aether.
L'installer chiede la destinazione e la conferma finale prima di modificare i
dischi. Il builder non avvia automaticamente un'installazione.

## Cosa viene rimosso e cosa viene conservato

`packages-runtime.txt` è il contratto dei pacchetti da conservare;
`packages-build.txt` contiene gli strumenti necessari durante la compilazione.
Se un nome compare in entrambi, prevale il runtime. Restano protetti anche i
tre pacchetti Aether, i pacchetti Essential/Protected o di priorità required
già installati e quelli del kernel e della catena di avvio.

In particolare vengono conservati `xauth`, `qdbus-qt6`, `squashfs-tools` e
`xserver-xorg`. Quest'ultimo soddisfa la dipendenza di SDDM da un server X anche
dopo la rimozione di `xvfb`, usato durante lo sviluppo. Rimuovere alla cieca tutte
le dipendenze dei pacchetti di build può rendere non avviabile la sessione
grafica: per questo lo script controlla il piano APT prima di applicarlo.

Il piano usa una copia temporanea dei flag manuale/automatico di APT. Con
`--plan` non vengono modificati i pacchetti o i flag persistenti. Con `--apply`
viene applicata la medesima politica e vengono verificati di nuovo pacchetti,
eseguibili e librerie. Eventuali installazioni sostitutive richieste dal piano
sono un errore da risolvere esplicitamente, non download impliciti.

Solo per chi sta già operando nel chroot preparato:

```sh
AETHER_IMAGE_BUILD=1 /bin/bash /aether-source/build-tools/trim-image.sh --plan
AETHER_IMAGE_BUILD=1 /bin/bash /aether-source/build-tools/trim-image.sh --apply
```

Il rapporto si trova in `/usr/share/aether/build/trim/` dentro l'immagine. Non
è un comando da usare come pulitore periodico sul PC installato.

## Output, versioni e tracciabilità

Con il valore attuale di `VERSION`, l'output standard è:

```text
artifacts/Aether-OS-1.0.0-rc.1-amd64.iso
artifacts/Aether-OS-1.0.0-rc.1-amd64.iso.sha256
artifacts/Aether-OS-1.0.0-rc.1-amd64-packages.tsv
```

I pacchetti custom restano in `.build/rebuild/components/`. Il rootfs si trova
in `.build/rebuild/rootfs/`, mentre `.build/rebuild/evidence/` contiene i log
del bootstrap, dei download, della compilazione, del packaging, del preflight e
della costruzione ISO. I rapporti dei test e della riduzione sono anche in
`/usr/share/aether/build/` dentro l'immagine.

La build registra hash SHA-256 dei sorgenti, versione Aether, eventuale commit
Git e stato modificato del checkout, sorgenti APT del bootstrap, manifest con
le versioni dei pacchetti installati e hash dei `.deb` prodotti o scaricati.
L'assenza di Git non è un ostacolo per un archivio sorgente, purché il comando
`git` sia installato: commit e stato del checkout saranno indicati come null.

Il checksum della ISO consente di rilevare un trasferimento incompleto o una
modifica rispetto al checksum ricevuto. Non costituisce da solo una firma di
identità dell'autore. La firma APT sul repository interno protegge quel
repository con la chiave pubblica fissata nell'immagine.

La chiave privata del repository locale rimane in
`.build/rebuild/media-key/`, fuori dal rootfs. Non distribuirla insieme ai
sorgenti e non copiare l'intera directory di lavoro nella ISO. Il pacchetto
sorgente deve escludere directory di build, cache, rootfs, chiavi private e
artefatti rigenerabili.

## Ricostruzioni controllate

La configurazione predefinita usa i mirror Debian correnti. Una build futura
può quindi ricevere aggiornamenti del kernel e delle librerie. Per selezionare
un archivio storico, scegliere una data disponibile su
[Debian Snapshot](https://snapshot.debian.org/) e passarla nel formato
`YYYYMMDDTHHMMSSZ`:

```sh
sudo env AETHER_SNAPSHOT_DATE=20261214T000000Z \
  SOURCE_DATE_EPOCH=1797206400 AETHER_BUILD_JOBS=2 \
  ./build-tools/build.sh
```

La data è un esempio di formato e scelta temporale, non una certificazione che
tutti gli archivi fossero già sincronizzati in quell'istante. Snapshot serve
l'ultima importazione precedente alla data richiesta quando non esiste quella
esatta. La stessa data viene usata per gli archivi Debian e Debian Security.
Per questi soli sorgenti storici il builder disabilita la scadenza
`Valid-Until`; la verifica crittografica delle firme resta obbligatoria. La
configurazione finale del PC installato torna ai normali mirror aggiornati.

`SOURCE_DATE_EPOCH` viene trasmesso agli strumenti che lo supportano e
registrato nei metadati. `AETHER_BUILD_JOBS` regola il parallelismo di CMake
(da 1 a 99; predefinito 2). I mount interni e l'ambiente dei comandi chroot
vengono preparati dallo script, senza importare le variabili del loader o di
Python del builder.

**Non dichiariamo una riproducibilità binaria bit per bit.** Le firme locali
usano una nuova chiave, gli indici di quel repository hanno date di creazione
e non tutti i metadati dell'immagine sono normalizzati. Una build con gli stessi
sorgenti e pacchetti può avere un hash ISO differente. Gli hash e i manifest
servono a confrontare gli input effettivi; per certificare un output identico
servono due build indipendenti e un confronto dedicato.

## Errori e ripartenza

Quando una fase fallisce, conservare il relativo log. Lo script lascia i file
della build per permetterne l'ispezione e smonta ciò che ha montato. La
successiva esecuzione non riprende una build parziale: segnala la directory
esistente. Dopo avere controllato che non vi siano mount rimasti, spostare la
precedente directory di lavoro e l'eventuale ISO in una destinazione scelta
esplicitamente, quindi iniziare una build nuova. Non usare comandi di rimozione
ricorsiva su percorsi generici o su un rootfs ancora montato.

Se il download GRUB non trova la versione richiesta, non mescolare pacchetti
di versioni diverse: selezionare uno snapshot coerente o rifare il bootstrap
con indici aggiornati. Se il preflight offline fallisce, non aggirare le firme
con `trusted=yes` o `--allow-unauthenticated`; controllare il rapporto e la
corrispondenza fra repository, chiave pubblica e pacchetti del rootfs.

Se il test dell'ordine di avvio fallisce, leggere `system-tests.log` prima di
modificare le dipendenze systemd. Il test riproduce il ciclo che può nascere
perché TLP viene avviato dopo `multi-user.target`: Aether deve dichiarare
esplicitamente lo stesso ordine oltre ad attendere TLP.

## Collaudo della ISO

I test eseguiti durante la build verificano codice, pacchetti, configurazioni e
repository. Occorre poi avviare la **ISO prodotta** in VM BIOS e UEFI, osservare
la sessione grafica, provare Control Center e installazione offline su un disco
virtuale nuovo, spegnere, rimuovere la ISO e avviare il disco installato. I test
VM devono usare dischi creati appositamente, senza collegare dischi reali.

Una VM non misura i watt del portatile. Su hardware reale restano da verificare
accelerazione grafica/video, Wi-Fi, Bluetooth, audio, periferiche, luminosità,
chiusura coperchio, sospensione e ripresa, temperature e consumo a batteria.
Usare la guida `QUICKSTART.it.md` e i comandi diagnostici locali. Distinguere
sempre risultati effettivi, funzionalità non supportate dal PC e prove ancora
da eseguire; nessun test di compilazione giustifica una promessa di consumo zero.

## Riferimenti degli strumenti

- [Manuale Debian di mmdebstrap](https://manpages.debian.org/trixie/mmdebstrap/mmdebstrap.1.en.html): creazione del chroot e gestione di indici e hook.
- [Debian Snapshot, istruzioni d'uso](https://snapshot.debian.org/): formato delle date, archivi storici e `Valid-Until`.
- [Manuale Debian di apt-secure](https://manpages.debian.org/trixie/apt/apt-secure.8.en.html): autenticazione degli archivi APT.
- [Manuale Debian di systemd-analyze](https://manpages.debian.org/trixie/systemd/systemd-analyze.1.en.html): verifica delle unità senza avviarle.
- `build-tools/installer/README.md`: confini e prove dell'installer offline.
- `system/README.md`, `system/RECOVERY.md`: profili energetici, misure reali e recupero dei dati.

Il codice Aether nuovo è GPL-3.0-or-later. Debian, KDE, TLP e gli altri
componenti mantengono le proprie licenze; i firmware eventualmente non liberi
restano soggetti ai relativi termini di distribuzione.
