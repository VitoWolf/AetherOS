# Aether Spaces: desktop virtuali nativi

`aether-workspaces` integra la panoramica, i desktop virtuali e la ricerca della
sessione Plasma già aperta. Le finestre sono quelle reali gestite da KWin;
KRunner continua a essere il motore di ricerca nativo. Il componente non è un
nuovo compositor e non riproduce la demo del sito.

## Utilizzo

Il lanciatore **Aether Spaces** apre la panoramica nativa. Dal suo menu contestuale
si possono richiedere la griglia dei desktop oppure la ricerca KRunner. Sono
disponibili anche questi comandi, da eseguire nel terminale della propria sessione
Plasma, **senza `sudo`**:

```console
aether-workspaces
aether-workspaces overview
aether-workspaces grid
aether-workspaces spotlight
aether-workspaces spotlight "impostazioni schermo"
aether-workspaces list
aether-workspaces current
aether-workspaces switch 2
aether-workspaces rename 2 "Studio"
aether-workspaces create "Progetti"
aether-workspaces create "Comunicazione" --position 2
aether-workspaces status --json
```

| Comando | Comportamento |
| --- | --- |
| Nessun argomento / `overview` | Richiede l’azione KWin `Overview`. Come la scorciatoia nativa, una nuova invocazione può richiudere la panoramica. |
| `grid` | Richiede l’azione KWin `Grid View`, soltanto se esposta dalla sessione e se l’effetto è supportato e caricato. |
| `spotlight [testo]` | Apre KRunner, eventualmente con il testo indicato. Non seleziona e non esegue un risultato. |
| `list` | Legge ID, nome, posizione e desktop corrente reali. L’asterisco indica quello attivo. |
| `current` | Mostra il desktop corrente. |
| `switch indice-o-ID` | Passa a un desktop esistente e verifica il desktop corrente dopo la richiesta. |
| `rename indice-o-ID nome` | Rinomina il desktop indicato e verifica il nome dopo la richiesta. |
| `create nome [--position N]` | Crea un solo desktop. La posizione predefinita è in fondo; il desktop attivo non viene cambiato. |
| `status` | Legge i desktop e verifica separatamente disponibilità di panoramica, griglia e KRunner. |

Gli indici CLI partono da **1**. Le chiamate KWin che richiedono una posizione
partono da 0: la conversione viene effettuata dal programma. Per integrazioni o
script che conservano un riferimento, preferire l’ID restituito da `list`, perché
l’indice può cambiare quando l’utente riordina i desktop.

Il nome può contenere da 1 a 80 caratteri Unicode, senza caratteri di controllo.
Le stringhe con spazi vanno racchiuse tra virgolette nel terminale. Le risposte
JSON conservano anche i nomi preesistenti con virgolette e delimitatori senza
interpretarli come codice.

La creazione è un’operazione **esplicita**: il programma non aggiunge desktop
all’avvio, alla prima apertura o per soddisfare una richiesta di cambio desktop.
La creazione tramite questo helper è limitata a 16 desktop; desktop già esistenti
oltre tale soglia restano leggibili e selezionabili. KWin non espone una transazione
di prenotazione del numero di desktop: la soglia è controllata prima della
richiesta e un cambiamento concorrente ambiguo viene segnalato. Il comando non
riprova automaticamente una creazione e non elimina desktop per compensarla.

## Integrazione nelle applicazioni

Il percorso installato è `/usr/bin/aether-workspaces`. Il catalogo applicazioni
può richiamarlo senza argomenti per aprire Spaces. Per mostrare un controllo di
disponibilità prima del lancio, eseguire:

```console
/usr/bin/aether-workspaces status --json
```

Lo schema è versionato con `schemaVersion: 1`. Tutti i comandi accettano `--json`
prima oppure dopo il sottocomando. I campi comuni sono `command`, `ok` e, in caso
di errore, `error.code` / `error.message`.

Una risposta `status` riuscita contiene:

- `available: true`: KWin risponde e i desktop sono stati letti correttamente;
- `desktops`: oggetti con `index`, `id`, `name`, `current`;
- `capabilities.overview`, `capabilities.grid`, `capabilities.spotlight`: ciascuno
  con `available` booleano e `reason` quando non disponibile;
