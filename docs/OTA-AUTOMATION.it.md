# Aether OS — OTA automatico Preview

La RC4 mantiene il repository e la chiave già attivati. Per aggiornare un PC
RC3 iscritto a Preview non occorre ripetere i comandi WSL di questa guida:
seguire [Aggiornamento RC4](RC4-UPGRADE.it.md). La sezione di attivazione
riguarda esclusivamente la prima configurazione della pubblicazione server.

## Una sola configurazione iniziale

La WSL che contiene la chiave Aether esistente serve soltanto per l'attivazione.
I client RC3 già iscritti a Preview mantengono URL e fingerprint. Non è richiesta
una nuova ISO o una nuova iscrizione.

1. Recuperare il file originale Aether-OS-RC3-Aggiornamento.zip (SHA-256:
   de1a81dd2b3de4cca2fef090d3d7b48e4fc51a893cbbe24cc0ff8cdcc8724fb7).
2. In Debian WSL, con l'account proprietario già autenticato:
   ```bash
   sudo apt install -y gpgv unzip dpkg-dev gnupg
   cd ~
   git clone --single-branch --branch development/ota-automation https://github.com/VitoWolf/AetherOS.git Aether-OTA
   cd Aether-OTA
   bash updates/enable-ota.sh "$HOME/Aether-OS-RC3-Aggiornamento.zip"
   ```
   Usare il percorso reale dello ZIP se diverso. Non usare sudo per lo script.
3. Lo script si ferma prima delle modifiche se l'esatto commit della pipeline
   non ha superato CI. Richiede consenso ATTIVA-OTA e la passphrase della chiave.
   Non incollare la chiave o la passphrase in una chat.
4. Controllare [Actions](https://github.com/VitoWolf/AetherOS/actions).
   Il primo run di release/preview deve completare package, sign, deploy e verify.
   Soltanto allora il percorso automatico è collaudato sul server pubblico.

## Sicurezza e scelta di architettura

Per consentire la firma anche a WSL spenta, lo script memorizza una copia della
chiave privata Aether esistente e la relativa passphrase come segreti cifrati
dell'environment aether-preview-signing, limitato a release/preview. Non vengono
committati, pubblicati o stampati. Tuttavia, una compromissione del workflow
autorizzato, del runner o di un account con accesso di scrittura a quel ramo
potrebbe esporre la chiave. Non è equivalente a una chiave offline o a un HSM.
Limitare gli accessi di scrittura e proteggere l'account GitHub con MFA.
Prima di una release Stable pubblica, preferire una gerarchia di firma con chiave
primaria offline e chiave di firma separata, con migrazione della fiducia testata.
Chi preferisce non trasferire la chiave può continuare a firmare dalla WSL.

## Ciclo delle release

Le modifiche vengono sviluppate e collaudate su un ramo di sviluppo. Per una
nuova release, incrementare VERSION e gli identificatori di versione necessari,
eseguire i test e promuovere il commit approvato su release/preview con push
non forzato. La pipeline compila in Debian 13, esegue le suite e prova la firma
con una chiave effimera. Solo il job dedicato alla firma usa i segreti.
Verifica la firma del repository precedente, gli hash e la coerenza dei sei
pacchetti. Rifiuta downgrade e non sostituisce mai i byte di una versione
pubblicata. Un rerun della stessa versione aggiorna i metadati, non i binari.
Conserva i pacchetti precedenti e firma l'indice Preview; stable e developer
non sono pubblicati da questa pipeline. Dopo il push a gh-pages, il deploy
esplicito GitHub Pages pubblica il sito e il job verify controlla l'indice
firmato e tutti e sei i pacchetti della release via HTTPS.

Per la RC4, il manifesto `docs/releases/rc4-packages.json` vincola la
pubblicazione agli stessi DEB dell'artifact CI effettivamente collaudato
nella VM. Il rinnovo successivo verifica e riusa i pacchetti già archiviati,
anche dopo la scadenza dell'artifact Actions. La ISO ha un manifesto separato
e viene pubblicata come prerelease soltanto dopo le sue prove di avvio e
installazione. I dettagli sono in [Qualifica e pubblicazione](../.github/scripts/README.md).

Il workflow su main programma una richiesta di rinnovo il giorno 1 e 15 del
mese alle 03:17 UTC; non accede alle chiavi e non firma direttamente. Se non
esiste release/preview, non fa nulla. Le pianificazioni GitHub possono essere
ritardate o disabilitate dopo periodi di inattività; controllare gli esiti e la
scadenza della chiave (la chiave originale scade nel 2028).

## Uso sul client

Aether Control → Aggiornamenti → Controlla online → Installa aggiornamenti.
La RC3 esegue il primo passaggio con il suo client esistente. Dalla RC4 la
modalità automatica è inizialmente disattivata: si può scegliere controllo,
download o installazione dei componenti Aether. L'installazione automatica
richiede rete completa e non a consumo, alimentazione compatibile e almeno
15 minuti di inattività. Il client non impone riavvii e il timer non sveglia
il computer dalla sospensione. La manutenzione Debian resta distinta.

Il recupero protetto conserva e verifica i sei pacchetti Aether precedenti
prima di modificare il sistema; può recuperarli anche senza rete. Non è un
ripristino completo del disco o del kernel. Gli snapshot Btrfs e il backup
dei documenti rimangono protezioni distinte.

## Recupero

Se il bootstrap fallisce prima della creazione di release/preview, esaminare
l'errore e ripetere solo dopo la correzione; il seed RC3 è immutabile e verificato.
Se il ramo esiste, non usare reset o force-push. Controllare il run Actions e,
dopo aver risolto il problema, eseguire un rerun oppure:
```bash
gh workflow run ota-release.yml --repo VitoWolf/AetherOS --ref release/preview
```
Il server Pages in modalità workflow può restare alla versione precedente se
il deploy fallisce: un push a gh-pages da GITHUB_TOKEN da solo non lo aggiorna.
Non disabilitare i controlli APT. Per revocare l'automazione, rimuovere i due
segreti dell'environment e disabilitare il workflow; se si sospetta che la
chiave sia stata compromessa, organizzare la rotazione della fiducia sui client.
