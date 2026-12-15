# Aether OS 1.0.0-rc.1 — note di rilascio

**14 dicembre 2026 · PC x86-64 · Debian 13 · Plasma 6 / Wayland**

Questa versione è un **rilascio candidato per il collaudo**. Comprende un
sistema Live, il desktop Aether, il centro di controllo nativo e l'installer
grafico. La candidata corrente integra le correzioni delle animazioni KDE,
dell'inibitore dell'installer e della collisione nel cleanup Live. Sono
passati audit, ricomposizione, avvio Live UEFI e BIOS e acquisizione reale del lock
dell'installer. **L'installazione UEFI offline è conclusa con successo, dopo
tutte le 38 operazioni**, e il lock dell'installer è stato rilasciato.
Il sistema installato si è avviato **senza ISO** e ha superato login,
desktop, apertura di Aether Control, quattro verifiche funzionali e backup
dall'interfaccia. La prova S3 è **parziale**: kernel e servizi riprendono,
ma lo schermo della VM resta inattivo/nero con timeout virtio_gpu, anche dopo
lo sblocco. L'installazione BIOS e il comportamento sull'hardware fisico
non sono qualificati.

L'immagine candidata corrente misura **1.610.119.168 byte**
e ha SHA-256:

```text
7b31e200f346ab47f052d0354ac5e14c0539176bd6b07ae2b4478344c0311aa1
```

Gli esiti sotto vengono aggiornati dopo la verifica di questa immagine esatta.

## Cosa comprende

- **Desktop Aether:** barra superiore, dock flottante, controlli delle finestre
  a sinistra, sfondo originale statico, temi chiaro/scuro/OLED e accento ricavato
  dallo sfondo. Il vetro usa superfici originali e sfocatura KWin.
- **Ricerca e navigazione:** KRunner, panoramica delle finestre, quattro desktop
  virtuali, notifiche e schermata di blocco KDE. Le gesture richiedono un
  trackpad e un driver compatibili.
- **Aether Island:** copertina, titolo e controlli dei lettori MPRIS, aggiornati
  tramite eventi. Non contiene un'animazione continua o una forma d'onda finta.
- **Aether Control:** applicazione C++/Qt 6/QML con dieci sezioni per sistema,
  rete/audio/schermo, energia, processi, archiviazione, aggiornamenti,
  applicazioni, aspetto, sicurezza e informazioni.
- **Energia:** quattro profili basati sulle capacità esposte dall'hardware,
  integrazione TLP, letture reali della batteria e diagnostica su richiesta.
  I campioni del monitor si fermano quando la pagina o la finestra non è attiva.
- **Archiviazione e manutenzione:** file e NAS/SMB, backup datati delle cartelle
  con `rsync`, snapshot in sola lettura sui sistemi Btrfs compatibili e
  aggiornamenti manuali dei pacchetti Debian tramite APT.
- **Installazione:** Calamares con branding Aether e pacchetti del bootloader
  disponibili sul supporto tramite repository locale firmato. Le operazioni
  sui dischi restano subordinate alle scelte e alla conferma nell'installer.

Le applicazioni integrate comprendono Firefox ESR, Dolphin, Konsole, Kate,
Gwenview, Okular, Ark, Elisa, Discover, KDE System Monitor e KDE Connect.
Conservano i propri nomi, le proprie licenze e il relativo ciclo di sviluppo.
KDE Connect è incluso. La sua voce di avvio automatico è disabilitata, ma
la tray può attivare il servizio durante il primo caricamento della sessione.

## Correzioni e scelte di questa candidata

L'avvio del componente energetico rispetta l'ordine del servizio TLP fornito
da Debian. La sfocatura segue il profilo selezionato e la scelta esplicita di
disattivare gli effetti rimane rispettata.

**Il fattore globale delle animazioni KDE è inizialmente zero in tutti i
profili.** Questa mitigazione evita il percorso dell'ombra animata Breeze
coinvolto nel crash KWin osservato durante la conferma dell'installazione
sulla precedente immagine. Non è un'opzione specifica della sola decorazione:
azzera le durate governate da `AnimationDurationFactor`. Mantiene invariati
trasparenza, tavolozze e livelli di sfocatura. La precedente ISO
`599358c9…45a3e7`, in Efficienza con blur attivo, ha superato la conferma e
completato la copia senza quel crash; l'installazione è poi fallita nel
cleanup per un difetto distinto.

