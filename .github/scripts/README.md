# Pubblicazione dell'ISO RC5 qualificata

`publish_image.py` pubblica un artifact ISO già costruito e collaudato. Non
costruisce l'immagine, non inventa un esito di QA e non crea il manifesto di
autorizzazione. La pubblicazione è separata dall'ambiente che firma APT: usa
soltanto il token temporaneo del workflow con `actions: read` e `contents: write`.

Il job `publish-image` viene eseguito dopo la verifica pubblica del repository
Preview. Rimane **skipped** quando `docs/releases/rc5-image.json` manca oppure
`VERSION` è diverso da `1.0.0-rc.5`, anche se un manifesto RC5 storico resta nel
repository. Non è associato a un ambiente contenente chiavi di firma.

## Manifesto: schema 1

Il responsabile della release deve creare e committare il file soltanto dopo
aver provato **avvio e nuova installazione della specifica ISO**. Il test di
aggiornamento RC4→RC5 su una precedente installazione è una prova separata e
non sostituisce il collaudo del nuovo supporto.

Campi obbligatori:

| Campo | Valore |
| --- | --- |
| `schema_version` | Numero intero `1` |
| `repository` | `VitoWolf/AetherOS` |
| `version`, `architecture`, `tag` | `1.0.0-rc.5`, `amd64`, `v1.0.0-rc.5` |
| `source_commit` | I 40 caratteri del commit esatto utilizzato dal builder |
| `run_id`, `run_attempt`, `artifact_id` | Interi positivi osservati nelle API GitHub |
| `artifact_name` | `Aether-OS-1.0.0-rc.5-amd64` |
| `iso` | Oggetto con `name`, `size` in byte e `sha256` osservati |
| `assets` | Tre nomi esatti dei sidecar, ciascuno con `size` e `sha256` |
| `qualification` | Due esiti veri, percorso e hash del rapporto committato |

`artifact_digest` è facoltativo e, se presente, deve avere forma
`sha256:<64 caratteri esadecimali>`. Il digest ZIP restituito da GitHub viene
comunque verificato quando l'API lo fornisce. Il file scaricato è sempre vincolato
all'artifact ID esatto, alla dimensione e ai quattro hash del manifesto.

Questa è soltanto una struttura da completare con valori osservati: contiene
segnaposto e QA disattivata, quindi non supera la validazione.

```json
{
  "schema_version": 1,
  "repository": "VitoWolf/AetherOS",
  "version": "1.0.0-rc.5",
  "architecture": "amd64",
  "tag": "v1.0.0-rc.5",
  "source_commit": "<commit esatto osservato>",
  "run_id": 0,
  "run_attempt": 0,
  "artifact_id": 0,
  "artifact_name": "Aether-OS-1.0.0-rc.5-amd64",
  "artifact_digest": "sha256:<digest ZIP osservato>",
  "iso": {
    "name": "Aether-OS-1.0.0-rc.5-amd64.iso",
    "size": 0,
    "sha256": "<SHA256 ISO osservato>"
  },
  "assets": {
    "Aether-OS-1.0.0-rc.5-amd64.iso.sha256": {"size": 0, "sha256": "<SHA256 del file sidecar>"},
    "Aether-OS-1.0.0-rc.5-amd64-packages.tsv": {"size": 0, "sha256": "<SHA256 manifest pacchetti>"},
    "Aether-OS-1.0.0-rc.5-amd64-provenance.json": {"size": 0, "sha256": "<SHA256 provenienza>"}
  },
  "qualification": {
    "boot_verified": false,
    "installation_verified": false,
    "report": "docs/releases/RC5-QUALIFICATION.it.md",
    "report_sha256": "<SHA256 del rapporto reale>"
  }
}
```

Il rapporto deve dichiarare i risultati osservati, gli hash e i limiti delle
prove. Il publisher ne controlla l'hash nel commit della release; non interpreta
il testo come sostituto delle verifiche umane o dei log del collaudo.

## Vincoli prima di qualsiasi scrittura remota

La checkout deve corrispondere al commit del workflow e non avere modifiche
tracciate. Il commit del builder deve esserne un antenato; soltanto file sotto
`docs/` e `.github/` possono essere diversi. Viene controllata anche l'assenza
di differenze in `apps`, `desktop`, `system`, `updates`, `build-tools`, `design`,
`VERSION` e `LICENSE`. Una modifica del prodotto richiede una nuova ISO e un
nuovo collaudo.

Il primo caricamento richiede il run e il tentativo esatti conclusi con successo
nel repository del proprietario, attraverso `image-build.yml` sul ramo
`development/rc5-experience`. L'artifact deve appartenere a quel run e commit, essere
ancora disponibile e avere il nome previsto.

Lo ZIP deve contenere esattamente i quattro file con nomi canonici, senza
directory, duplicati, link, cifratura o percorsi esterni. I membri vengono letti
in streaming con dimensioni vincolate: nessun percorso dello ZIP viene estratto
sul filesystem. Gli hash devono coincidere con il manifesto; la provenance deve
confermare commit pulito, run, tentativo, versione, architettura e hash ISO. Il
manifesto pacchetti deve contenere tutti i sei componenti Aether alla versione
`1.0.0~rc5`. Nessun file viene rinominato o rigenerato durante la pubblicazione.