- `sessionType`: il valore dichiarato da `XDG_SESSION_TYPE`, oppure `unknown`;
- `transport`: `qdbus+busctl` oppure `busctl`;
- `createLimit`: il limite di creazione applicato dall’helper.

`available: true` non implica che tutti gli effetti siano disponibili. Controllare
`capabilities.overview.available` per il pulsante Spaces e il campo corrispondente
per le altre azioni. La sessione può cambiare tra il controllo e il lancio: anche
il codice d’uscita del lancio va gestito.

Le risposte riuscite di `overview`, `grid` e `spotlight` contengono `requested: true`
e `renderVerified: false`. Il servizio ha accettato la richiesta; questo non
certifica che una finestra sia stata effettivamente disegnata o vista dall’utente.
`switch`, `rename` e `create` restituiscono invece `changed` e `desktop` dopo una
lettura di verifica. Un cambio o una rinomina già soddisfatti restituiscono
`changed: false` senza scrivere nuovamente lo stato.

Codici d’uscita:

- **0:** lettura riuscita, cambiamento verificato oppure richiesta di apertura
  accettata, a seconda del comando;
- **1:** sessione, dipendenza o funzionalità non disponibile; chiamata fallita;
  cambiamento non confermato;
- **2:** argomenti non validi. Gli errori di sintassi generali sono emessi da
  `argparse` nel formato standard del terminale.

I codici di errore JSON comprendono `session_unavailable`, `kwin_unavailable`,
`dependency_unavailable`, `root_not_allowed`, `unsupported`, `dbus_error`,
`timeout`, `invalid_reply`, `state_changed`, `invalid_argument`, `limit_reached`
e `not_confirmed`. Il testo è destinato all’utente; usare `error.code` per la logica
dell’applicazione. In particolare, `not_confirmed` **non** significa che il
cambiamento sia stato annullato: rileggere lo stato prima di decidere cosa fare.

## Dipendenze e comportamento della sessione

Il programma usa Python 3 e la sua libreria standard. `busctl`, fornito da
`systemd` nella base Debian di Aether, serve per leggere le risposte D-Bus in JSON.
Rileva anche `qdbus6`, `qdbus-qt6`, i percorsi Qt 6 usuali e un `qdbus` compatibile,
verificandone l’help; uno stub `qtchooser` non configurato viene ignorato. Le
operazioni possono usare solo `busctl` quando qdbus non è presente.

La lettura strutturata non analizza l’output `qdbus --literal`: Qt concatena
stringhe delimitate da virgolette senza escaping sufficiente per ricostruire in
modo univoco nomi arbitrari. Il JSON di `busctl` evita tale ambiguità.

Il bus deve appartenere a una sessione già aperta. L’helper usa
`DBUS_SESSION_BUS_ADDRESS` oppure un socket `bus` esistente nella directory
runtime dell’utente. Non avvia D-Bus, Plasma o KWin. Può attivare KRunner mediante
il suo servizio D-Bus registrato **solo** quando l’utente richiede `spotlight`.
Il servizio `org.kde.KWin` rimane il controllo effettivo della disponibilità:
il solo valore `XDG_SESSION_TYPE=wayland` non prova che KWin sia attivo.

Le operazioni sono indirizzate al bus utente, con vettori di argomenti e senza
shell, `eval`, script KWin generati o privilegi amministrativi. Ogni processo ha
un timeout; gli errori non ristampano indirizzi privati del bus o ambiente del
processo. Nessun servizio residente viene installato.

## Effetti, scorciatoie e finestre

La baseline verificata nel codice upstream è **Plasma/KWin 6.3**. Le azioni della
panoramica e della griglia sono invocate tramite l’interfaccia
`org.kde.kglobalaccel.Component` e soltanto dopo aver controllato:

1. presenza di KWin e KGlobalAccel;
2. supporto e caricamento dell’effetto `overview`;
3. presenza del nome di azione richiesto in `shortcutNames`.

