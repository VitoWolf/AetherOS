# Aether OS · Prism e VITO DESIGN SYSTEM

La RC5 usa una direzione grafica originale ispirata alle interfacce macOS e iOS:
superfici chiare, spaziatura leggibile, icone illustrate e materiali coerenti.
Il desktop è Plasma 6 con KWin; le applicazioni originali sono native Qt/C++/QML.
Non viene eseguito un browser per disegnare la scrivania.

## Una sorgente comune

`design/vds-aether.json` contiene i token semantici adattati dal VITO DESIGN
SYSTEM: palette, accento, testo, separatori, raggi, spaziature, tipografia e
politica dei materiali. Il documento registra la provenienza e la revisione
dei token. Le app lo incorporano nelle risorse Qt; il generatore degli asset
desktop lo usa per palette, icone, superfici e decorazioni. SDDM e installer
usano lo stesso vocabolario visivo.

| Tema | Superfici e comportamento |
|---|---|
| Chiaro | Fondi perla e bianchi, testo scuro, azioni blu; iniziale nelle nuove installazioni |
| Scuro | Fondi antracite, testo chiaro, accento azzurro |
| OLED | Fondi neri e molto scuri nelle app e nei pannelli; lo sfondo personale resta invariato |

La migrazione conserva una scelta esplicita già presente. Inter è distribuito
dal pacchetto Debian corrispondente; corpo, etichette e titoli mantengono una
gerarchia coerente. Non sono inclusi loghi, font o artwork proprietari Apple.

## Scrivania e finestre

Il wallpaper **Prism** è un'opera vettoriale originale statica. La barra superiore
raccoglie Launchpad, menu delle applicazioni compatibili, indicatori, centro
rapido, MPRIS e orologio senza secondi. Il dock flottante mostra collegamenti
e finestre. Launchpad legge il catalogo reale delle applicazioni installate:
ricerca, preferiti e avvio usano le API Plasma/Kicker.

Le decorazioni Aurorae Aether offrono i controlli a semaforo. Le finestre native
Control, File e Benvenuto disegnano i propri controlli e possono essere spostate
e ridimensionate. Le impostazioni di una decorazione di terze parti non vengono
sostituite dalla migrazione. SDDM Prism presenta utenti, sessioni e tastiera;
autenticazione e azioni di alimentazione restano di competenza di SDDM.

Il centro rapido carica su richiesta controlli reali per rete, Bluetooth,
audio e luminosità. I dispositivi assenti non sono simulati. Il widget Aether
Island usa gli eventi MPRIS per metadati, pausa/ripresa, tracce e apertura del
lettore, senza animazione permanente o forma d'onda dimostrativa.

## Vetro e costo del rendering

Le superfici combinano SVG originali, bordi sottili, trasparenze e sfocatura
KWin. Gli asset sono memorizzati nella cache. Non viene introdotto uno shader
animato in permanenza né un video di sfondo. Il profilo energetico e le capacità
del compositor limitano il lavoro decorativo.

| Condizione | Politica effettiva |
|---|---|
| Ultra oppure effetti disattivati | Blur disattivato, tema opaco `aether-solid` |
| Effetti ridotti su renderer compatibile | Blur leggero, senza passaggio aggiuntivo di contrasto |
| Efficiency | Blur moderato |
| Balanced / Performance | Blur più intenso, entro la preferenza richiesta |
| llvmpipe, softpipe, altro renderer software o QPainter | Blur disattivato, superfici opache, Breeze se era selezionata Aurorae Aether |

L'applicazione dell'aspetto esegue una sola richiesta limitata nel tempo a
`KWin.supportInformation`; il controllo di stato legge una cache legata alla
sessione e al boot. Non c'è polling del renderer. La scelta personale degli
effetti viene conservata separatamente dallo stato effettivo.

Il fattore globale KDE resta prudente per la mitigazione di Breeze 6.3.5.
Il Dock RC5 usa animazioni finite proprie, avviate da puntatore o tastiera,
indipendenti dalle decorazioni. Ultra, effetti disattivati e riduzione del
movimento ne limitano l’attivazione senza cancellare la preferenza salvata.
Un'unità utente `.path` reagisce al cambiamento del profilo energetico e termina
dopo aver applicato la configurazione.

## Migrazione e recupero

La migrazione RC5 opera nel contesto dell'utente, riconosce i pannelli Aether e
conserva dock personalizzati, collegamenti, sfondo e preferenze. Prima di
modificare la configurazione crea un backup privato. Non sovrascrive la home
dal processo amministrativo dei pacchetti.

Se una transazione protetta ripristina i pacchetti RC4 o RC3, l’helper conservato
e verificato con hash converte solamente i widget Aether non più disponibili:
riconverte il Dock preservandone i collegamenti, disattiva Stage e rimuove i
relativi elementi senza toccare pannelli di terze parti. La configurazione originale del greeter viene
ripristinata solo se coincide esattamente con quella generata. Non viene
riavviato il display manager mentre l'utente sta lavorando.

## Qualifica e limiti

Il [rapporto RC5](releases/RC5-QUALIFICATION.it.md) registra il collaudo corrente.
Il [rapporto desktop RC4](../desktop/VALIDATION-RC4.it.md) conserva i test storici di
migrazione, render KSVG, catalogo/avvio Launchpad, API del centro rapido,
greeter SDDM e decorazione effettivamente disegnata da KWin. Le prove del
sistema completo e dell'OTA sono separate dai probe dei singoli componenti.

Un renderer software sotto emulazione CPU non misura le prestazioni di una GPU
fisica. Non si trasformano le scelte di progetto in una promessa di watt,
RAM o autonomia. Sospensione, display multipli, driver proprietari e autonomia
richiedono verifiche sul computer destinato all'uso.
