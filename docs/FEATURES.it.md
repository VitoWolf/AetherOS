# Aether OS: funzioni effettive e limiti

**Versione: 1.0.0-rc.5.** Aether è una distribuzione derivata da Debian 13 per
PC x86-64, con un desktop personalizzato, un centro di controllo nativo e
strumenti energetici originali. Questa versione è un rilascio candidato: la
parola «Stable» non viene usata per anticipare il risultato del collaudo.

Questo documento distingue ciò che è scritto appositamente per Aether dai
componenti Debian e KDE integrati. Le prove della ISO, dell'installer e
dell'hardware fisico sono registrate nel rapporto generale di collaudo: una
funzione presente nel codice non equivale automaticamente a una funzione
qualificata su ogni PC.

## Desktop e aspetto

| Funzione | Implementazione presente |
|---|---|
| Base del sistema | Debian GNU/Linux 13, pacchetti e kernel della distribuzione |
| Sessione grafica | Plasma 6 e KWin; Wayland come esperienza principale, compatibilità dipendente dall'hardware |
| Barra e layout | Barra menu Mac con applicazione attiva e comandi di finestra; alternativa Windows con barra inferiore; migrazione con backup e conservazione dei collegamenti |
| Dock | Widget Aether con TasksModel, ingrandimento finito su hover/focus, apertura app, gruppi finestre, pin, menu contestuale e un solo materiale di sfondo |
| Stage | Script KWin e colonna laterale per gruppi di app, applicazione mantenuta tra i gruppi, rispetto di schermo/desktop e ripristino dello stato alla disattivazione |
| Vetro | Superfici SVG originali, trasparenze, bordi e sfocatura KWin; ripiego opaco quando gli effetti sono disattivati |
| Temi | Chiaro, scuro e OLED, con tavolozze Aether coordinate |
| Sfondo | Opera vettoriale originale Prism, statica; selezione di immagini locali da Aether Control |
| Colore dinamico | Accento estratto dallo sfondo tramite Plasma; scelta alternativa dell'accento della tavolozza |
| Controlli delle finestre | Decorazioni Aurorae Aether con semafori; Breeze come fallback quando il rendering è software; chrome nativo nelle app Aether |
| Launchpad | Catalogo e ricerca delle applicazioni reali, preferiti, scorciatoie Aether e comandi di sessione |
| Accesso | Tema SDDM Prism originale; autenticazione e selezione delle sessioni gestite da SDDM |
| Ricerca | KRunner su Meta+Spazio e Alt+Spazio: applicazioni, calcoli e ricerca locale |
| Indicizzazione | Baloo con indicizzazione iniziale dei nomi; estrazione del contenuto dei documenti disabilitata |
| Panoramica | KWin Overview, quattro desktop virtuali e gesture native Wayland sui trackpad compatibili |
| Blocco e notifiche | Componenti KDE con impostazioni grafiche Aether; autenticazione affidata al sistema esistente |

Il desktop ha una direzione estetica originale ispirata all'essenzialità di
macOS. Il vetro usa le possibilità native del compositor: non incorpora il
renderer proprietario Liquid Glass di Apple e non promette equivalenza visiva
o funzionale con macOS.

### Aether Island

Il widget multimediale è scritto in QML per Aether. Mostra titolo, artista, album e
copertina forniti dal lettore; consente di scegliere fra più lettori MPRIS e offre pausa/ripresa, traccia precedente,
successiva e apertura del lettore. Le capacità del programma multimediale
determinano quali controlli sono disponibili.

Usa MPRIS e gli eventi D-Bus. Non contiene un timer per animare continuamente
una forma d'onda o una posizione simulata. Quando non c'è contenuto attivo o in
pausa, il widget è nascosto. Il lettore multimediale deve supportare MPRIS.

## Aether Control: applicazione originale

Aether Control è compilato in C++ con interfaccia Qt 6/QML. Si apre su richiesta,
usa un'unica istanza quando il bus della sessione è disponibile e non richiede
Electron, WebView o un server web. Riunisce in una sola finestra le sezioni
seguenti.