Non viene usato `org.kde.kwin.Effects.toggleEffect`: quel metodo carica o scarica
il plugin dell’effetto; non equivale ad aprire la panoramica. Il programma non
abilita effetti disattivati dall’utente, non modifica scorciatoie e non impone un
layout. Se una funzionalità non è disponibile, la segnala senza applicare una
configurazione alternativa.

Lo spostamento delle finestre tra desktop resta disponibile nell’interfaccia
nativa della panoramica e della griglia. Non è esposto un comando CLI `move`:
l’interfaccia D-Bus dei desktop virtuali della baseline non offre quel metodo.
Non vengono usati espedienti che iniettano script per trasformarlo in un’API.
Non sono esposti comandi per eliminare desktop, chiudere finestre, resettare il
profilo o sostituire il compositor.

## Installazione e verifica

`desktop/install-desktop.sh ROOTFS` copia il programma in
`ROOTFS/usr/bin/aether-workspaces`; il lanciatore viene incluso dal normale
albero `desktop/share/applications`. Come gli altri componenti Aether, lo script
installa soltanto in una directory di immagine e rifiuta la radice `/`.

I test si eseguono dalla radice del repository:

```console
python3 desktop/tests/test_workspaces.py
```

La suite usa un servizio D-Bus simulato per verificare parsing, nomi Unicode,
separazione degli argomenti, timeout/errori, rilevamento qdbus, disponibilità degli
effetti, assenza di scritture nelle letture, limiti di creazione, verifica delle
modifiche, mancato secondo tentativo dopo un esito incerto e contratto JSON.
Questi test non certificano la resa grafica di KWin.

Nell’ambiente di sviluppo di questa modifica non sono presenti un compositor
KWin in esecuzione o un display Wayland/X11. Il tentativo di creare un bus di
prova isolato è inoltre bloccato dall’ambiente con `Operation not permitted`.
La validazione qui disponibile è quindi della logica e del packaging, senza
dichiarare un test grafico nativo che non è stato eseguito. Prima di qualificare
una ISO, verificare `status --json`, la panoramica, la griglia e KRunner in una
sessione reale; poi creare un desktop di prova, rinominarlo e selezionarlo. La
eventuale rimozione successiva si effettua nelle impostazioni Plasma, per scelta
esplicita dell’utente.

## Fonti primarie dell’implementazione

- [KWin 6.3: VirtualDesktopManager D-Bus XML](https://github.com/KDE/kwin/blob/Plasma/6.3/src/org.kde.KWin.VirtualDesktopManager.xml): proprietà `desktops` di tipo `a(iss)`, `current`, metodi `createDesktop` e `setDesktopName`.
- [KWin 6.3: implementazione D-Bus](https://github.com/KDE/kwin/blob/Plasma/6.3/src/dbusinterface.cpp): percorso `/VirtualDesktopManager`, ID del desktop corrente e posizioni da zero.
- [KWin 6.3: Overview](https://github.com/KDE/kwin/blob/Plasma/6.3/src/plugins/overview/overvieweffect.cpp): nomi di azione `Overview` e `Grid View` registrati con KGlobalAccel.
- [KGlobalAccel 6.13: interfaccia Component](https://github.com/KDE/kglobalaccel/blob/v6.13.0/src/org.kde.kglobalaccel.Component.xml): `shortcutNames` e `invokeShortcut`.
- [KWin 6.3: EffectsHandler](https://github.com/KDE/kwin/blob/Plasma/6.3/src/effect/effecthandler.cpp): semantica di `toggleEffect`, `isEffectLoaded` e `isEffectSupported`.
- [Plasma 6.3: interfaccia KRunner](https://github.com/KDE/plasma-workspace/blob/Plasma/6.3/krunner/dbus/org.kde.krunner.App.xml): metodi `display` e `query`.
- [Qt 6.8: conversione dell’output D-Bus](https://github.com/qt/qtbase/blob/6.8/src/dbus/qdbusutil.cpp): formato testuale di `argumentToString`.
- [systemd 257: busctl](https://www.freedesktop.org/software/systemd/man/257/busctl.html) e [implementazione JSON](https://github.com/systemd/systemd/blob/v257/src/busctl/busctl.c): differenza tra valore di una proprietà e lista di argomenti di una risposta a metodo.