Ogni asset deve essere inferiore a **2 GiB**. Se la nuova ISO supera questo limite
la procedura si ferma prima di creare tag o release. Non suddivide il supporto e
non pubblica uno ZIP al posto dell'ISO unica richiesta.

## Release immutabile e ripetizione del job

Il tag `v1.0.0-rc.5` viene creato sul commit esatto della prima pubblicazione e
non viene mai spostato. Il commit del builder deve esserne un antenato senza
differenze nel prodotto. Se vengono aggiunti soltanto documentazione o workflow,
i controlli successivi conservano il tag originale invece di pretendere che
segua la nuova HEAD.
Una nuova release viene creata come **draft prerelease** con un marcatore che
lega il suo contenuto al SHA256 del manifesto. Solo dopo il caricamento e la
verifica dei quattro asset la draft diventa una prerelease visibile; non viene
impostata come Latest stabile.

Una draft interrotta può essere completata soltanto se marcatore, tag e asset già
presenti corrispondono. Un asset dal nome uguale con dimensione o hash differente,
un caricamento incompleto o un asset aggiuntivo fanno fermare il processo. Non
esistono operazioni di cancellazione, sovrascrittura, `--clobber` o force-push.

Quando la prerelease è già pubblicata, il job verifica tag, quattro nomi,
dimensioni e hash degli asset pubblicati e termina senza modificarli. Questo
percorso non dipende dalla scadenza degli artifact Actions. Se GitHub non espone
un digest per un asset, il contenuto viene scaricato e il SHA256 viene calcolato.
Il token del workflow viene inviato solo alle API GitHub; i redirect verso blob
storage ricevono una richiesta HTTPS priva di `Authorization`.

## Pacchetti OTA qualificati

`promote_packages.py` applica la stessa distinzione fra compilazione e consegna
ai sei DEB RC5. Il job esegue comunque compilazione e test, poi, se esiste
`docs/releases/rc5-packages.json`, promuove gli otto file dell'artifact CI
qualificato: sei DEB, `SHA256SUMS` e `PACKAGE-VALIDATION.json`. Il manifesto lega
commit, run e tentativo, artifact, dimensioni, hash e rapporto VM. La verifica
del prodotto e della validazione dei pacchetti precede la sostituzione di
`dist/upgrade`. I binari ricompilati dal job non sostituiscono quelli collaudati.

Dopo la prima pubblicazione, il rinnovo recupera gli stessi sei DEB dai blob
regolari di `origin/gh-pages`, ne verifica ogni hash e ricostruisce i due file
di validazione identici. Non dipende quindi dalla durata degli artifact CI.
Un insieme parziale o diverso viene rifiutato, senza ripiegare su nuovi binari
della stessa versione. Una versione successiva deve incrementare gli
identificatori del prodotto; un manifesto RC5 storico non viene applicato
automaticamente alle versioni future.

`image-qa-transfer.yml` serve soltanto al trasporto interno dei byte ISO già
costruiti quando il connettore non accetta un archivio di grandi dimensioni.
Verifica l'artifact originale, produce parti limitate e controlla che la loro
concatenazione abbia dimensione e hash dell'ISO originale. Non è un collaudo
di avvio o installazione e non pubblica una release. La consegna all'utente
resta un unico file ISO nella release GitHub.

## Verifica offline

I test non richiedono credenziali e non effettuano chiamate di rete:

```sh
python3 -B -m unittest discover -s .github/scripts -p 'test_*.py' -v
```

Dopo aver salvato localmente le risposte API del run attempt e dell'artifact,
il controllo completo senza pubblicazione è:

```sh
python3 -I .github/scripts/publish_image.py verify \
  --checkout . \
  --release-sha "$(git rev-parse HEAD)" \
  --archive /percorso/artifact.zip \
  --run-metadata /percorso/run-attempt.json \
  --artifact-metadata /percorso/artifact.json
```

Questa modalità legge soltanto ZIP, Git e metadati locali. Non legge un token,
non estrae file su disco e non crea tag, release o manifesto. Per il run attempt,
l'endpoint è `/repos/VitoWolf/AetherOS/actions/runs/RUN_ID/attempts/ATTEMPT`; per
l'artifact è `/repos/VitoWolf/AetherOS/actions/artifacts/ARTIFACT_ID`.

## Fonti API primarie

- [Limiti degli asset delle release](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)
- [Artifact Actions, digest e download](https://docs.github.com/en/rest/actions/artifacts)
- [Identità e tentativi dei workflow run](https://docs.github.com/en/rest/actions/workflow-runs)
- [Creazione e pubblicazione di una draft](https://docs.github.com/en/rest/releases/releases)
- [Caricamento, digest e download degli asset](https://docs.github.com/en/rest/releases/assets)