**L'installer richiede un inibitore logind** per tutta la durata di
`pkexec /usr/bin/calamares`, tramite
`systemd-inhibit --what=idle:sleep:shutdown --mode=block`. La copia osservata
sulla precedente immagine non aveva questo blocco. Se l'acquisizione fallisce,
il launcher non avvia l'installer; mantiene inoltre il cleanup dell'accesso
X11 temporaneo. I tre esiti del launcher sono verificati con fixture e il
lock reale `shutdown:sleep:idle`, modalità `block`, è stato osservato nel
guest della candidata corrente; dopo l'uscita di Calamares il lock risultava
rilasciato e l'unità terminata con successo.

**Il cleanup Live rispetta la diversion Debian del launcher Calamares.**
Nella prova precedente l'operazione 31/38 falliva perché il file Aether da
67 byte occupava il percorso che `dpkg-divert` doveva ripristinare. La
configurazione corretta lascia quel percorso libero e migra soltanto il
vecchio contenuto Aether esatto dopo averne verificato la diversion. Il retry
reale della rimozione sul target è passato, con `dpkg --audit` codice 0 e
output vuoto. La candidata corrente ha poi completato tutte le 38 operazioni,
compreso il cleanup, in un nuovo run senza riparazioni manuali del target.

PowerDevil viene avviato con il monitoraggio DDC/CI disabilitato per evitare
quelle riattivazioni periodiche. **La regolazione hardware della luminosità
dei monitor esterni tramite DDC/CI non è quindi attiva per impostazione
iniziale.** La retroilluminazione dei portatili e la gestione ordinaria di
coperchio e sospensione restano disponibili quando supportate. Le istruzioni
per riabilitare DDC/CI sono nella documentazione del componente energetico.

Sono stati corretti i bordi delle superfici SVG del desktop e la cache delle
icone di Aether Control durante il cambio fra tema chiaro e scuro. Il desktop
non esegue filmati dello sfondo o animazioni decorative continue.

## Stato del collaudo

Gli esiti delle precedenti ISO `2340bca0…df9cdc` e `599358c9…45a3e7` non vengono
automaticamente attribuiti a quella corrente `7b31e200…311aa1`. La build
intermedia `15c8d381…bbc533` è superata. Il
[rapporto di collaudo](../QA.it.md) conserva i checksum completi e distingue le
prove di ciascuna immagine.

| Verifica | Stato al momento di preparazione delle note |
|---|---|
| Compilazione Release di Aether Control | PASS |
| Test C++ dei contatori e del comportamento del backend | PASS, 2/2 |
| Energia e manutenzione / integrazione installer | PASS: 53 test / 26 test, conteggi distinti; comprese le guardie della diversion e tre esiti del launcher |
| Desktop e mitigazione delle animazioni | PASS: 11 test iniziali e 1 regressione mirata successiva |
| Caricamento QML e contrasto delle icone / superfici SVG | PASS: 10 pagine / 192 render KSvg, ambiti distinti |
| Installazione dalla precedente ISO 5993… | **FALLITA al cleanup 31/38**, dopo copia completa e operazioni 1–30 concluse |
| Retry mirato del cleanup sul target precedente | **PASS**, con audit dpkg vuoto; non è un nuovo collaudo completo |
| Build intermedia 15c8… | **SUPERATA**, senza un nuovo collaudo completo |
| Candidata 7b31…, audit e ricomposizione | **PASS:** audit completo, script `.sh` reale e `cmp`; `.cmd` non eseguito in Windows |
| Avvio Live della candidata in UEFI | **PASS:** desktop renderizzato, installer e tre servizi desktop attivi |
| Avvio Live della candidata in BIOS | **PASS:** USB in sola lettura, entry diagnostica, desktop e servizi attivi; installazione BIOS non eseguita |
| Inibitore reale durante Calamares sulla nuova ISO | **PASS:** acquisizione osservata e rilascio dopo l'uscita |
| Installazione completa dalla nuova ISO | **PASS:** tutte le 38 operazioni, `completion:succeeded` e schermata di successo |
| Riavvio dal disco installato senza il supporto Live | **PASS:** UEFI, root Btrfs, login utente e nessuna ISO collegata |
| Desktop e Aether Control installati | **PASS:** rendering reale della Panoramica e chiamata D-Bus `Show` riuscita |
| Servizi, snapshot, profili e telemetria installati | **4 verifiche PASS:** avvio automatico, snapshot RO con scrittura respinta, Ultra → Efficienza e assenza corretta dei dati non esposti |
| Backup dall'interfaccia | **PASS:** selezione cartelle e avvio reali, tre file verificati con SHA-256, symlink conservato e copia precedente invariata |
| Sospensione/ripresa S3 nella VM | **PARZIALE:** kernel e servizi riprendono; display nero con timeout di pageflip virtio_gpu |
| Batteria, sospensione e compatibilità sul PC fisico | **NON ESEGUITO** |

