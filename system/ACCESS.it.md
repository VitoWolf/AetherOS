# Password e accessi in Aether RC5

## Il tuo PC personale

In **Aether Control → Privacy e sicurezza** scegli **Standard** oppure
**PC personale**. La prima attivazione di PC personale richiede la normale
autorizzazione dell'amministratore. La scelta resta salvata dopo la chiusura
dell'applicazione, dopo il riavvio e dopo gli aggiornamenti di Aether.

PC personale elimina le richieste di password per gli aggiornamenti e i
ripristini Aether, i profili energetici, l'installazione di pacchetti firmati
tramite PackageKit, le connessioni di rete e il montaggio/espulsione dei dischi.
Chi utilizza la tua sessione locale attiva può eseguire queste operazioni.

La scelta riguarda il tuo account amministratore, identificato sia dal nome
sia dal numero UID. Rimane necessaria l'appartenenza al gruppo `sudo`.
Le sessioni remote o inattive e gli altri utenti non ricevono questa
autorizzazione. I comandi arbitrari `sudo` e `pkexec`, la modifica di altri
account e l'installazione di pacchetti non attendibili mantengono le proprie
regole. Le password delle reti Wi-Fi e dei dischi cifrati restano le credenziali
dei rispettivi servizi.

Per tornare alle richieste di autenticazione seleziona **Standard**. Se hai
installato senza password, usa prima **Imposta password**: il sistema richiede
una password da 4 a 128 caratteri per evitare di lasciare l'account senza un
modo utilizzabile di amministrare il PC. La modalità Standard conserva la
breve memoria delle autorizzazioni di polkit; non equivale a ricordarle per
l'intera sessione.

## Durante l'installazione

Il programma di installazione presenta due scelte prima di Calamares:

| Scelta | Accesso al desktop | Operazioni amministrative | Password |
| --- | --- | --- | --- |
| Con password | Login normale; autologin facoltativo nella pagina Utenti | Modalità Standard | Da 4 a 128 caratteri |
| Senza password · PC personale | Autologin; login e sblocco locali senza password | Modalità PC personale | Nessuna da inventare o ricordare |

Nel secondo percorso i campi password sono disabilitati e il login automatico
è attivo. Il programma verifica queste condizioni prima di modificare le
partizioni. Solo i servizi locali SDDM e KDE ricevono una regola per l'esatto
nome e UID scelti. La password dell'account resta bloccata per l'autenticazione
ordinaria: non viene creato un accesso SSH con password vuota. La configurazione
condivisa PAM, SSH e sudo resta quella di Debian.

Puoi aggiungere una password da **Aether Control → Privacy e sicurezza**.
Questo rimuove le eccezioni locali per quell'account. Il login automatico e
la modalità PC personale conservano la tua scelta precedente; impostare una
password non cambia in silenzio le altre preferenze.

## Sessione Live

La sessione Live si apre automaticamente e mostra **Installa Aether OS** sulla
Scrivania nella lingua scelta. Non serve conoscere la precedente password
`live`. Il collegamento avvia il programma solo dopo il tuo clic: non sceglie
un disco e non comincia a installare automaticamente.

Queste impostazioni sono create dal gancio di avvio Live nella sua area
temporanea. L'installazione estrae l'immagine originale, crea l'account scelto
e rimuove programma, icona e autorizzazione dell'installer dal sistema finale.
La modalità senza password del sistema installato viene applicata soltanto
se l'hai selezionata esplicitamente.

## Implementazione e manutenzione

La preferenza è in `/var/lib/aether-system/access/UID.json`; la corrispondente
regola amministrativa è in `/etc/polkit-1/rules.d/40-aether-personal-UID.rules`.
Sono file di proprietà root e non contengono password. Il pacchetto non li
include come impostazioni predefinite e i suoi script di aggiornamento non
li sovrascrivono. La regola verifica nuovamente il nome/UID tramite il comando
fisso `/usr/bin/id`: non dipende da un nuovo servizio in background o da un
eseguibile che scomparirebbe tornando a RC4.

La modifica della password passa su stdin al servizio autorizzato e poi a
`chpasswd` con YESCRYPT. Il valore non compare negli argomenti del processo,
nei file di configurazione di Aether, nell'output o nei log applicativi.

Riferimenti primari usati per le API e i limiti della configurazione:

- [Calamares 3.3.14: configurazione degli utenti](https://github.com/calamares/calamares/blob/v3.3.14/src/modules/users/users.conf)
- [Calamares 3.3.14: validazione della lunghezza](https://github.com/calamares/calamares/blob/v3.3.14/src/modules/users/CheckPWQuality.cpp)
- [Qt: proprietà QObject nei fogli di stile](https://doc.qt.io/qt-6/stylesheet-syntax.html#setting-qobject-properties)
- [polkit: sessioni, regole e durata delle autorizzazioni](https://freedesktop.org/software/polkit/docs/latest/polkit.8.html)
- [pkexec: ambiente e identità del chiamante](https://freedesktop.org/software/polkit/docs/latest/pkexec.1.html)
- [Debian 13: chpasswd e YESCRYPT](https://manpages.debian.org/trixie/passwd/chpasswd.8.en.html)
- [SDDM: configurazione PAM Debian](https://github.com/sddm/sddm/blob/v0.21.0/services/debian.sddm.pam)
- [Debian 13: pam_succeed_if](https://manpages.debian.org/trixie/libpam-runtime/pam_succeed_if.8.en.html)