| Sezione | Funzioni |
|---|---|
| Panoramica | Modello del computer, CPU, sessione grafica, memoria reale, batteria e collegamenti alle applicazioni |
| Centro di controllo | Interruttori Wi-Fi e Bluetooth tramite i servizi di sistema, volume e muto con WirePlumber, luminosità tramite PowerDevil se esposta, accesso ai pannelli nativi |
| Energia | Quattro profili, dati della batteria, capacità, salute, scarica in watt, stima dell'autonomia e capacità di sospensione |
| Monitor | CPU e RAM da `/proc`, grafici degli ultimi 60 campioni, processi ordinati per uso della CPU e memoria residente |
| Archiviazione | Volumi montati, spazio disponibile, file, NAS/SMB, accesso alla gestione partizioni, backup delle cartelle e capacità degli snapshot |
| Aggiornamenti | Versioni installate, APT Debian esplicito, OTA Aether protetto, automazione opzionale, cronologia e indicazioni di riavvio |
| Ripristino | Recupero dei pacchetti Aether precedenti, snapshot Btrfs, rimozione verificata con conferma, pulizia della cache e guida |
| Gaming e compatibilità | Inventario passivo hardware/driver; stato dei componenti e installazione su richiesta di Steam, Mesa 32 bit, VMware Tools e Flatpak |
| Applicazioni | Catalogo dei programmi nativi presenti; i programmi non inclusi sono indicati e non hanno un pulsante di avvio attivo |
| Aspetto | Mac/Windows/personalizzata, Stage, ingrandimento Dock, tema chiaro/scuro/OLED, sfondo locale, accento e preferenze degli effetti |
| Sicurezza | Standard/Computer personale persistenti per l’account locale attivo, nuova password 4–128 caratteri via pipe, preferenze di blocco e diagnostica della protezione disponibile |
| Informazioni | Versione, kernel, architettura, componenti, documentazione delle licenze e diagnostica locale |

Le operazioni amministrative usano azioni ammesse esplicitamente e Polkit.
I programmi vengono avviati con percorso e argomenti distinti, senza costruire
comandi di shell da testo libero. Un errore del servizio viene mostrato, non
trasformato in un successo grafico.

Il monitor campiona ogni due secondi soltanto mentre la pagina Monitor è
visibile e la finestra è attiva. Le letture energetiche avvengono ogni quindici
secondi sulle pagine che le mostrano, sempre con la finestra attiva. Riduzione a
icona, perdita del focus o cambio di pagina fermano i timer non necessari.
I grafici vengono ridisegnati quando arriva un campione o cambia la dimensione.

Il comportamento dei timer è coperto da una prova del backend reale: i campioni
si fermano quando la finestra è inattiva e riprendono quando torna attiva. È una
verifica del comportamento del software, non una misura dell'autonomia del PC.

## Energia e batteria

TLP è il gestore dei parametri energetici. Aether aggiunge selezione del profilo,
validazione delle capacità, dati leggibili e integrazione grafica. PowerDevil
continua a occuparsi di luminosità, inattività e interazioni della sessione.
Il sistema evita di sovrapporre un secondo gestore delle preferenze CPU a TLP.

| Profilo | Scelta effettiva |
|---|---|
| Ultra Endurance | Preferenze conservative disponibili sulla CPU, turbo disabilitato ove supportato, effetti grafici essenziali |
| Efficienza | Preferenze orientate al risparmio, mantenendo il turbo disponibile e una grafica moderata |
| Bilanciato | Preferenze più reattive con alimentatore e più conservative a batteria |
| Prestazioni | Preferenze orientate alla reattività; consumo e temperatura possono crescere |

Le impostazioni vengono limitate alle capacità dichiarate dal kernel. Non
vengono imposti undervolt, frequenze GPU, curve delle ventole, ASPM forzato o una
modalità universale di sospensione. Nella sessione Live si evita di sospendere
il supporto USB da cui il sistema sta funzionando.

Le modifiche degli effetti sono gestite da eventi e da comandi che terminano,
senza un demone Python residente. Il profilo Ultra limita gli effetti anche se
è stata selezionata la preferenza grafica completa. La scelta esplicita di
disattivare gli effetti rimane rispettata negli altri profili.

### Come leggere i valori

- **Percentuale e Wh:** arrivano dalle batterie del sistema. Quando presenti
  più batterie, vengono aggregate in base ai dati disponibili.
- **Watt di scarica:** descrivono l'energia che sta uscendo dalla batteria.
  Non diventano una stima del consumo totale alla presa di un desktop senza
  sensori adeguati.
- **Watt di ricarica:** sono distinti dalla scarica e non vengono mostrati come
  consumo del computer.
- **Autonomia stimata:** è calcolata solo nelle condizioni in cui è sensata e
  cambia con il carico; non è il risultato di una prova completa di durata.
