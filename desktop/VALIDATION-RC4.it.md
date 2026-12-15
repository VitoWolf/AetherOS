# Collaudo desktop RC4

Questa scheda riguarda il componente `desktop/` di **1.0.0-rc.4**. Il collaudo
completo di aggiornamento OTA, avvio Wayland, installazione e rollback della
release è separato. Non è una certificazione dell'autonomia di un portatile.

## Verifiche eseguite

| Prova | Risultato e ambito |
|---|---|
| Suite Python / modello API Plasma | 38 test superati: preferenze, installazione in staging, SVG, migrazione selettiva e ripetibile, backup privati, layout personali, ripristino compatibile RC3, hash/versione/ricevuta, cache del renderer e limiti energetici |
| Launchpad | Moduli reali Plasma 6.3.6 e Kicker: catalogo delle applicazioni installate, sezione Aether da 8 voci, ricerca senza distinzione di maiuscole, esecuzione reale di una innocua applicazione di prova; Light e Dark |
| Centro rapido | Caricamento reale dei tre componenti nativi con NetworkManager, BlueZ, PulseAudio/PipeWire e PowerDevil; sei scorciatoie native eseguibili; Light e Dark; hardware assente indicato come non disponibile |
| Media Island | Probe mantenuto RC3: metadati e cinque chiamate MPRIS reali verso il player di prova (`Pause`, `Play`, `Next`, `Previous`, `Raise`) |
| Superfici Crystal | 32 render reali KSVG: temi traslucido/opaco, prefissi normale/floating, scale 1, 1.05, 1.25 e 2; nessuna giuntura trasparente nei bordi |
| SDDM Prism | Greeter reale SDDM 0.21 in `--test-mode`, Qt 6.8.2, modelli utente/sessione/tastiera e rendering. Nessun errore QML del tema. Autenticazione PAM e azioni di alimentazione non eseguite sull'host |
| Aurorae | Finestra Qt reale gestita da KWin 6.3.6 in Xvfb con Mesa OpenGL: decorazione Aether Light, bordi arrotondati e tre semafori realmente disegnati e verificati nei pixel |
| Renderer Qt Quick software puro | Limite osservato: KWin selezionava Aurorae ma non disegnava le parti SVG senza compositor. È un fallimento visuale registrato, non un pass dedotto dai metadati |

## Fallback automatico

L'applicazione dell'aspetto interroga una sola volta le informazioni di KWin,
con limite di sei secondi. llvmpipe, softpipe, altri renderer software, QPainter
e compositor disabilitato attivano superfici opache e disattivano il blur.
Se è selezionata la decorazione Aurorae di Aether, il fallback usa Breeze.
Decorazioni e temi di terze parti restano personali. Le preferenze richieste
`effects`, colore e profilo energetico restano salvate; la risposta JSON descrive
anche lo stato effettivo e la ragione del fallback.

Il controllo di stato legge una cache legata al boot e alla sessione e non
interroga il compositor. La migrazione RC4 richiama la politica dopo il cambio
della decorazione. Non viene introdotto alcun servizio di polling.

## Evidenze e riproduzione

I probe salvano log, immagini e JSON nella directory di output specificata.
Nella sessione di sviluppo i risultati si trovano in:

- `.build/desktop-tests-rc4.log`
- `.build/desktop-runtime-rc4/` e `.build/desktop-runtime-new/`
- `.build/desktop-frame-result.log`
- `.build/desktop-greeter-rc4/`
- `.build/desktop-decoration-opengl-rc4/`
- `.build/desktop-decoration-rc4/` per il limite del renderer puro

Comandi e dipendenze sono riportati nel README desktop. Tutti i probe usano
profili temporanei, lanciano solo fixture innocue e chiudono i processi figli.
Gli screenshot rappresentano applicazioni e componenti realmente renderizzati;
non sono mockup di funzionalità mancanti.

## Limiti

I probe locali non hanno radio Wi-Fi/Bluetooth, uscita audio o retroilluminazione
reali: verificano API, caricamento e gestione esplicita dell'assenza, non la
compatibilità di ogni dispositivo. Non misurano Watt, RAM finale dell'ISO o
consumo in sospensione. Aurorae OpenGL è stato provato su Mesa llvmpipe, senza
GPU fisica; la politica di produzione usa comunque il fallback leggero su
questo renderer. Sospensione, display multipli, driver proprietari e autonomia
richiedono collaudo sull'hardware destinatario.
