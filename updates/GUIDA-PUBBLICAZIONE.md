# Aether OS — infrastruttura aggiornamenti RC2

La RC1 originale ha tre pacchetti installati: `aether-power`, `aether-desktop`,
`aether-control` e un helper amministrativo APT/Btrfs. Questo progetto aggiunge
`aether-update` (Qt6/PyQt6), senza sostituire i tre pacchetti. Il file VERSION
resta RC1: non e' stata costruita una nuova ISO o una nuova RC2 completa.
Il sorgente della pagina Updates di Aether Control contiene anche un collegamento
al nuovo centro; il binario RC1 non e' stato ricompilato.

## Maintainer: configurazione una tantum

Usare Debian 13 o WSL Debian, NON una macchina client destinata all'uso quotidiano.
Installare gli strumenti:
```bash
sudo apt update
sudo apt install git gh gnupg dpkg-dev python3 ca-certificates
gh auth login
git config --global user.name "Aether OS Maintainer"
git config --global user.email "IL-TUO-INDIRIZZO-GITHUB"
```
Verificare il contenuto del sorgente prima della pubblicazione.
Lo script seguente crea intenzionalmente un repository **pubblico** e non
sovrascrive un repository gia' presente:
```bash
cd Aether-OS
bash updates/init-github.sh VitoWolf/AetherOS
```
Se il repository esiste gia', importare il codice in un branch separato e
revisionare i cambiamenti prima del push. Il connector della sessione ha
restituito 404 per questo repository e non consente la creazione di nuovi repo;
nessuna pubblicazione remota e' stata effettuata.

## Chiave permanente di rilascio

Generare una nuova chiave (non usare la chiave temporanea del kit):
```bash
gpg --quick-generate-key "Aether OS Release Signing" ed25519 sign 2y
gpg --list-secret-keys --with-fingerprint
```
Conservare e proteggere la chiave privata sul maintainer, mai in GitHub, nei pacchetti
o sui client. Salvare un backup sicuro e il certificato di revoca.
Annotare il fingerprint completo.

## Build, test e pubblicazione

```bash
python3 updates/test_updates.py
bash updates/build-package.sh '1.0.0~rc2' ./dist
bash updates/publish.sh VitoWolf/AetherOS preview ./dist FINGERPRINT_COMPLETO
```
Il repository Pages e' pubblicato sul branch `gh-pages`, senza force push.
Il publisher mantiene i pacchetti precedenti e genera metadata firmati
`InRelease` e `Release.gpg`. Il file `aether-release.gpg` contiene solo la chiave
pubblica. Controllare l'URL restituito e verificare che Pages abbia davvero
pubblicato i file. Il primo canale e' Preview; Stable/Developer esistono soltanto
quando si pubblicano pacchetti con i rispettivi comandi. Non pubblicare RC2 come
Stable. I metadati scadono dopo 90 giorni; ripubblicarli prima della scadenza.
La CI proposta compila/verifica il nuovo pacchetto e produce un artifact non
firmato. La promozione firmata e' deliberatamente manuale: il segreto non va nella CI.
La CI e la pubblicazione remota non sono state eseguite.

## Client: collegamento al repository

Dopo la migrazione locale, ottenere dal maintainer il fingerprint tramite un
canale fidato e il file della chiave pubblica. Verificare che l'URL reale sia
raggiungibile. Esempio, **solo se il deploy e' avvenuto**:
```bash
curl -fL https://vitowolf.github.io/AetherOS/aether-release.gpg -o aether-release.gpg
sudo aether-update-admin enroll https://vitowolf.github.io/AetherOS ./aether-release.gpg FINGERPRINT_COMPLETO preview
```
La chiave viene verificata e copiata in `/usr/share/keyrings/aether-release.gpg`,
la fonte APT usa Signed-By e architettura amd64. Non si disattiva apt-secure.
Aether Update visualizza il canale configurato; cambiare canale non fa
downgrade automatico. Se un canale non esiste la selezione fallisce.
I pacchetti aggiornati verranno scaricati da APT senza una nuova ISO.
Per aggiornare altri componenti Aether occorre compilare e pubblicare i
rispettivi .deb con versioni superiori, verificando conffile e migrazioni.
La struttura di build originale e' inclusa per questo scopo; non e' stata
ricostruita in questo turno.

## Recupero

Creare snapshot VMware prima del primo aggiornamento. Su Btrfs il vecchio
helper crea snapshot root in sola lettura, con i limiti gia' documentati in
`system/RECOVERY.md`. Per errori APT usare `dpkg --audit`, leggere i log e
ripristinare la VM se necessario. Non e' implementato un rollback GRUB
automatico. Non cambiare driver o policy di sospensione senza test fisici.

## Test effettuati in questa sessione

Sei test unitari del nuovo backend e sintassi Python; build Debian;
firma GPG e checksum; APT update da repository locale con stato isolato;
lettura del candidato `1.0.0~rc2`; rifiuto della firma alterata; sintassi shell.
Non e' stata eseguita una sessione grafica PyQt6 in questo ambiente, ne'
la migrazione su una VM RC1. I comandi amministrativi reali richiedono
test sulla macchina dell'utente. Nessun numero di RAM/watt viene dichiarato.
