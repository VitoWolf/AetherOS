# Aether OS — design del desktop

**Versione di lavoro: 1.0.0-rc.3.** La grafica è pensata per un uso quotidiano:
superfici ordinate, testo leggibile e colori coerenti. Il
desktop usa Plasma 6.3 e KWin; Aether aggiunge un proprio tema, la disposizione
dei pannelli, gli elementi grafici originali e i componenti descritti sotto.

## Aspetto e interazione

La barra superiore raccoglie menu, indicatori di sistema, accesso ad Aether
Control e orologio. Il dock inferiore è centrato e flottante, mostra le
applicazioni aperte e si ritrae quando una finestra occupa la sua area. I
controlli delle finestre sono a sinistra. La decorazione iniziale è Breeze,
compilata nativamente e gestita da KWin.

Il vetro si ottiene con superfici SVG originali, bordi sottili, trasparenza e
sfocatura del compositor. Gli elementi SVG vengono memorizzati nella cache:
non esistono un filmato dello sfondo o uno shader animato continuamente. Lo
sfondo vettoriale 4K **Stillwater** è originale e statico.

Sono disponibili tre tavolozze:

| Aspetto | Caratteristiche |
|---|---|
| **Midnight** | Fondi blu antracite, testo chiaro, accenti freddi |
| **Pearl** | Fondi chiari, testo scuro, contrasto leggibile |
| **OLED** | Superfici delle applicazioni nere o molto scure |

La modalità OLED modifica la tavolozza; lo sfondo scelto dall'utente resta
intatto. Un'immagine locale può essere impostata da Aether Control. L'accento
può seguire i colori estratti da Plasma dallo sfondo oppure mantenere quello
della tavolozza. Il carattere principale è Inter, distribuito dal pacchetto
Debian corrispondente.

La ricerca si apre con **Meta+Spazio** o **Alt+Spazio**. KRunner offre ricerca
di applicazioni, calcoli e ricerca locale dei file. Baloo indicizza i nomi:
l'estrazione del contenuto dei documenti è disabilitata nelle impostazioni
iniziali. **Meta+W** apre la panoramica delle finestre; sono predisposti quattro
desktop virtuali. Le gesture sono quelle native di KWin nella sessione
Wayland, subordinate al supporto del trackpad.

## Aether Island

Il componente multimediale nella barra superiore è scritto in QML per Aether.
Mostra copertina, titolo e artista forniti dall'applicazione multimediale e
offre pausa, ripresa, traccia precedente/successiva e apertura del lettore.
Usa il modello MPRIS nativo di Plasma e gli eventi D-Bus.

Non ha timer di aggiornamento, analizzatori audio in background o una forma
d'onda simulata. Quando nessun lettore ha contenuti attivi o in pausa viene
nascosto. Il lettore deve esporre MPRIS e dichiarare le operazioni supportate.

## Effetti e autonomia

Il profilo energetico limita il lavoro grafico decorativo. Le preferenze di
accessibilità rimangono rispettate: se l'utente disattiva gli effetti, il
passaggio a Performance non li riattiva.

| Profilo o preferenza | Comportamento del desktop |
|---|---|
| **Ultra** | Sfocatura e contrasto aggiuntivo disattivati; durata delle animazioni a zero |
| **Efficiency** | Sfocatura moderata, nessun passaggio aggiuntivo di contrasto; durata delle animazioni a zero |
| **Balanced / Performance** | Sfocatura più intensa; durata delle animazioni a zero |
| **Effetti ridotti** | Sfocatura leggera; durata delle animazioni a zero; Ultra mantiene il blur disattivato |
| **Effetti disattivati** | Sfocatura e animazioni disattivate in ogni profilo |

In questa RC il fattore **globale KDE `AnimationDurationFactor` è zero** nelle
impostazioni iniziali e nella policy di ogni profilo. È una mitigazione del
crash di KWin osservato nel disegno dell'ombra animata della decorazione
Breeze 6.3.5 durante la conferma dell'installazione. La chiave governa il fattore
globale delle animazioni KDE, non solo Breeze; sfocatura, intensità del vetro e
tavolozze rimangono invariate. Il controllo della configurazione è superato;
la candidata corrente ha anche completato l'installazione UEFI e avviato il
disco installato senza ISO, con desktop e Control visibili. Il
[rapporto di collaudo](QA.it.md) identifica l'immagine e distingue questo PASS
dall'esito parziale della ripresa S3 nella VM.

Una unità `systemd --user .path` osserva il cambiamento del profilo tramite
inotify e avvia un comando breve che aggiorna KWin. Non serve un ulteriore
demone grafico residente. Anche l'inizializzazione della sessione viene
eseguita una sola volta.

