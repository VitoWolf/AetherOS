# Aether OS 1.0.0-rc.5

Immagine di prova per PC Intel/AMD a 64 bit, derivata da Debian 13.
Non è una versione certificata Stable. Leggere il rapporto di collaudo
[RC5](releases/RC5-QUALIFICATION.it.md) per distinguere i test eseguiti da quelli mancanti.

## Avvio dalla chiavetta

1. Verificare SHA-256 usando il file di checksum allegato. Su Windows:
   `Get-FileHash .\Aether-OS-1.0.0-rc.5-amd64.iso -Algorithm SHA256`
2. Scrivere la ISO su una chiavetta vuota da almeno 8 GB con Rufus
   (https://rufus.ie/). Se viene richiesta la modalità, usare DD.
   La scrittura cancella la chiavetta selezionata: controllare il dispositivo.
3. Aprire il menu di avvio del PC e selezionare la chiavetta.
4. Selezionare **Prova senza installare**. La sessione live non installa
   automaticamente nulla sul disco del computer.
5. Se l'immagine non parte con Secure Boot, disattivarlo temporaneamente.
   Questa build non dichiara una catena Secure Boot certificata.
6. La sessione Live accede automaticamente come `aether`, senza password
   da ricordare. Sulla scrivania compare **Installa Aether OS**.

Per un primo test sono consigliati 4 GB di RAM e una GPU con driver Mesa.
Il supporto hardware effettivo dipende dai driver Linux e dal firmware del PC.
Il supporto a Mac Intel specifici, Apple T2, Apple Silicon e NVIDIA proprietaria
non è certificato da questa build. Non usare l'immagine x86_64 su Apple Silicon.

## Desktop

- Dock nativo flottante con ingrandimento al passaggio; barra menu Mac oppure barra inferiore Windows dalla pagina Aspetto.
- Stage: gruppi di finestre per app, attivazione dal centro rapido o da Aspetto; Meta+Ctrl+G mantiene un’app tra i gruppi, Meta+Ctrl+Tab torna al gruppo precedente.
- Ricerca: Alt+Spazio. Panoramica di finestre e desktop: Meta+W.
- Centro di controllo: icona Aether nel dock o `aether-control`; ricerca interna con Ctrl+K.
- Launchpad: icona Aether nella barra superiore o nel dock. Centro rapido: icona dei controlli nella barra superiore.
- Impostazioni complete: Impostazioni di sistema KDE.
- File, volumi e NAS: Aether File dal Dock. Digitare `smb://indirizzo-del-nas` oppure `sftp://server` nella barra del percorso; le credenziali della rete restano quelle del server.
- Terminale: Aether Terminale dal catalogo o da File, con il motore Konsole e profili coordinati.
- Musica locale: Elisa. Auralith non viene dichiarato portato su Linux.
- Applicazioni: Discover. Aggiornamenti del sistema: Aether Update o la pagina Aggiornamenti.
- Per cambiare l'aspetto usare la pagina Aspetto del centro di controllo.

## Energia e verifica del PC

Aether usa TLP come unico responsabile delle impostazioni CPU e periferiche.
Le modalità Ultra, Efficiency, Balanced e Performance applicano solo opzioni
gestite dal sistema. Le modifiche richiedono l'autenticazione amministratore.
PowerDevil gestisce schermo, luminosità, blocco e coperchio.
Il sistema mostra i watt solo quando esiste una misura reale disponibile.
Assenza di batteria o di un sensore significa dato non disponibile, non 0 W.

Per un confronto utile, mantenere uguali luminosità, rete e carico di lavoro,
attendere la fine delle attività di avvio, scollegare l'alimentatore e misurare
per almeno 10 minuti. Non confrontare una sessione live compressa con un sistema
installato senza indicare questa differenza. Una VM non misura l'autonomia reale.

`aether-diagnostics --help` mostra come creare un rapporto locale da condividere.
`aether-power benchmark --help` mostra la raccolta delle misure nel tempo.
Controllare anche Wi-Fi, Bluetooth, audio, video, trackpad, uscita da sospensione
e consumo a coperchio chiuso. L'ibernazione richiede configurazione compatibile
di swap/resume e non viene forzata universalmente.

## Installazione e dati

Aprire **Installa Aether OS** dalla scrivania o da Benvenuto. Il primo passo
chiede **Con password** (4–128 caratteri) oppure **Senza password · PC personale**.
Poi Calamares chiede disco, partizioni, nome utente e conferma finale.
Senza password vengono abilitati accesso automatico e autorizzazioni personali
locali; chi usa fisicamente il PC può accedere ai file e alle operazioni indicate.
Una password può essere impostata successivamente in Privacy e sicurezza.
Fare un backup prima di installare; il partizionamento può cancellare dati.
Per la prima prova usare la sessione live oppure una macchina virtuale.
I backup dei file si creano dalla pagina Archiviazione. Gli snapshot, quando
disponibili su Btrfs, non sostituiscono un backup su un altro disco.
Gli aggiornamenti del codice Aether usano il repository Preview firmato già
configurato dalle ISO RC3, RC4 e RC5. La disponibilità di una nuova versione richiede la
sua pubblicazione firmata. Seguire [la guida RC5](RC5-UPGRADE.it.md) per
aggiornamenti, automazione opzionale e recupero dei sei componenti Aether.
Gli snapshot Btrfs e il ripristino completo del disco restano procedure distinte.

## Sorgenti e licenze

Il codice personalizzato è GPL-3.0-or-later. I pacchetti Debian mantengono
le rispettive licenze in /usr/share/doc/PACCHETTO/copyright.
Il manifest completo si trova in /usr/share/aether/package-manifest.tsv.
Questa distribuzione non è un prodotto ufficiale Debian, KDE o Apple.
