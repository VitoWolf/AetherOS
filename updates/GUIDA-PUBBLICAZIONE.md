# Aether OS RC3 — build e pubblicazione degli aggiornamenti

Questa guida riguarda l'aggiornamento coordinato **1.0.0-rc.3**, con versione
Debian **`1.0.0~rc3`**, per Aether OS amd64 già installato su disco. La procedura
produce e pubblica pacchetti APT; non costruisce una nuova ISO e non promuove la
candidata a Stable.

## Stato del repository e della firma

Il repository [VitoWolf/AetherOS](https://github.com/VitoWolf/AetherOS) esiste e
il canale pubblico **`preview` è già attivo** su GitHub Pages. L'infrastruttura
OTA non deve essere inizializzata di nuovo.

| Elemento | Valore |
|---|---|
| Repository APT | `https://vitowolf.github.io/AetherOS` |
| Branch di pubblicazione | `gh-pages` |
| Canale per RC3 | `preview` |
| Chiave pubblica | `https://vitowolf.github.io/AetherOS/aether-release.gpg` |
| Fingerprint completo verificato della chiave esistente | `1206944B41278832B3DF6568BA712D1AD1ABBC23` |
| Pacchetti coordinati | `aether-release`, `aether-runtime`, `aether-power`, `aether-desktop`, `aether-control`, `aether-update` |

Il fingerprint è quello della chiave pubblica presente sul branch `gh-pages`,
verificato il **14 dicembre 2026**. La corrispondente chiave privata è conservata
nella WSL del manutentore e non è disponibile nell'ambiente che ha preparato
questo aggiornamento. **RC3 deve essere firmata con quella stessa chiave**:
non generare una nuova identità di rilascio per questa pubblicazione.

La presenza del canale Preview non significa che contenga già i pacchetti RC3.
Questi diventano disponibili online dopo la firma, il push del publisher e il
completamento del deploy GitHub Pages. L'installazione locale del bundle può
avvenire prima della pubblicazione OTA.

## Bundle compilato e sorgenti: due percorsi distinti

**Chi aggiorna il proprio PC usa il bundle già compilato.** L'archivio
`Aether-OS-RC3-Aggiornamento.zip` contiene i binari Aether, il manifest e
`install-upgrade.py`; non richiede CMake o la compilazione di Qt. Le dipendenze
mancanti vengono risolte da APT. Procedura e verifiche sono nella
[guida all'aggiornamento RC3](../docs/RC3-UPGRADE.it.md).
Le invocazioni dell'installer devono usare la modalità isolata:
`python3 -I install-upgrade.py --check` per la verifica e
`sudo python3 -I install-upgrade.py` per l'installazione.

**Chi pubblica il bundle già compilato** può usare `Pubblica-RC3.sh`, incluso
nell'archivio, dalla WSL che possiede la chiave di rilascio e l'accesso GitHub:

```bash
bash Pubblica-RC3.sh
```

**Chi modifica i sorgenti** segue invece la build descritta qui sotto e pubblica
la directory `dist/rc3`. La semplice esecuzione di `updates/build-package.sh`
crea soltanto `aether-update`: non ricompila il centro di controllo e non
costruisce l'aggiornamento completo dei sei componenti.

## Build dei sei pacchetti da sorgente

Usare Debian 13 amd64, anche in una VM o WSL dedicata. Dalla radice del progetto,
che contiene `VERSION`, installare gli strumenti di build e test:

```bash
sudo apt-get update
sudo apt-get install --no-install-recommends \
  build-essential cmake ninja-build python3 python3-pyqt6 python3-pil \
  dpkg-dev gnupg gzip git gh curl ca-certificates nodejs \
  qt6-base-dev qt6-declarative-dev libkf6windowsystem-dev \
  qml6-module-qtquick-controls qml6-module-qtquick-layouts \
  qml6-module-qtquick-dialogs qml6-module-qtquick-window \
  qml6-module-qtquick-templates qml6-module-qtqml-workerscript \
  libqt6svg6 qt6-svg-plugins
```

Compilare l'applicazione nativa ed eseguire le suite:

```bash
cmake -S apps -B .build/native-rc3 -G Ninja \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_SKIP_RPATH=ON
cmake --build .build/native-rc3 --parallel 2
ctest --test-dir .build/native-rc3 --output-on-failure
python3 -I -m unittest discover -s system/tests -p 'test_*.py' -v
python3 -I -m unittest discover -s desktop/tests -p 'test_*.py' -v
QT_QPA_PLATFORM=offscreen python3 -I -m unittest discover -s updates -p 'test_*.py' -v
```

Costruire l'aggiornamento completo:

```bash
bash build-tools/build-upgrade.sh dist/rc3 .build/native-rc3
python3 -I build-tools/validate-upgrade.py dist/rc3 '1.0.0~rc3'
(cd dist/rc3 && sha256sum --check SHA256SUMS)
```

`build-upgrade.sh` richiede il binario nativo già compilato. Legge `VERSION`,
converte `1.0.0-rc.3` in `1.0.0~rc3`, crea i sei `.deb`, verifica il contratto
fra componenti e scrive `SHA256SUMS`. `aether-control` è `amd64`; gli altri cinque
pacchetti sono `all`. Le dipendenze collegano le versioni dei componenti per
impedire un insieme incoerente. Pubblicare l'intera directory validata, senza
mescolarla con pacchetti di build precedenti.

La configurazione CI in
[`.github/workflows/update-ci.yml`](../.github/workflows/update-ci.yml) compila
ora il codice C++/Qt, esegue CTest e le suite di sistema, desktop e updater,
quindi costruisce e verifica gli stessi sei pacchetti. Produce un artifact
senza firma del repository. Alla stesura di questa guida, **la nuova pipeline
RC3 non è ancora stata eseguita su GitHub Actions**: la configurazione del
workflow e i test locali non equivalgono a una run remota riuscita. La firma di
pubblicazione resta sulla macchina del manutentore.

## Pubblicazione firmata dalla WSL del manutentore

Prima di pubblicare, verificare l'accesso GitHub e la presenza della chiave
privata già usata dal repository:

```bash
AETHER_SIGNING_FINGERPRINT=1206944B41278832B3DF6568BA712D1AD1ABBC23
gh auth status
gpg --list-secret-keys --with-fingerprint "$AETHER_SIGNING_FINGERPRINT"
```

Se la chiave non compare, usare la WSL in cui è già conservata. La chiave privata
non deve essere inserita nel repository, nei pacchetti, nell'archivio distribuito
o negli artifact CI. Il fingerprint pubblico non permette di ricrearla.

Dalla checkout sorgente, dopo build e verifiche:

```bash
bash updates/publish.sh VitoWolf/AetherOS preview ./dist/rc3 \
  "$AETHER_SIGNING_FINGERPRINT"
```

Il publisher recupera il branch `gh-pages` esistente, conserva i pacchetti
precedenti, rigenera gli indici e firma `InRelease` e `Release.gpg`. Esporta
soltanto la chiave pubblica e controlla che corrisponda al file già pubblicato.
Il commit viene inviato con un push normale, **senza force push**. Non serve
eseguire `init-github.sh` né ricreare il repository.

Le versioni pubblicate sono immutabili: il generatore rifiuta un file `.deb`
già presente con lo stesso nome e contenuto differente. Per una correzione
successiva usare una nuova versione coordinata dei componenti; non cancellare
o rinominare i pacchetti per aggirare il controllo. Conservare una copia dei
sei `.deb` effettivamente pubblicati e dei loro checksum. La firma APT protegge
gli indici e gli hash dei pacchetti; non è una firma separata di ogni `.deb`.

I metadati generati hanno `Valid-Until` a 90 giorni. Per rinnovarli prima della
scadenza è possibile ripubblicare gli stessi pacchetti immutati con la chiave
esistente. RC3 va pubblicata su `preview`; la disponibilità degli altri canali
dipende dai rispettivi indici pubblicati e non viene creata implicitamente da
questo comando.

## Verifica dopo il deploy e aggiornamento dei client

Attendere il completamento del deploy GitHub Pages e verificare i metadati
serviti dall'URL pubblico. In una directory temporanea:

```bash
curl --fail --location \
  https://vitowolf.github.io/AetherOS/aether-release.gpg \
  --output aether-release.gpg
curl --fail --location \
  https://vitowolf.github.io/AetherOS/dists/preview/InRelease \
  --output InRelease
gpg --show-keys --with-fingerprint ./aether-release.gpg
gpgv --keyring "$PWD/aether-release.gpg" ./InRelease
```

Il fingerprint mostrato deve essere
`1206944B41278832B3DF6568BA712D1AD1ABBC23`. La verifica della firma prova che i
metadati sono firmati dalla chiave; controllare anche che il client veda i sei
candidati RC3, poiché un deploy precedente può essere ancora raggiungibile.

Un client già collegato al repository conserva la configurazione della chiave
e non richiede un nuovo enrollment. In **Aether Update**, selezionare `preview`
e usare **Controlla online**. Per controllare da terminale gli indici e le
versioni candidate:

```bash
sudo apt-get update
apt-cache policy aether-release aether-runtime aether-power \
  aether-desktop aether-control aether-update
```

Per un client che non ha ancora il repository configurato, ottenere la chiave
pubblica e verificarne il fingerprint come sopra, quindi:

```bash
sudo aether-update-admin enroll https://vitowolf.github.io/AetherOS \
  ./aether-release.gpg 1206944B41278832B3DF6568BA712D1AD1ABBC23 preview
```

L'helper verifica il fingerprint e installa la chiave pubblica in
`/usr/share/keyrings/aether-release.gpg`; la fonte usa `Signed-By` e architettura
`amd64`. Le verifiche `apt-secure` restano abilitate. Cambiare canale non provoca
un downgrade automatico. Gli aggiornamenti dei pacchetti arrivano tramite APT
senza richiedere ogni volta una nuova ISO.

## Collaudo e recupero

La compilazione, i test automatizzati e la firma sono verifiche distinte dal
collaudo della distribuzione installata. Consultare il
[rapporto RC3](../docs/RC3-COLLAUDO.it.md) e il
[rapporto desktop RC3](../desktop/VALIDATION-RC3.it.md) per gli esiti
osservati. Il workflow remoto non sostituisce le prove di aggiornamento da una
precedente installazione né i test su hardware fisico.

Per la prima prova usare una VM di cui sia disponibile uno snapshot o un backup
verificato. Su Btrfs gli snapshot Aether seguono i limiti descritti in
[`system/RECOVERY.md`](../system/RECOVERY.md). In caso di problemi APT controllare
`dpkg --audit` e i log prima di ripetere l'operazione. Il ripristino automatico
tramite GRUB non è implementato. Non vengono dedotti numeri di autonomia, watt
o requisiti minimi di RAM dal successo della build o della pubblicazione.
