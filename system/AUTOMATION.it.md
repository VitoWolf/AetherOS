# Aggiornamenti facoltativi e ripristino in Aether RC4

Aether può controllare, scaricare o installare automaticamente i propri
aggiornamenti firmati. La scelta iniziale è **Disattivati**. Apri **Aether
Control → Aggiornamenti** e scegli la modalità desiderata; la modifica richiede
l'autenticazione amministratore.

| Modalità | Operazione automatica |
| --- | --- |
| Disattivati | Nessun controllo Aether pianificato |
| Solo verifica | Verifica firma e indice, segnala la nuova versione |
| Scarica | Conserva i pacchetti nuovi e quelli necessari al ripristino; attende l'installazione richiesta dall'utente |
| Installa | Scarica e installa i sei componenti Aether quando tutte le condizioni sono soddisfatte |

I controlli sono previsti alle 09:00 e alle 19:00, con un ritardo casuale fino a
45 minuti e una finestra di raggruppamento di 15 minuti. Si applica l'ora locale
della macchina. Il timer non risveglia un computer sospeso. Richiede alimentazione
di rete, una connessione con accesso Internet confermato e non a consumo, almeno
15 minuti di inattività, spazio sufficiente e un database pacchetti integro.
Se una condizione non è verificabile, il controllo viene rinviato alla prossima
scadenza. La scelta resta modificabile in qualsiasi momento.

La modalità automatica riguarda **Aether**: release, runtime, desktop, Control,
Power e Update. Gli aggiornamenti generali Debian, kernel e firmware rimangono
un'operazione esplicita nella pagina Aggiornamenti. Se una nuova release Aether
richiede ulteriori librerie Debian, il programma richiede prima l'aggiornamento
manuale delle dipendenze; non allarga silenziosamente l'operazione automatica.

## Installazione protetta

La procedura verifica la firma del repository, il periodo di validità
dell'indice e i checksum dei pacchetti. Prima di installare conserva le sei
versioni precedenti, anch'esse verificate attraverso l'indice firmato. Se queste
non sono disponibili, l'installazione protetta si ferma prima di cambiare il
sistema.

Un'installazione fallita avvia il ripristino dei precedenti pacchetti Aether.
Un'interruzione del processo viene controllata al successivo avvio; se manca
l'alimentatore, il collegamento dell'alimentazione richiede nuovamente quel
controllo. Non viene eseguito un riavvio automatico. Il ripristino non sostituisce
la cartella personale e non è un ritorno completo a uno snapshot di tutti i
dischi: riguarda i componenti Aether della transazione conservata.

Dopo un ripristino, l'installazione automatica viene disattivata per evitare di
reinstallare subito la release appena annullata. Puoi riattivarla quando il
problema è risolto. Nella pagina Ripristino trovi l'ultima transazione disponibile
e il motivo di un'eventuale indisponibilità. Dopo un aggiornamento o ripristino
del desktop, termina e riapri la sessione quando hai salvato il lavoro.

Una macchina che non riesce più ad avviare il kernel o che ha problemi al disco
richiede ancora un supporto Live e la procedura di recovery del sistema. Gli
snapshot Btrfs e il ripristino dei pacchetti sono funzioni distinte.

## Interfacce per l'amministratore

```sh
aether-system automation --json
pkexec /usr/bin/aether-system set-automation check
pkexec /usr/bin/aether-system set-automation download
pkexec /usr/bin/aether-system set-automation install
pkexec /usr/bin/aether-system set-automation off
pkexec /usr/bin/aether-system upgrade-aether
pkexec /usr/bin/aether-system rollback-aether
```

L'apertura ordinaria di `aether-update` porta alla pagina nativa di Aether
Control. `aether-update --advanced` apre gli strumenti avanzati per repository,
canali e compatibilità.

Lo stato leggibile dall'interfaccia si trova in
`/var/lib/aether-system/automation.json`, `automation-last.json` e
`recovery/active.json`. Sono file di proprietà root: non occorre modificarli a
mano. Il log dettagliato del ripristino, leggibile dall'amministratore, è
`/var/lib/aether-system/recovery/recovery.log`. Il timer facoltativo si chiama
`aether-auto-update.timer`; non esiste un processo Python residente che controlla
continuamente il sistema.

Per informazioni hardware effettivamente osservate:

```sh
aether-power hardware --json
aether-diagnostics --output rapporto-hardware.json
```

Il report mostra driver associati, stato energetico esposto dal kernel e
funzioni che richiedono ancora un test sul computer fisico. Non modifica driver,
firmware, frequenze, ventole o parametri di sospensione.