L'orologio non visualizza i secondi. Il terminale parte con sfondo opaco e
cursore non lampeggiante. L'entry di avvio automatico e il widget iniziale di
KDE Connect sono disabilitati; durante la prima creazione della tray Plasma
può comunque attivarne il servizio, come osservato in VM. Le impostazioni del desktop
non impongono frequenze dello schermo o parametri dei dispositivi: queste
decisioni dipendono dalle capacità hardware e dal sottosistema energetico.

Queste scelte riducono attività evitabile; non sono una misura di consumo in
watt. Autonomia, RAM, CPU, sospensione e compatibilità vanno verificate sulla
ISO avviata e sul computer fisico.

## Componenti originali e componenti integrati

| Parte | Provenienza |
|---|---|
| Tema delle superfici, tavolozze, sfondo, icone Aether e disposizione iniziale | Aether OS |
| Aether Island e adattamento degli effetti al profilo energetico | Aether OS |
| Aether Control | Applicazione nativa Qt/QML del progetto |
| Gestione delle finestre, pannelli, dock, panoramica e desktop virtuali | KDE Plasma / KWin |
| Ricerca e indicizzazione dei nomi | KRunner / Baloo |
| Autenticazione della schermata di blocco e notifiche | KDE Plasma, con le impostazioni grafiche di Aether |
| File, terminale, immagini, applicazioni e monitor completo dei processi | Dolphin, Konsole, Gwenview, Discover e KDE System Monitor |
| Tema di avvio statico fornito | Aether, eseguito da Plymouth; include richieste di password e domande |

I programmi KDE mantengono identità, licenza e aggiornamenti upstream. La
personalizzazione Aether non li presenta come applicazioni riscritte da zero.
Sono forniti anche temi Aurorae originali con angoli arrotondati; la
decorazione iniziale resta Breeze durante il collaudo.

## Verifiche svolte

Sono passati **11 controlli automatici** su installazione nella directory
dell'immagine, metadati, SVG, maschere del vetro, limiti degli effetti, lettura
delle preferenze e invocazioni dei comandi senza shell.

Un ulteriore **caso mirato** verifica il fattore zero in entrambe le
configurazioni iniziali e nelle 16 combinazioni di profilo e preferenza effetti,
confermando che la policy della sfocatura non cambia. È passato; non costituisce
un collaudo runtime della mitigazione del crash.

Una sessione Plasma 6.3 in ambiente di prova ha caricato il tema, creato i due
pannelli previsti, visualizzato lo sfondo e applicato le tavolozze e i profili
grafici. L'ambiente di compilazione limita i socket Unix e alcuni servizi:
questa prova non certifica l'avvio completo della ISO o il rendering finale.

La ISO UEFI è stata poi avviata realmente in QEMU: la sessione **Wayland** ha
visualizzato Stillwater, la barra superiore completa e il dock centrato con
tutti e sei i collegamenti. Le prime immagini nere o incomplete precedevano
il completamento del caricamento sotto emulazione CPU TCG e Mesa llvmpipe;
non descrivono le prestazioni di un portatile fisico.

La candidata finale ha poi completato tutte le **38 operazioni** dell'installer
e avviato il sistema Btrfs dal disco senza ISO. La sessione Wayland e Aether
Control sono stati osservati con fattore animazioni zero e blur attivo.
La stessa ISO ha superato anche un avvio **Live USB in BIOS**, con desktop
realmente visibile e servizi attivi; l'installazione BIOS non è stata provata.
Nel singolo ciclo S3/deep della VM, kernel e servizi sono ripresi, ma il display
è rimasto inattivo/nero con timeout `virtio_gpu`, anche dopo lo sblocco.
La ripresa grafica è quindi fallita in quell'ambiente; l'esito complessivo è
parziale e non determina il comportamento del computer fisico.

Il frame della VM ha permesso di individuare una fessura nel bordo del dock.
Corretti i limiti degli elementi SVG, **192 render reali KSvg** a quattro
fattori di scala non presentano più giunzioni trasparenti; l'asset precedente
fallisce lo stesso controllo. La correzione non aggiunge attività grafica.

Il QML effettivo di Aether Island è stato inoltre collegato a un lettore MPRIS
di test tramite D-Bus. Ha visualizzato i metadati e consegnato correttamente
la sequenza **Pausa → Riproduci → Successiva → Precedente → Apri lettore**.
I dati e le sonde della prova non vengono installati nel sistema.

Il collaudo della ISO in macchina virtuale e quello su hardware fisico sono
registrati separatamente nel rapporto generale della distribuzione.
