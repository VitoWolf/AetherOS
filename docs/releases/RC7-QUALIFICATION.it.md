# AetherOS RC7 — qualificazione OTA (21 dicembre 2026)

 > Stato: **candidato qualificato per la promozione OTA, non ancora pubblicato**. RC6 rimane la release pubblica finché non termina il collaudo esatto di questa build, non viene registrato il manifesto e non passa la firma ufficiale.

## Artefatto sorgente immutabile

- Sorgente dei sei pacchetti: `33fa6f4d03116b33204192182daac50f2b8febde`.
- Compilazione nativa, pacchetti, aggiornamento e suite: [run 50753547020](https://github.com/VitoWolf/AetherOS/actions/runs/50753547020), **success**.
- Artefatto `aether-upgrade-packages`, ID `17417995969`, ZIP SHA-256 `be67700971ea596182de324072f5978708180dced8efaf97906bb0fdcd31293b`.
- Sei pacchetti `1.0.0~rc7` con `SHA256SUMS` e `PACKAGE-VALIDATION.json`; il contenuto `aether-desktop` include `rc7-layout.js`, il migratore RC7 e il Dock con le icone riconoscibili.

## Collaudo grafico

- Plasma 6.3 / Qt 6.8 su Debian 13 in sessione X11 isolata: [run 50753464543](https://github.com/VitoWolf/AetherOS/actions/runs/50753464543), **success**.
- Evidenza `rc7-live-plasma-evidence`, ID `17416219932`, ZIP SHA-256 `01107977a9161cd89724bd65c7e9d9cccffcbc884be9dc5e7fa56e626267444d`.
- PASS: migrazione e idempotenza, disposizione Mac/Windows, Dock reattivo al puntatore, Centro di controllo senza moduli QML mancanti, selezione/riunione gruppi Stage, rail laterale e recupero finestre.
- Limitazioni: la QA in Xvfb non misura GPU fisica, Bluetooth, audio, luminosità hardware e prestazioni su VMware. La verifica della migrazione grafica esegue lo script JS reale tramite D-Bus; la protezione di esecuzione come utente non root resta intatta e coperta dai test Python.

## Aggiornamento protetto da RC6

- Prima prova esatta RC6 → RC7: [run 50752784271](https://github.com/VitoWolf/AetherOS/actions/runs/50752784271), **success**, ma riferita ai pacchetti precedenti all'ultima correzione delle icone.
- **Qualificazione finale della build con icone corrette:** [run 50753942547](https://github.com/VitoWolf/AetherOS/actions/runs/50753942547), **success**. Artefatto `rc7-ota-vm-evidence`, ID `17417863054`, ZIP SHA-256 `bd59c10f74b6350f855ae62996f1f0994d4e6f639df9e10ca09b2c3c23e672f9`.
- Log seriale finale scaricato e ispezionato: `AETHER_QA_BASELINE_PASS`, `AETHER_QA_UPGRADE_PASS`, `AETHER_QA_ROLLBACK_PASS`, `AETHER_QA_AUTOMATIC_RECOVERY_PASS` e `AETHER_QA_FINAL_PASS`. Il manifesto della VM identifica esattamente il bundle RC7 `17417995969` e il commit `33fa6f4d03116b33204192182daac50f2b8febde`.
- Il test usa una ISO RC6 autenticata, un filesystem installato isolato, APT protetto, rollback, recupero dopo guasto e confronto SHA dei file personali. Non equivale a una nuova prova di installazione Calamares.

## Vincoli di pubblicazione

1. Il run VM finale sopra deve terminare con successo e produrre l'archivio di evidenze.
2. Il manifesto `docs/releases/rc7-packages.json` deve fissare SHA, dimensioni, ID e run del bundle esatto, oltre all'hash del presente rapporto aggiornato.
3. Il gate `promote_packages_rc7.py` deve promuovere **solo** quei byte, senza ricompilarli, e rifiutare ogni manifesto assente o diverso.
4. La firma nell'ambiente protetto `aether-preview-signing`, il deploy e la verifica pubblica `ota-online-check.py` devono concludersi positivamente prima di dichiarare disponibile RC7.
5. Il percorso ISO rimane disabilitato senza una propria nuova qualificazione BIOS/UEFI, installer e checksum.

**Nessun aggiornamento della release pubblica RC6 viene effettuato da questo rapporto.**