L'apertura dell'installer non equivale a un'installazione completata. Le
schermate dell'ambiente di compilazione e le letture raccolte durante il
caricamento di una VM non costituiscono un benchmark di RAM, CPU o autonomia.

## Limiti da conoscere

**Autonomia e risorse.** Non sono garantiti zero watt, assenza totale di consumo
in sospensione, una soglia di RAM o un numero di ore valido per ogni computer.
I watt vengono mostrati soltanto quando il sensore fornisce una lettura
utilizzabile. RAM occupata e assorbimento energetico sono misure diverse.

**Sospensione e schermi.** L'ibernazione è resa disponibile solo quando il
sistema la dichiara utilizzabile; la ripresa deve essere provata sul PC. Non è
abilitata una politica universale sospensione→ibernazione né una regolazione
automatica universale della frequenza dello schermo.

Nel singolo ciclo S3/deep eseguito con QEMU, il guest e i servizi sono ripresi,
ma **il desktop non è tornato visibile**. I log riportano timeout di pageflip
nel driver `virtio_gpu`; il display restava inattivo anche dopo lo sblocco
confermato. La verifica grafica è quindi fallita in quell'ambiente.
Non è un PASS completo della ripresa e non determina l'esito su hardware fisico.

**Aggiornamenti e recupero.** APT aggiorna i pacchetti Debian. Non è presente un
repository pubblico OTA delle release Aether. Gli snapshot Btrfs non includono
automaticamente EFI, boot o sottovolumi separati e non forniscono un rollback
automatico avviabile. Su ext4 e nella sessione Live questa funzione è
disabilitata. Il backup delle cartelle non è un'immagine avviabile del disco.
La copia locale è stata verificata dall'interfaccia; ripristino dei dati e
destinazioni su disco esterno o NAS non sono ancora stati collaudati.

**Applicazioni e grafica.** Auralith non è stato portato su Linux in questo
rilascio: la musica locale usa Elisa. Il desktop conserva Plasma/KWin e
componenti KDE; non è una riscrittura completa di quel software né incorpora
il renderer Liquid Glass proprietario di Apple.

**Hardware e avvio.** Questa immagine è destinata a x86-64. Non dichiara
compatibilità con Apple Silicon o firmware UEFI a 32 bit. Secure Boot,
installazioni cifrate, periferiche particolari e driver proprietari richiedono
le rispettive prove e configurazioni.

## Documenti utili

- [Avvio da chiavetta e installazione](../QUICKSTART.it.md)
- [Rapporto di collaudo e identità delle immagini](../QA.it.md)
- [Elenco completo delle funzioni effettive](../FEATURES.it.md)
- [Desktop e gestione degli effetti](../DESIGN.it.md)
- [Energia, DDC/CI e significato delle misure](../../system/README.md)
- [Snapshot e recupero](../../system/RECOVERY.md)
- [Ricostruzione dell'immagine](../BUILD.it.md)

I componenti originali Aether sono GPL-3.0-or-later. Debian, KDE, Qt, TLP e gli
altri pacchetti mantengono le proprie licenze. Il firmware può avere licenze
diverse: il manifest della build identifica i pacchetti e le versioni inclusi.
