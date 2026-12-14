# Verifica desktop Aether RC3

**Versione:** 1.0.0-rc.3  
**Data:** 14 dicembre 2026  
**Ambito:** asset, integrazione Plasma e migrazione delle preferenze utente.

Questo rapporto riguarda le modifiche RC3. `VALIDATION.it.md` conserva le
verifiche precedenti della RC1: i suoi risultati di boot e installazione non
certificano automaticamente la nuova candidata.

## Controlli eseguiti

`python3 -m unittest discover -s desktop/tests -v`: **25 test superati**.

- Conservata la regressione del fattore animazioni: zero in tutte le 16
  combinazioni di profilo ed effetti; policy blur invariata.
- Installazione in staging completa con nuovo tema icone, helper di migrazione
  eseguibile, palette e widget. `/` resta una destinazione rifiutata.
- SVG con identificatori univoci, nessun codice o risorsa esterna e maschere
  nine-slice presenti. La geometria corretta delle superfici RC1 è conservata.
- Centro rapido caricato su richiesta, chiamate tramite modelli KDE, senza
  timer o motore di comandi periodici. Island resta basata su notifiche MPRIS.
- Snapshot completo e privato prima della prima modifica, hash verificati,
  preferenze personali conservate, temi personalizzati rispettati.
- Layout non riconosciuti lasciati invariati, aggiornamento ripetuto senza
  duplicati, root rifiutato, nessuna modifica se una copia fallisce.
- In caso di sessione interrotta o widget assente dopo l'operazione, il backup
  resta disponibile e non viene registrato un successo.
- Migrazione al login una volta per versione: le nuove sessioni RC3 non vengono
  riscritte, i layout personali sono preservati, i login successivi non
  interrogano nuovamente Plasma quando la versione è già registrata.
- Lo script JavaScript di produzione è eseguito anche su un modello isolato
  dell'API Plasma con due pannelli Aether, dock personalizzato e pannello terzo:
  soltanto i due collegamenti Aether previsti sono sostituiti.

La prova del modello JavaScript verifica la selezione dei pannelli e
l'idempotenza; non sostituisce la disponibilità delle API nel runtime KDE.
Le copie contengono i file presenti su disco al momento dell'aggiornamento; il
manifest registra anche l'inventario della sessione attiva.

## Runtime Plasma effettivamente eseguito

Il test ripetibile `tests/runtime-rc3.py` è stato eseguito con pacchetti Debian
13 estratti in un SDK isolato: **Plasma 6.3.6 e Qt 6.8.2**, rendering software
offscreen e bus D-Bus locale temporaneo. Esito finale:

| Verifica | Risultato |
|---|---|
| Caricamento QML del Centro rapido | PASS, tutti i componenti creati nel vero runtime Plasma |
| Modello applicazioni KDE | PASS, sei desktop entry di prova risolte dal vero FavoritesModel |
| Avvio applicazione | PASS, `trigger()` ha realmente eseguito l'executable innocuo della fixture e creato il marcatore atteso |
| Launcher impostazioni KF6 | API disponibile nel runtime; non viene cambiata alcuna impostazione del computer ospite |
| Cattura del Centro rapido | PASS, immagine del contenuto con sfondo opaco per verificarne testo, geometria e contrasto |
| Island e metadati | PASS, titolo, artista, album e artwork locale forniti dal player MPRIS della fixture |
| Comandi multimediali | PASS, sequenza esatta `Pause`, `Play`, `Next`, `Previous`, `Raise` ricevuta su D-Bus |
| Sintassi Python e shell | PASS |

Comando utilizzato dalla radice del progetto:

```sh
python3 desktop/tests/runtime-rc3.py --sdk .build/sdk --output .build/desktop-runtime
```

Il test produce `result.json`, log di runtime e `quickcenter-dark.png`. Le
desktop entry di prova, gli strumenti di cattura e i callback sono inseriti
soltanto in copie temporanee; non entrano nei widget distribuiti. La cattura
usa il fallback opaco: non è una dimostrazione di blur GPU o rifrazione.
Il test non qualifica i moduli hardware delle impostazioni né tutti i player
multimediali. L'ambiente offscreen non supporta ombre o posizionamento di una
sessione desktop completa; le relative segnalazioni sono attese.

Il nuovo helper di migrazione è verificato tramite backup reali in directory
temporanee e mediante il modello dell'API Plasma. Il suo uso sull'intera
sessione installata appartiene al collaudo della distribuzione.

## Limiti

Non sono misurati consumi fisici, autonomia, wake-up della CPU, prestazioni GPU,
gesti touchpad o configurazioni con più monitor reali. L'assenza di polling nei
widget Aether non implica consumo nullo del sistema o delle applicazioni.
La mitigazione Breeze mantiene `AnimationDurationFactor=0`; il blur resta
regolato dal profilo energetico. Questa candidata resta RC fino al collaudo
della distribuzione completa e dell'hardware di destinazione.
