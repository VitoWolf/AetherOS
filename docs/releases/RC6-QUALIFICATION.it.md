# AetherOS RC6 — qualificazione verificata (17 dicembre 2026)

> Stato: **candidato validato in CI, NON pubblicato**. La RC5 rimane la release ufficiale.

## Artefatto ISO immutabile

- Sorgente: `d26cdfcd0637228188f3748b2721c510d6dc4b93`.
- Compilazione ISO: run [50056252111](https://github.com/VitoWolf/AetherOS/actions/runs/50056252111), **success**.
- Artefatto: `Aether-OS-1.0.0-rc.6-amd64`, ID `17118392876`.
- Pacchetti e test CI: run [50056252146](https://github.com/VitoWolf/AetherOS/actions/runs/50056252146), **success**.

## Verifiche su macchine virtuali

- Avvio della ISO esatta in BIOS e UEFI: run [50058099368](https://github.com/VitoWolf/AetherOS/actions/runs/50058099368), **success**.
- Installazione reale tramite Calamares, successivo boot UEFI indipendente, verifica offline Btrfs, pacchetti e prove GUI: run [50076526485](https://github.com/VitoWolf/AetherOS/actions/runs/50076526485), **success**.
- Evidenza di installazione: artifact `rc6-real-install-evidence`, ID `17130588051`, SHA256 ZIP `d8e6d9e776186cb21f1340cc27a3b5d34360023adecc11bc526151495a49d321`.
- Checkpoint disco installato: artifact `rc6-installed-disk-checkpoint`, ID `17131128042`, SHA256 ZIP `b75ad9e1e33641224c592b3379ba1d981deb245a05fb76538d13bb9f3dec7be3`.

## Blocchi alla pubblicazione

1. Revisione visiva esplicita di dock, pannello superiore, QuickCenter, Stage Manager e layout Windows/macOS con schermate della build candidata.
2. Gate di promozione RC6 che verifichi esattamente hash, run e artefatti sopra riportati senza riusare i pin RC5.
3. Preparazione pacchetti RC6, firma con chiave ufficiale tramite ambiente GitHub protetto, verifica online dell'archivio OTA e pubblicazione ISO RC6.
4. Aggiornamento sito ufficiale dopo verifica della release effettivamente pubblicata.

**Vincolo di sicurezza:** non cambiare `main`, `release/preview`, il canale OTA o la release ufficiale finché i gate RC6 e la firma non hanno risultato positivo. Nessuna prova del workflow RC5 equivale automaticamente alla qualificazione della firma o del rilascio RC6.
