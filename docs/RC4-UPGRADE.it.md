# Aether OS 1.0.0-rc.4 · Prism

La RC4 rinnova la scrivania e le applicazioni originali sulla base Debian 13
già utilizzata dalla RC3. È una release candidate: la qualifica del software
e della macchina virtuale non certifica consumi e sospensione su ogni portatile.

[Note della release](RELEASE-NOTES.it.md) ·
[Rapporto di qualifica RC4](releases/RC4-QUALIFICATION.it.md) ·
[Release e download](https://github.com/VitoWolf/AetherOS/releases)

## Cosa cambia

| Area | Implementazione |
|---|---|
| VITO DESIGN SYSTEM | Token semantici condivisi tra applicazioni, desktop, icone e accesso |
| Scrivania | Wallpaper Prism originale, dock, Launchpad con applicazioni reali, centro rapido e temi Chiaro/Scuro/OLED |
| Finestre | Decorazioni Aether e controlli coerenti; preferenze personalizzate conservate |
| Accesso | Tema SDDM originale, selezione utente/sessione e autenticazione SDDM |
| Control | Dodici pagine native, navigazione rivista, stato reale del sistema e aggiornamenti integrati |
| File | Navigazione locale, griglia/lista, ordinamento, anteprime raster asincrone, creazione cartelle, copia file, spostamento, rinomina e cestino |
| Benvenuto | Introduzione al desktop e collegamenti alle impostazioni reali |
| Energia | Profili TLP, superfici opache in Ultra, monitoraggio limitato alle viste attive |
| Hardware | Inventario passivo dei dispositivi PCI e dei driver, modalità di sospensione e capacità effettivamente esposte |
| OTA | Firma e hash verificati, versioni coordinate, controllo del piano APT, cache limitata, modalità automatiche opzionali |
| Recupero | Ripristino offline dei sei pacchetti Aether precedenti e riconciliazione delle transazioni interrotte |

I programmi KDE e Debian mantengono le proprie identità e funzioni. File non
dichiara una copia ricorsiva nativa di cartelle o un protocollo SMB proprietario:
le operazioni avanzate aprono esplicitamente Dolphin. L'aspetto è originale
Aether; il sistema non è macOS e non esegue automaticamente software macOS/iOS.

## Dalla RC3 già installata

1. Aprire **Aether Control → Aggiornamenti**.
2. Premere **Controlla online** e attendere la conclusione del controllo APT.
3. Quando compare `1.0.0~rc4`, premere **Installa aggiornamenti** e autenticarsi.
4. Attendere l'esito finale. Chiudere e riaprire Control per usare il nuovo programma.
5. Salvare il lavoro e riavviare, oppure terminare e riaprire la sessione per
   caricare il nuovo desktop. Un kernel aggiornato da Debian richiede il riavvio.

Non occorrono PowerShell, WSL, riclonazione dei sorgenti o reinstallazione della
ISO per questo aggiornamento di un sistema su disco già iscritto al repository.
La sessione Live usa un ambiente temporaneo: gli aggiornamenti di sistema sono
disabilitati in Live e non aggiornano permanentemente il file ISO sulla chiavetta.

L'interfaccia Aggiornamenti distingue i pacchetti Aether e la manutenzione Debian.
Il primo salto dalla RC3 viene eseguito dal programma RC3: il recupero protetto
si applica alle transazioni successive effettuate dal nuovo client RC4.

## Preferenze e nuovo aspetto

La migrazione aggiorna solo pannelli riconosciuti come Aether e salva un backup
privato della configurazione coinvolta. I collegamenti personali del dock,
le preferenze esplicite del tema, lo sfondo personalizzato e i documenti vengono
preservati. Il tema Chiaro è il valore iniziale delle nuove installazioni.
Su una RC3 configurata in Scuro, scegliere **Aspetto → Chiaro** per adottarlo.
Una configurazione SDDM personalizzata non viene sostituita durante l'OTA.

Le trasparenze richiedono compositing compatibile. Le superfici opache rimangono
disponibili con **Ultra** o effetti disattivati. Non viene aggiunta un'animazione
di sfondo continua o un processo che esegue interrogazioni hardware a vuoto.

## Aggiornamenti automatici opzionali

La modalità iniziale è **Decido io**: nessuna automazione attiva. Nella pagina
Aggiornamenti si possono scegliere **Controlla**, **Scarica** oppure **Installa**
per abilitare controllo, download preventivo o installazione Aether.
L'installazione automatica richiede un sistema su disco, alimentazione adatta,
rete con connettività completa e non a consumo, almeno 15 minuti di inattività,
spazio libero e database pacchetti coerente. Il timer distribuisce i controlli
nel tempo, non sveglia il PC dalla sospensione e non impone riavvii.

Un recupero effettivo disattiva l'installazione automatica per evitare di
reinstallare immediatamente la stessa versione problematica. L'utente può
verificare l'esito e decidere quando riabilitarla.

## Che cosa protegge il recupero

Il client conserva i pacchetti firmati delle versioni precedente e nuova prima
di modificare il sistema. Se l'installazione fallisce, tenta il ritorno alla
versione precedente. Dopo un'interruzione, il servizio di riconciliazione verifica
lo stato reale di dpkg: conferma un aggiornamento già completato oppure recupera
la transazione incompleta. Il recupero automatico aspetta l'alimentazione
compatibile, ha un numero limitato di tentativi e non riavvia il computer.

Sono protetti `aether-release`, `aether-runtime`, `aether-desktop`, `aether-control`,
`aether-power` e `aether-update`. Non è un sistema A/B del disco, non ripristina
automaticamente il kernel, non annulla aggiornamenti Debian separati e non
riporta indietro i documenti dell'utente. Gli snapshot Btrfs e il backup dei
file restano strumenti distinti. Un repository senza i pacchetti precedenti
necessari non consente l'avvio di una transazione protetta.

## Consumi e compatibilità

La telemetria mostra i watt solo se il dispositivo espone una misura valida.
In una VM la batteria e i sensori possono essere assenti; non viene mostrato
uno zero artificiale. L'inventario dei driver aiuta a individuare dispositivi
non associati a un driver, ma non costituisce un test di Wi-Fi, Bluetooth,
audio, sospensione o ripresa. Questi richiedono il computer reale.

La distribuzione installa librerie di esecuzione utili alle funzioni presenti.
SDK e toolchain di sviluppo non vengono aggiunti al sistema dell'utente solo
per completezza: aumenterebbero download e spazio senza migliorare il desktop.
