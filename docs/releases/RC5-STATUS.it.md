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

[Secondo collaudo](https://github.com/VitoWolf/AetherOS/actions/runs/49613221729): avviato con gli stessi identici artefatti. Raccoglie uno stato indipendente a boot avanzato, tramite il login Live e interrogazioni systemctl in sola lettura. Non esegue restart o enable dei servizi. **PASS dei servizi BIOS e UEFI**, entrambi i job conclusi con successo, ma le immagini del framebuffer sono nere: il risultato grafico è negativo. Aether Power e TLP sono `active/exited`, con `Result=success` e `ExecMainStatus=0`; `graphical.target` è attivo. La seconda misurazione non ha riavviato i servizi. Non equivale ancora alla qualifica dell'installazione.

Una VM locale separata UEFI da 3072 MiB è stata avviata dalla ISO originale con disco virtuale vuoto; il processo QEMU è stato terminato dal limite di memoria del contenitore. Nessuna installazione completata in quella VM.

## Verifica OTA aggiuntiva

[Collaudo protetto RC4 → RC5](https://github.com/VitoWolf/AetherOS/actions/runs/49618145443): avviato. Usa l'immagine RC4 pubblicata e i dodici DEB originali, un disco di prova costruito dal filesystem RC4 (non un'installazione Calamares), una firma effimera e QEMU con rete disattivata. Verifica upgrade, rollback manuale, recupero dopo unpack reale e conservazione dei file personali di prova. Nessun esito anticipato.

## Correzione del compositore e nuovo candidato

Il difetto dello schermo nero è stato riprodotto nella VM UEFI: KWin riportava il blur caricato nonostante blurEnabled=false e segnalava un errore framebuffer offscreen. Lo scaricamento esplicito dell'effetto attraverso D-Bus ha fatto apparire il desktop, senza riavviare la sessione. Questo è un intervento diagnostico, non un PASS automatico del prodotto.

Il commit [80a7deda](https://github.com/VitoWolf/AetherOS/commit/80a7deda4f8e6979606f7edeb7b0cb1f4214475f) introduce riconciliazione verificata dell'effetto KWin, fallback opaco finché il renderer non è identificato, impostazioni sicure al primo avvio e cinque test di regressione. Il profilo hardware mantiene il blur se supportato.

- [Nuovi pacchetti](https://github.com/VitoWolf/AetherOS/actions/runs/49620096862): PASS, artefatto 16917554480, ZIP SHA256 `1ce7e407e1f8898a3256d9fa57e017f2a93b086763afe494e7b80805c6901e47`.
- [Nuova ISO](https://github.com/VitoWolf/AetherOS/actions/runs/49620096851): PASS build, artefatto 16918044758, ZIP SHA256 `59640d4e214eb5e6a9ff3c11b447fc145d67846f9aa703b1df6eaeec3ca4f173`.
- [Nuovo collaudo OTA](https://github.com/VitoWolf/AetherOS/actions/runs/49621402991): esecuzione avviata con i pacchetti del commit corretto, senza anticipare il risultato.
- Il workflow boot ora richiede anche il renderer software, la verifica D-Bus del blur disattivato e un framebuffer reale non nero.
- Installazione grafica locale avviata dalla ISO precedente dopo la correzione diagnostica. Confermati scelta accesso senza password, disco virtuale UEFI da 24 GB, conferma e avvio della copia. Questo non qualifica automaticamente la nuova ISO.

## Ultimo candidato — correzione inizializzazione desktop e fixture OTA

- Sorgente prodotto: `7ac18296127e89e95f8d9cc6fe2e32b73cdea623`.
- [Pacchetti CI](https://github.com/VitoWolf/AetherOS/actions/runs/49626368332): PASS, artifact 16920604370, SHA256 ZIP `d67261afe7ed4561c0ccab46cf44ec97ad92214f11fe2c3730cdf4cbec5268a9`.
- [ISO CI](https://github.com/VitoWolf/AetherOS/actions/runs/49626368403): PASS build, artifact 16920812969, SHA256 ZIP `eb663e049d14460612529366124fe8d2db4329e7568d056ba8729dd948d7ad41`.
- Suite pacchetti: 326 test riusciti (7 native, 165 sistema, 62 desktop, 26 updater, 43 installer, 23 build).
- Il test OTA 49618145443 si è fermato prima dell'upgrade durante la reinstallazione baseline RC4: APT 3 ha restituito `Internal Error, Pathname to install is not absolute`. La fixture ora usa dpkg per la sola reinstallazione dei sei archivi RC4 già autenticati, verifica le dipendenze con apt-get check e conserva l'uso del motore APT protetto effettivo per upgrade e rollback. Arresto della VM anche in caso di errore per evitare un timeout artificiale.
- [Nuovo collaudo OTA](https://github.com/VitoWolf/AetherOS/actions/runs/49628134069): avviato sui pacchetti esatti dell'ultimo candidato.
- I test grafici 49625622118 sul candidato precedente hanno documentato timeout della migrazione e crash di plasmashell (exit 255); non soltanto un display nero. Il nuovo candidato riconcilia gli effetti prima delle operazioni grafiche, ordina i servizi e amplia i timeout finiti. [Nuovo collaudo grafico](https://github.com/VitoWolf/AetherOS/actions/runs/49628188409): avviato sull'ultima ISO, con verifiche di sessione, migrazione, assenza di restart di Plasma e framebuffer.
- Installazione grafica del candidato precedente: raggiunta la schermata finale di Calamares dopo intervento diagnostico sul compositor; non costituisce qualifica della nuova ISO.

Nessun risultato dei nuovi collaudi viene anticipato. La RC4 resta ufficiale.

## OTA protetto riuscito e nuovo percorso grafico di compatibilità

Il [collaudo OTA 49628134069](https://github.com/VitoWolf/AetherOS/actions/runs/49628134069) è concluso con successo sui sei DEB del sorgente `7ac18296127e89e95f8d9cc6fe2e32b73cdea623`. Le evidenze riportano BASELINE, UPGRADE, ROLLBACK, AUTOMATIC_RECOVERY e FINAL tutti PASS. Il recupero automatico dopo un errore iniettato dopo il vero unpack dpkg è verificato; i file personali e le preferenze di prova sono conservati. Artifact 16921058767, ZIP 34860 byte, SHA256 `10ceb79b515a223db66943f2332b5d3e4ab902dc4d673039695c99fc690c839a`. La fixture usa un disco ext4 ricostruito dal filesystem RC4 autentico, non un'installazione Calamares, e un repository locale firmato con una chiave effimera. Non certifica il trasporto pubblico HTTPS né il recupero dell'intero disco.

I [test grafici 49628188409](https://github.com/VitoWolf/AetherOS/actions/runs/49628188409) sullo stesso sorgente sono falliti: l'inizializzazione e la migrazione risultano riuscite e il desktop viene renderizzato, poi Plasma termina con crash. I log riportano errori DRM/EGL e fallback software. Aumentare ulteriormente i timeout non costituisce una correzione della causa.

Il commit [18134fcf](https://github.com/VitoWolf/AetherOS/commit/18134fcf617e2b75b227a963cf3e9bef75b3bb54) introduce una scelta anticipata del percorso grafico: Wayland quando è presente un render device DRM con driver non virtuale, X11 con composizione disattivata e materiali opachi negli altri casi. Il menu consente di forzare Wayland; la scelta X11 viene propagata alle nuove installazioni, senza modificare la politica di autenticazione. I sistemi esistenti non vengono forzati a cambiare sessione. Le funzionalità grafiche che richiedono compositing possono essere limitate nella modalità X11 di compatibilità. La politica è conservativa, non un benchmark di accelerazione hardware.

- [Build pacchetti 49630247092](https://github.com/VitoWolf/AetherOS/actions/runs/49630247092): PASS, 331 test automatici (7 native, 165 sistema, 62 desktop, 26 updater, 48 installer, 23 build), artifact 16923280702, SHA256 ZIP `c3a681574db1502a43d04442a36277d350efb9ee850c402a4b2e797df817373a`.
- [Build ISO 49630247212](https://github.com/VitoWolf/AetherOS/actions/runs/49630247212): avviata.
- [Collaudo grafico 49630425113](https://github.com/VitoWolf/AetherOS/actions/runs/49630425113): avviato; verifica i byte CI e una sessione X11 reale senza compositing, con framebuffer visibile continuativamente per almeno 60 secondi e nessun riavvio di Plasma.
- [Collaudo OTA 49630786077](https://github.com/VitoWolf/AetherOS/actions/runs/49630786077): avviato sui nuovi pacchetti esatti; non si trasferisce automaticamente il PASS precedente a un nuovo artifact.

L'immagine nuova richiede anche il collaudo di installazione e boot dal disco. Nessun manifesto di promozione positivo è stato creato. RC4 rimane il rilascio pubblico.

## Rilevamento grafico corretto — ultimo candidato

Il collaudo OTA [49630786077](https://github.com/VitoWolf/AetherOS/actions/runs/49630786077) è terminato con successo per il candidato 18134fcf. I due collaudi grafici 49630425113 sono invece falliti perché il guest ha ancora avviato Wayland. Il report energetico del guest identifica card0 con driver `virtio-pci`, non escluso dalla precedente lista di driver virtuali. Questo rende non affidabile l'euristica precedente.

Il commit [0a7af7a2](https://github.com/VitoWolf/AetherOS/commit/0a7af7a2f6f2b4788e277a6f595d890051dcfd49) seleziona Wayland solo per driver grafici noti con render node presente e collegamento valido; driver di trasporto, sconosciuti e link non validi ricadono in X11. Aggiunti test espliciti per virtio-pci e gli altri driver virtuali, nonché per i driver fisici riconosciuti. Rimangono gli override espliciti del menu. È un criterio conservativo, non una certificazione dell'accelerazione fisica.

- [Build pacchetti](https://github.com/VitoWolf/AetherOS/actions/runs/49633231455).
- [Build ISO](https://github.com/VitoWolf/AetherOS/actions/runs/49633231517).
- [Verifica grafica](https://github.com/VitoWolf/AetherOS/actions/runs/49633341544): registra il marker della scelta pre-SDDM e i driver sysfs, e richiede X11 effettivo e framebuffer stabile.
- [Verifica OTA](https://github.com/VitoWolf/AetherOS/actions/runs/49633378317): sui nuovi artefatti, senza modifiche al motore OTA.

Esito dei nuovi collaudi non ancora stabilito; nessuna promozione pubblica. RC4 rimane ufficiale.

## Ultimo candidato — Qt Quick software in modalità compatibilità

Il test 49633341544 ha effettivamente selezionato `plasmax11.desktop`, driver `virtio-pci`, processo kwin_x11 e compositing disattivato. La risposta di KWin all'interrogazione dell'effetto blur non disponibile ha contaminato la riga seriale, causando il timeout. La decodifica della risposta originale e la schermata UEFI finale mostrano però che Plasma ha subito un crash anche in X11. Non è stato attribuito un falso PASS al timeout.

Il sorgente [57da8970](https://github.com/VitoWolf/AetherOS/commit/57da8970fe4c7ae94e6af0db5092b62f7053e086) applica `QT_QUICK_BACKEND=software` e `QSG_RENDER_LOOP=basic` mediante drop-in del solo servizio plasmashell nelle installazioni di compatibilità; non modifica globalmente il rendering delle applicazioni o le nuove installazioni Wayland. È una correzione candidata, non ancora un esito grafico verificato.

- Build pacchetti [49639483190](https://github.com/VitoWolf/AetherOS/actions/runs/49639483190): PASS, 334 test (7 native, 165 sistema, 62 desktop, 26 updater, 51 installer, 23 build), artifact 16925954718, ZIP SHA256 `dcf53d07daf115bb80e1a9cc8a79b222ac8b316dbd1067ea9325211df3d80756`.
- Build ISO [49639483378](https://github.com/VitoWolf/AetherOS/actions/runs/49639483378): PASS, artifact 16928116331, ZIP SHA256 `e7b1521b41e54fc17b6446879e371b1701b01dcabec8eb8b17ea4701c000cf49`.
- OTA [49639953481](https://github.com/VitoWolf/AetherOS/actions/runs/49639953481): PASS.
- Boot BIOS/UEFI [49639700307](https://github.com/VitoWolf/AetherOS/actions/runs/49639700307): verifica backend software nel processo effettivo, sessione X11, stabilità dei frame e assenza di crash.
- Installer [49641212351](https://github.com/VitoWolf/AetherOS/actions/runs/49641212351): nuova prova automatizzata della UI Calamares, disco QCOW2 vuoto, avvio senza ISO, prova di sessione utente e verifica offline del filesystem. Non si presume il risultato.
- Prova locale del candidato precedente: desktop installato su QCOW2 avviato senza ISO (QMP query-block: lettore CD senza medium). La schermata del desktop riattivato è visibile; non qualifica i byte del candidato corrente.

La promozione rimane subordinata ai tre collaudi reali del candidato esatto. L'eventuale promozione usa i controlli di firma e pubblicazione già presenti, senza ricompilare i byte pubblicati. RC4 rimane ufficiale fino alla pubblicazione.

## Gate aperti

Installazione completa della ISO corretta e boot senza supporto Live; scelta account, desktop renderizzato e servizi automatici; aggiornamento protetto RC4 -> RC5 con gli esatti sei pacchetti e rollback; verifica di pubblicazione firmata. I precedenti test end-to-end del candidato preliminare non vengono trasferiti automaticamente ai byte corretti. Restano separati i test fisici di periferiche, sospensione e consumi.

Nessun manifesto di qualificazione positivo è stato creato, nessun ramo pubblico è stato promosso. RC4 rimane il rilascio ufficiale. Il nuovo commit modifica il prodotto, perciò la qualificazione precedente non può essere trasferita automaticamente ai nuovi artefatti.
