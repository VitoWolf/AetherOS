# Aether OS RC5 — stato di qualificazione

**15 dicembre 2026 — candidato non ancora autorizzato alla pubblicazione.**

## Artefatti originali

- Sorgente: `020c56832cbd4c940c16b7de2b8e03ec893e1969`.
- [Build ISO](https://github.com/VitoWolf/AetherOS/actions/runs/49603735594): PASS; artefatto 16911103716, ZIP 1619151006 byte, SHA256 `dbda78cc00b75c7d5420390856872d51b71ddc3a826bae0ede873852e0922f1a`.
- ISO: 1619077120 byte, SHA256 `519c3cbb3fe26ae763cbfb805e26548481b4f0be79b1fa34618322218a4efc49`.
- [Build OTA](https://github.com/VitoWolf/AetherOS/actions/runs/49603735551): PASS; artefatto 16910611793, ZIP SHA256 `42c0fa732d14279573d9aba606f54c1e799bb5bec05cc82aa4d3b9cd886b14fc`. Sei pacchetti RC5 verificati.
- 318 test automatici passati, quattro ulteriori verifiche locali di attivazione D-Bus su fixture isolate. Non equivalgono a una qualifica end-to-end.
- [Trasporto immutabile in sette parti](https://github.com/VitoWolf/AetherOS/actions/runs/49610687694): PASS. Tutti gli ZIP delle parti, gli hash delle parti e la ISO ricomposta sono stati verificati anche localmente; i sidecar originali sono preservati.

## Esito delle VM

[Primo collaudo esatto BIOS/UEFI](https://github.com/VitoWolf/AetherOS/actions/runs/49610548062): **FAIL** complessivo. Entrambi i guest hanno raggiunto il kernel, la sessione Live, il processo Plasma, NetworkManager, SDDM e D-Bus attivi, dpkg audit vuoto, launcher File e le sei componenti RC5. I comandi di stato energia e manutenzione hanno restituito codice 0. La prima lettura del servizio aether-power ha riportato inactive. Il framebuffer finale non documenta un desktop completamente renderizzato. Non si attribuisce un PASS complessivo all'avvio o al servizio.

La ISO contiene aether-power.service e tlp.service, entrambi collegati in multi-user.target.wants, e /usr/sbin/tlp. La lettura dello smoke viene effettuata prima della sua attesa del processo Plasma. Questo non prova che il servizio si attivi dopo l'attesa.

[Secondo collaudo](https://github.com/VitoWolf/AetherOS/actions/runs/49613221729): avviato con gli stessi identici artefatti. Raccoglie uno stato indipendente a boot avanzato, tramite il login Live e interrogazioni systemctl in sola lettura. Non esegue restart o enable dei servizi. **PASS BIOS e UEFI**, entrambi i job conclusi con successo. Aether Power e TLP sono `active/exited`, con `Result=success` e `ExecMainStatus=0`; `graphical.target` è attivo. La seconda misurazione non ha riavviato i servizi. Non equivale ancora alla qualifica dell'installazione.

Una VM locale separata UEFI da 3072 MiB è stata avviata dalla ISO originale con disco virtuale vuoto; il processo QEMU è stato terminato dal limite di memoria del contenitore. Nessuna installazione completata in quella VM.

## Verifica OTA aggiuntiva

[Collaudo protetto RC4 → RC5](https://github.com/VitoWolf/AetherOS/actions/runs/49618145443): avviato. Usa l'immagine RC4 pubblicata e i dodici DEB originali, un disco di prova costruito dal filesystem RC4 (non un'installazione Calamares), una firma effimera e QEMU con rete disattivata. Verifica upgrade, rollback manuale, recupero dopo unpack reale e conservazione dei file personali di prova. Nessun esito anticipato.

## Gate aperti

Installazione completa della ISO corretta e boot senza supporto Live; scelta account, desktop renderizzato e servizi automatici; aggiornamento protetto RC4 -> RC5 con gli esatti sei pacchetti e rollback; verifica di pubblicazione firmata. I precedenti test end-to-end del candidato preliminare non vengono trasferiti automaticamente ai byte corretti. Restano separati i test fisici di periferiche, sospensione e consumi.

Nessun manifesto di qualificazione positivo è stato creato, nessun ramo pubblico è stato promosso. RC4 rimane il rilascio ufficiale. I nuovi commit modificano soltanto i workflow QA, non il prodotto compilato.
