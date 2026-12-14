# Aether OS 1.0.0-rc.3 — aggiornamento del sistema

RC3 aggiorna insieme desktop, centro di controllo, motore energetico, infrastruttura
APT, librerie di esecuzione e identificazione del sistema. È un aggiornamento
installabile per Aether OS amd64 già installato su disco. La versione Debian dei
sei pacchetti è `1.0.0~rc3`; la versione mostrata all'utente è `1.0.0-rc.3`.

## Installazione del bundle già compilato

1. Avvia la tua installazione di Aether e collegala a Internet. Sul portatile,
   collega l'alimentatore. Estrai l'archivio **Aether-OS-RC3-Aggiornamento.zip**.
2. Apri la cartella estratta in Dolphin e premi **F4** per il terminale nella
   cartella corrente. Esegui:

   ```bash
   sudo python3 -I install-upgrade.py
   ```

3. Attendi il messaggio che conferma tutte e sei le versioni installate. APT
   scarica dai repository Debian le dipendenze eventualmente mancanti. La durata
   dipende dalla connessione e dal disco. Il bundle contiene già i binari Aether;
   non serve compilare il progetto.
4. Salva il lavoro e scegli **Riavvia** dal menu di sistema. Il riavvio è
   richiesto dall'utente, non avviene automaticamente. Al prossimo accesso il
   desktop applica la migrazione compatibile con il layout Aether esistente.
5. Apri **Aether Control → Informazioni** e **Aether Update → Sistema e canale**.
   Controlla la versione `1.0.0-rc.3` e i sei componenti `1.0.0~rc3`.

Per verificare soltanto l'integrità dei pacchetti:

```bash
python3 -I install-upgrade.py --check
```

Il controllo confronta SHA-256, nome, versione e architettura dei pacchetti. Il
manifest serve a rilevare file incompleti o alterati rispetto all'archivio
consegnato. Gli aggiornamenti online continuano a usare la firma del repository
APT già configurato; il bundle non sostituisce la tua chiave di fiducia.
Il flag `-I` avvia Python in modalità isolata, escludendo dal percorso di import
la cartella estratta e i moduli dell'utente.

## Cosa cambia

| Area | Implementazione RC3 |
|---|---|
| Interfaccia nativa | Dodici sezioni, palette Aether condivisa, simboli vettoriali, sidebar compatta, ricerca `Ctrl+K`, temi chiaro/scuro/OLED |
| Desktop | Nuove superfici e icone native, centro rapido Plasma, Island multimediale con album e scelta del lettore |
| Migrazione | Backup delle impostazioni prima della modifica; aggiorna i pannelli riconosciuti, conserva launcher e preferenze personali |
| Energia | Quattro profili, telemetria reale, temperatura/cicli/pressione memoria quando disponibili, conservazione del profilo durante l'upgrade |
| Aggiornamenti | Preflight batteria/spazio/stato DPKG, avanzamento APT reale per fase, verifica delle versioni installate, cronologia limitata, indicazione di riavvio |
| Riavvio | Conferma esplicita, pianificazione a 15/30/60 minuti e annullamento della pianificazione creata da Aether |
| Ripristino | Snapshot Btrfs, identificazione delle capacità, guida, rimozione verificata di snapshot Aether e pulizia della cache APT |
| Compatibilità | Installazione su richiesta di Steam, Mesa 32 bit, VMware Tools, Flatpak/Flathub, lettore multimediale e stampa/scansione |
| Librerie | Qt/QML e immagini SVG, PipeWire/Bluetooth, FFmpeg, archivi, KIO/SMB, SSH e integrazione OpenVPN/WireGuard |

Le applicazioni integrate, tra cui Dolphin, Konsole, Firefox ESR, Discover,
Gwenview e Okular, continuano a ricevere gli aggiornamenti dei rispettivi progetti.
Il centro di controllo Aether è un'applicazione C++/Qt/QML originale.

## Impostazioni conservate

Il profilo energetico viene acquisito prima della rimozione del vecchio file
posseduto dal pacchetto RC1 e ripristinato dopo l'installazione. I file personali,
il nome del computer, la configurazione di rete e il repository firmato non
vengono riconfigurati dall'aggiornamento della versione.

La migrazione del desktop opera sull'utente connesso, una volta per versione.
Un layout personalizzato non riconosciuto resta invariato. In **Aspetto** puoi
richiamare l'azione di aggiornamento del desktop quando desideri verificare
nuovamente la migrazione. Il percorso del backup viene comunicato dall'helper.

## Efficienza e materiali grafici

Le superfici traslucide usano KWin quando disponibile. Con effetti ridotti,
profilo Ultra Endurance o compositor non disponibile, la UI usa superfici opache.
I widget non eseguono animazioni continue né controlli periodici dei processi.
Il centro di controllo interrompe il campionamento periodico quando la finestra
è nascosta o inattiva; le misure frequenti dei processi appartengono alla vista
Monitor. La migrazione termina dopo l'esecuzione e la sincronizzazione dell'aspetto
usa notifiche del filesystem.

Il fattore delle animazioni KDE rimane a zero: conserva la mitigazione della
regressione Breeze osservata nella base RC1. Il design premium non implica
aggiungere animazioni a costo della stabilità.

## Aggiornamenti online dal repository esistente

Il repository pubblico può servire RC3 soltanto dopo la firma con la chiave
privata già usata per RC2. Questa chiave resta sul computer del manutentore.
L'archivio include uno script di pubblicazione che usa il fingerprint pubblico
esistente e rifiuta una sostituzione involontaria della chiave.

Dalla **WSL già configurata per la pubblicazione**, nella cartella estratta:

```bash
bash Pubblica-RC3.sh
```

Dopo il completamento della distribuzione GitHub Pages, seleziona il canale
`preview` e **Controlla online** su Aether. La pubblicazione conserva i pacchetti
precedenti e non forza il ramo Git. L'installazione locale del bundle può essere
eseguita prima della pubblicazione OTA.

## Ambito del collaudo

Il rapporto allegato distingue test automatizzati, rendering reale Qt/Plasma,
prove in macchina virtuale e verifiche hardware ancora non eseguite. RC3 rimane
una release candidate. Le prove su un sistema virtuale non certificano la
sospensione, Wi-Fi, GPU o batteria di ogni portatile.
Il riepilogo delle verifiche è in [RC3-COLLAUDO.it.md](RC3-COLLAUDO.it.md).

Non viene dichiarato consumo nullo. Per confrontare i profili sullo stesso
computer, usa il benchmark energetico con luminosità, rete e carico equivalenti;
le misure di autonomia richiedono una batteria fisica e tempo di osservazione.
Il ripristino automatico dal menu di avvio non è implementato: gli snapshot
Btrfs e il recupero da supporto Live sono documentati separatamente.