- **RAPL:** l'eventuale misura su richiesta riguarda il package CPU, non tutto
  il computer.
- **Dato non disponibile:** viene mostrato come tale, con un trattino; non viene
  sostituito da un numero dimostrativo o da un obiettivo di progetto.

Non sono stati trasformati in risultati raggiunti gli obiettivi originari di
400–700 MB, 0–1% di CPU, 2–5 W o 0,1–0,3 W in sospensione. Devono essere misurati
sul sistema realmente avviato, a parità di schermo, periferiche e attività.
Un computer acceso non può avere consumo energetico zero.

### Sospensione e ibernazione

Il sistema mantiene la modalità selezionata dal kernel e usa le richieste
standard di logind/desktop. Il pulsante di ibernazione è disponibile solo se
logind dichiara una configurazione utilizzabile. Non viene attivata una politica
automatica sospensione→ibernazione senza una configurazione di swap/resume e
una prova di ripresa sul computer destinato all'uso.

La selezione automatica universale della frequenza dello schermo non è
implementata: la frequenza si gestisce con il pannello nativo e il supporto
effettivo dipende dallo schermo e dal driver.

## Applicazioni: cosa è originale e cosa è integrato

Aether Control, File e Benvenuto sono applicazioni originali native Qt/C++/QML.
Gli altri programmi mantengono identità e licenza dei rispettivi progetti.

| Esigenza | Componente |
|---|---|
| File, volumi e NAS | Aether File: schede, griglia/lista, selezione multipla, clipboard, ricerca locale su richiesta, anteprime raster, operazioni KIO ricorsive, progressi, conflitti, cancellazione e cestino; SMB/SFTP con autenticazione del server e Solid per mount/espulsione |
| Introduzione al sistema | Benvenuto in Aether con scelta effettiva di aspetto e profilo |
| Foto e immagini | Gwenview |
| Terminale e SSH | Aether Terminale, launcher e profili coordinati sopra il motore Konsole; strumenti SSH di sistema |
| Editor di testo e codice | Kate |
| Archivi compressi | Ark |
| Documenti e PDF | Okular |
| Browser | Firefox ESR |
| Musica locale | Elisa |
| Installazione di software | Discover, APT e supporto Flatpak presente nei pacchetti configurati |
| Processi e monitor completo | KDE System Monitor |
| Partizionamento | KDE Partition Manager |
| Gestione dettagliata del desktop | KDE System Settings |

**Auralith non è stato portato su Linux in questa versione.** Il lettore
predefinito è Elisa. Una presenza di Auralith nel catalogo o un pulsante privo
di implementazione non viene usata per simulare quel porting.

Il supporto Wine/Proton o un account Spotify non equivalgono a compatibilità
universale con le applicazioni Windows e non vengono dichiarati collaudati da
questa integrazione.

## Installer e aggiornamenti

L'installer grafico usa Calamares 3.3 con branding Aether e moduli upstream per
partizioni, utenti e bootloader. Il comando canonico è `aether-installer`:
verifica la sessione Live e gestisce l'autorizzazione grafica. Non sceglie un
disco né avvia un'installazione in automatico. Il riepilogo di Calamares e la
conferma dell'utente precedono le modifiche alle partizioni.

La Live mostra l’installer sulla scrivania XDG localizzata e in Benvenuto;
non richiede una password predefinita da conoscere. Il primo selettore distingue
password da 4 a 128 caratteri e accesso personale senza password. Il secondo
percorso imposta autologin e accesso locale mirato; l’account rimane bloccato
per l’autenticazione remota con password. Nessuna modifica globale a common-auth,
sudo o sshd. Impostando poi una password da Control viene rimossa l’eccezione
PAM locale dell’account.

La configurazione propone Btrfs con sottovolumi separati per sistema, home,
cache e log; ext4 resta disponibile. Il supporto di installazione contiene un
repository locale firmato per i pacchetti del bootloader necessari al percorso
BIOS o UEFI, così l'installazione non dipende da un download in quel momento.
La verifica della firma e della risoluzione delle dipendenze avviene prima
delle operazioni di partizionamento.

L'immagine è destinata a x86-64. La compatibilità con UEFI a 32 bit non viene
dichiarata; Secure Boot, cifratura e ripresa dall'ibernazione richiedono le prove
specifiche del percorso di avvio. Il rapporto generale distingue la sola
presenza della configurazione dalle installazioni realmente completate.

