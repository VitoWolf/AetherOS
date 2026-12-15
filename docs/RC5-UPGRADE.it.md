# Aether OS 1.0.0-rc.5 — la scrivania personale

Questa versione risponde alle prove RC4 sul mini PC: Dock statico, barra troppo
essenziale, avvio di Dolphin al posto di File, richieste amministrative frequenti
e installazione Live poco evidente. Rimane una release candidate; gli esiti
ottenuti e i limiti sono nel [rapporto di qualifica](releases/RC5-QUALIFICATION.it.md).

## Aggiornare un sistema già installato

Aprire **Aether Control → Aggiornamenti → Controlla online**, quindi installare
la nuova versione quando il repository Preview firmato la rende disponibile.
I sei componenti passano insieme a `1.0.0~rc5`. La ISO serve per una nuova
installazione; chi usa RC4 non deve reinstallare il PC o ricopiare ZIP.

Dopo l'installazione, salvare il lavoro e uscire/rientrare nella sessione per
caricare tutti i widget e le impostazioni del desktop. Un riavvio è necessario
soltanto quando indicato dagli aggiornamenti installati; Aether non riavvia
automaticamente il computer. Riaprire Control per vedere il nuovo codice UI.

Il desktop crea una copia privata della configurazione prima della migrazione.
Conserva sfondo, preferenze e collegamenti del Dock; i collegamenti standard ai
file e al terminale vengono indirizzati alle rispettive voci Aether. Pannelli
personalizzati con widget di terzi vengono preservati. La pagina Aspetto rende
esplicita l'eventuale configurazione personalizzata da mantenere.

## Mac, Windows, Dock e Stage

**Aspetto → La tua scrivania** offre tre scelte: Aether Mac, Aether Windows e
Personalizzata. La prima usa menu superiore e Dock centrale; la seconda una
barra inferiore. Le applicazioni e i dati rimangono gli stessi.

Il Dock Aether legge applicazioni e finestre reali dal modello Plasma. Offre
ingrandimento su puntatore o focus della tastiera, indicatori delle app aperte,
menu contestuale e gestione dei collegamenti. Le icone non aggiungono uno strato
di blur individuale. Le animazioni terminano dopo l'interazione. Ultra ed effetti
disattivati possono limitarle; la scelta salvata viene mantenuta.

**Aether Stage** raggruppa le finestre per applicazione in una colonna di
anteprime gestite dal compositore. Un clic richiama il gruppo; Ctrl+clic
unisce o separa le applicazioni che vuoi tenere visibili insieme.
`Meta+Ctrl+G` mantiene l'applicazione attiva nel gruppo; `Meta+Ctrl+Tab` torna
al gruppo precedente. Il motore rispetta schermo, desktop virtuale e attività,
ricorda geometrie e finestre che ha ridotto e non esegue catture periodiche.
Disattivandolo ripristina gli stati che ha gestito, conservando i cambi manuali
e senza aprire finestre già ridotte dall'utente.

Il centro rapido raccoglie controlli effettivi di rete, Bluetooth, audio,
luminosità, media e Stage. Una funzione dipende dal dispositivo e dal servizio
che la espongono. Le finestre e i materiali sono originali Aether/VDS, con
ispirazione macOS; non incorporano il renderer proprietario Apple.

## Richieste di password

In **Privacy e sicurezza** si sceglie fra **Standard** e **Computer personale**.
Il primo passaggio a Computer personale richiede la normale autorizzazione
amministrativa. La scelta rimane dopo logout, riavvio e aggiornamento.

Computer personale autorizza le operazioni indicate di Aether (aggiornamenti,
recupero, profili energetici), PackageKit, rete e montaggio/espulsione dei volumi,
soltanto per l'amministratore scelto nella sessione locale attiva. Non salva una
copia della password. La regola identifica nome e UID e non si trasferisce a un
altro account con uno solo di questi valori riutilizzato.

La scelta non elimina credenziali di NAS, Wi-Fi o servizi online, non cambia
`sudo` e non abilita amministrazione remota senza password. Tornare a Standard
rimuove l'autorizzazione persistente; per farlo l'account deve avere una password.
Se si desidera una nuova password, Control accetta da 4 a 128 caratteri e la
trasmette al processo amministrativo tramite pipe, senza inserirla in argomenti
di comando, cronologia o log.

## Un solo gestore file Aether

Il Dock, il catalogo e l'apertura delle cartelle usano **Aether File**. La stessa
interfaccia gestisce schede, selezione multipla, griglia/lista, clipboard,
cartelle, rinomina, copie ricorsive, spostamenti fra volumi, avanzamento,
annullamento, collisioni e Cestino. La ricerca locale parte su richiesta e
non aggiunge un indicizzatore sempre attivo. Le anteprime locali restano limitate
per dimensione e tipo; file speciali e collegamenti non vengono letti alla cieca.

Per un NAS, aprire **Rete e NAS** o inserire `smb://server/condivisione`;
per SSH usare `sftp://server`. I motori KIO gestiscono autenticazione e trasporto.
Solid integra montaggio ed espulsione dei volumi. Le capacità effettive dipendono
dal protocollo, dal server e dai permessi. Una copia annullata può lasciare file
parziali già scritti: controllare il risultato prima di eliminare l'originale.

La nuova ISO non richiede Dolphin nel proprio elenco di applicazioni. Nei
sistemi aggiornati il pacchetto precedente può rimanere installato, ma non è
proposto come secondo gestore nelle voci Aether. **Aether Terminale** usa il motore nativo
Konsole con profili chiaro/scuro coordinati, mantenendo shell e strumenti SSH.

## Nuova installazione e Live

La ISO RC5 mostra **Installa Aether OS** sulla scrivania localizzata e in
Benvenuto. La Live accede come `aether` e non richiede una password predefinita
da conoscere; il supporto resta un ambiente temporaneo.

Aprendo l'installer si sceglie **Con password** (4–128 caratteri) oppure
**Senza password · PC personale**. In quest'ultimo caso il sistema installato
ha autologin e accesso locale mirato. L'account ha l'autenticazione remota con
password bloccata. Chi usa fisicamente il PC può accedere ai file e alle
operazioni autorizzate. Una password può essere aggiunta successivamente da
Control, rimuovendo l'eccezione di autenticazione locale. La configurazione
globale di PAM, SSH e sudo rimane sotto il controllo dell'amministratore.

La scelta riguarda l'account; non equivale alla cifratura del disco. Disco,
partizioni e riepilogo vengono comunque scelti e confermati in Calamares prima
di scrivere sulla destinazione.

## Recupero e verifiche

Il percorso protetto conserva i sei pacchetti Aether precedenti e verifica firma,
hash e stato della transazione. La pagina Ripristino espone la transazione
recuperabile. Il ritorno a RC4/RC3 riconverte i widget non disponibili, conserva
i collegamenti e disattiva Stage prima del ripristino grafico.

Il recupero dei pacchetti non è un'immagine completa del disco: non annulla
modifiche ai documenti, aggiornamenti Debian/kernel o personalizzazioni esterne.
I cambi di password sono scelte dell'account e non vengono annullati dal rollback.
La compatibilità hardware, l'uscita dalla sospensione e il consumo alla presa
del mini PC richiedono misure sul dispositivo. I dati non disponibili restano
indicati come tali, senza stime trasformate in consumi misurati.
