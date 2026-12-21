# AetherOS 1.0.0-rc.7 — aggiornamento OTA della scrivania

**Stato:** **OTA RC7 pubblicato e verificato il 21 dicembre 2026**. Il repository Preview firmato offre i sei pacchetti `1.0.0~rc7`. La ISO scaricabile separatamente rimane la RC6 finché una ISO RC7 non supera propri test di installazione.

## Aggiornamento dalla RC6

Usare **Aether Control → Aggiornamenti → Controlla online**, quindi installare il gruppo coordinato dei sei pacchetti Aether quando è offerto dal repository Preview firmato. Non è necessario reinstallare la ISO né formattare il disco. Salvare i documenti aperti, completare l'aggiornamento e uscire/rientrare nella sessione Plasma per caricare le nuove componenti.

L'aggiornamento della scrivania riconosce i pannelli Aether della RC6 come schema 6 e li migra a **schema 7**. Prima di alterare i pannelli crea un backup privato della configurazione; non azzera i collegamenti del Dock, lo sfondo o la selezione di un layout personale.

## Cosa cambia a schermo

- Nel layout **Aether Mac**, la barra superiore mostra l'applicazione attiva senza un riquadro colorato; il Dock ha un materiale arrotondato, icone Aether e ingrandimento visibile quando il puntatore le attraversa.
- **Aether Windows** usa una barra inferiore distinta e mantiene la possibilità di tornare al layout Mac.
- Il **Centro di controllo** presenta controlli nativi per rete, Bluetooth, audio, luminosità, schermo, media e Stage. Stato e disponibilità dipendono dai dispositivi e dai servizi reali, non sono simulati.
- **Aether Stage** gestisce gruppi di finestre reali, selezione, unione, visibilità laterale e ripristino degli stati. Non copia il codice proprietario di macOS.
- **Aether Control** ha una barra laterale aggiornata e conserva le pagine di aggiornamento, sicurezza, ripristino e aspetto.

## Sicurezza e compatibilità

La modalità facoltativa **Computer personale** è un'impostazione di sicurezza già esistente: non viene attivata automaticamente dall'OTA. Il rollback è gestito dagli strumenti Aether; conserva i file personali, ma non equivale al ripristino completo del disco o di modifiche Debian esterne.

I test automatici RC7 usano Plasma/Qt su X11 isolato e una macchina virtuale QEMU per l'upgrade protetto. L'uso di una GPU fisica, la sospensione e le prestazioni su VMware o mini PC non sono dichiarati verificati senza prove hardware.

Le animazioni di decorazione Breeze possono rimanere limitate dalla mitigazione di stabilità esistente; l'ingrandimento del Dock è invece una breve animazione QML indipendente, verificata con screenshot reali.

## Disponibilità

Il gate del bundle esatto, la firma ufficiale, il deploy GitHub Pages e la verifica online sono passati nel [run 50755011989](https://github.com/VitoWolf/AetherOS/actions/runs/50755011989), tentativo 2. Il risultato pubblico è: `PUBLIC OTA PASS: signed InRelease, index, and six exact package downloads verified.` Non è stata pubblicata una nuova ISO RC7.

Dettagli e limiti: [qualificazione RC7](releases/RC7-QUALIFICATION.it.md).