Gli aggiornamenti ordinari usano i repository Debian configurati e verificano
le firme. Il controllo iniziale legge l'indice locale; il pulsante «Controlla
online» aggiorna quell'indice. L'utente avvia l'installazione dei pacchetti e
non viene richiesto un riavvio automatico. L'aggiornamento permanente è
disabilitato nella sessione Live temporanea.

Le modalità automatiche sono facoltative e inizialmente disattivate. Il timer
non sveglia il PC né lo riavvia; alimentazione, rete, inattività e preflight
limitano le attività automatiche. Sono esclusi da questo automatismo gli
aggiornamenti generali Debian, che conservano un pulsante esplicito.

Il repository pubblico Aether è disponibile su GitHub Pages con indici APT
firmati. Il canale Preview distribuisce i componenti originali; RC5 coordina
sei pacchetti con versioni esatte e aggiunge le dipendenze necessarie. La chiave
di fiducia esistente viene conservata. La pubblicazione di una nuova release
richiede la firma del manutentore: avere compilato il bundle non lo rende già
disponibile online. Sono presenti anche un installer locale del bundle e un
centro aggiornamenti Qt con avanzamento reale per fase, verifica delle versioni
installate e riavvio esplicito, eventualmente programmabile.

## Backup, snapshot e recupero

Il backup delle cartelle in Aether Control è reale: usa `rsync` come utente
normale e crea una nuova cartella datata nella destinazione scelta. Non cancella
le copie precedenti. Rifiuta una destinazione uguale o interna alla sorgente,
gli URL remoti e la radice del filesystem come origine. I filesystem montati
all'interno della cartella sorgente non vengono attraversati automaticamente.
Se si interrompe la copia, il risultato viene indicato come backup parziale.

Questa funzione copia file personali. Non crea un'immagine avviabile del disco,
non è una pianificazione Time Machine e non certifica un ripristino completo
del sistema.

Gli snapshot Btrfs creano e verificano una vista in sola lettura della radice
su un sistema installato compatibile. Le partizioni EFI/boot, altri filesystem
e sottovolumi separati non diventano automaticamente parte di quella copia.
La funzione è disattivata quando si usa ext4 o la sessione Live.

La RC4 conserva i sei pacchetti Aether precedenti prima delle transazioni
protette. Un fallimento attiva un ripristino compensativo; una transazione
interrotta viene verificata al boot o al ritorno dell’alimentazione. La pagina
Ripristino permette di richiamare l’ultima transazione verificata. Non è un
sistema A/B del disco e non ripristina automaticamente kernel, bootloader o
file personali. I limiti sono documentati in [AUTOMATION](../system/AUTOMATION.it.md).

## Verifiche del centro di controllo

La qualifica specifica RC5 è registrata nel [rapporto di rilascio](releases/RC5-QUALIFICATION.it.md).
Le seguenti verifiche erano già presenti sul runtime Debian 13 / Qt 6.8.2 e
vengono mantenute nella suite di regressione:

- compilazione Release C++ completata;
- prove dei contatori CPU, delle conversioni della memoria e del parsing dei
  processi, comprese assenze, contatori incoerenti e nomi con parentesi;
- prova effettiva dello stop/ripresa dei timer del monitor e dei limiti dei
  comandi amministrativi;
- caricamento di tutte le dodici pagine QML di Control, delle viste File e dei tre passaggi Benvenuto nei tre temi, senza errori QML;
- operazioni file senza sovrascrittura, cancellazione delle copie parziali, anteprime limitate e rifiuto di FIFO/symlink;
- cattura di schermate dal rendering Qt effettivo.

Le schermate del centro di controllo renderizzate nell'ambiente di compilazione
leggono i dati di quell'ambiente: la RAM mostrata non è un benchmark della ISO.
Le prove di rete, audio, Bluetooth, accelerazione grafica, installazione,
sospensione e autonomia devono essere valutate nei rispettivi rapporti della
macchina virtuale e del PC fisico.

## Riferimenti del progetto

- [Design e componenti del desktop](DESIGN.it.md)
- [Centro di controllo nativo](../apps/README.md)
- [API energetiche e manutenzione](../system/API.md)
- [Gestione energetica e limiti delle misure](../system/README.md)
- [Installer offline e verifiche](../build-tools/installer/README.md)
- [Guida rapida alla prova](QUICKSTART.it.md)

Il codice e la grafica nuovi di Aether sono GPL-3.0-or-later. I componenti
upstream mantengono le proprie licenze e attribuzioni.
