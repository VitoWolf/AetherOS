# Aether OS · Prism

**OTA 1.0.0-rc.7 pubblicato e verificato — Dock aggiornato, migrazione RC6→RC7, Centro rapido e Stage qualificati.**

**Download ISO:** resta disponibile la [RC6](https://github.com/VitoWolf/AetherOS/releases/tag/v1.0.0-rc.6). **OTA firmato:** sei pacchetti `1.0.0~rc7` pubblicati nel canale Preview e verificati online il 21 dicembre 2026 ([run 50755011989](https://github.com/VitoWolf/AetherOS/actions/runs/50755011989)). Non esiste ancora una nuova ISO RC7 qualificata.

Aether OS è una distribuzione Live e installabile per PC **x86-64**, basata su
Debian 13, Plasma 6 e applicazioni native. Il progetto comprende un desktop
originale, il centro di controllo Qt/C++ e strumenti per energia e manutenzione.

**Questo rilascio è un candidato al collaudo, non una certificazione Stable.**
L'avvio e l'installazione in macchina virtuale sono verifiche distinte dalla
compatibilità di un portatile e dall'autonomia della sua batteria. Consultare il
rapporto di collaudo allegato alla ISO per gli esiti effettivamente ottenuti.

## Il desktop Prism

Una scrivania originale Aether, ispirata alla chiarezza di macOS e iOS:
palette VDS condivisa, materiali traslucidi, icone illustrate e un Dock nativo
con ingrandimento al passaggio, indicatore delle app aperte e menu contestuale.
La disposizione Mac affianca barra menu e Dock; quella Windows riunisce i
comandi nella barra inferiore. Stage organizza le finestre per applicazione
e ripristina lo stato quando viene disattivato. Launchpad, centro rapido e
schermata di accesso condividono la stessa grafica.
Le modalità Chiaro, Scuro e OLED conservano la stessa gerarchia e gli stessi
controlli. Il profilo Ultra sostituisce le superfici traslucide del desktop
con materiali opachi e disattiva la sfocatura.

**Control**, **File** e **Benvenuto** sono interfacce native Qt/C++/QML. File
gestisce schede, selezione multipla, anteprime locali, ricerca su richiesta,
cartelle di rete, volumi, copie ricorsive, conflitti, progressi, annullamento
e cestino. L’interfaccia Aether usa i motori KIO/Solid di KDE per queste
operazioni ed è il gestore predefinito delle cartelle. Aether Terminale
coordina il motore Konsole con profili e comandi di avvio Aether. Il nuovo Control riunisce dodici sezioni reali, compresi
aggiornamenti, energia, diagnosi hardware e ripristino.

## Aggiornamenti senza reinstallare

Su un'installazione Aether già iscritta al canale firmato, aprire **Aether
Control → Aggiornamenti → Controlla online**. Una versione diventa disponibile
quando la pubblicazione OTA è completata e verificata. Le release modificano
sei pacchetti coordinati; impostazioni personali e documenti vengono mantenuti.

La RC4 introduce un percorso protetto per i successivi aggiornamenti Aether:
verifica della firma, acquisizione preventiva dei sei pacchetti nuovi e dei sei
precedenti, controllo della transazione e recupero dei pacchetti in caso di
interruzione. L'automazione è **disattivata per impostazione iniziale**: si può
scegliere controllo, scaricamento oppure installazione automatica con
alimentazione, rete e inattività compatibili. Il sistema non si riavvia da solo.

Il primo passaggio dalla RC3 usa il suo programma di aggiornamento esistente:
non acquisisce retroattivamente le garanzie introdotte dal nuovo client. Il
recupero protegge i sei componenti Aether; kernel, pacchetti Debian e dati
personali richiedono le rispettive procedure di backup e ripristino.

- [Aggiornamento OTA RC7: novità e limiti](docs/RC7-UPGRADE.it.md)
- [Qualificazione esatta RC7](docs/releases/RC7-QUALIFICATION.it.md)
- [Storico RC5](docs/RC5-UPGRADE.it.md)
- [Qualificazione storica RC5](docs/releases/RC5-QUALIFICATION.it.md)
- [Qualifica storica RC4](docs/releases/RC4-QUALIFICATION.it.md)
- [Automazione e recupero dei pacchetti](system/AUTOMATION.it.md)
- [Rapporto storico di collaudo RC3](docs/RC3-COLLAUDO.it.md)
- [API energia e manutenzione](system/API.md)

## Accesso e installazione

La Live mostra **Installa Aether OS** sulla scrivania e in Benvenuto.
L’accesso Live è automatico e non richiede una password da conoscere.
Prima dell’installazione si sceglie una password da 4 a 128 caratteri oppure
un account personale senza password, con accesso automatico locale.

Sui sistemi già installati **Privacy e sicurezza → Computer personale**
autorizza in modo persistente le operazioni indicate di Aether, PackageKit,
rete e volumi per il proprio amministratore locale attivo. L’attivazione
iniziale richiede l’autenticazione. Standard ripristina le richieste normali.
Questa scelta non modifica password di rete/NAS, sudo o accessi remoti.

## Documentazione

- [Avvio da USB e installazione](docs/QUICKSTART.it.md)
- [Funzioni implementate e limiti](docs/FEATURES.it.md)
- [Design ed efficienza del desktop](docs/DESIGN.it.md)
- [Ricostruzione dell'immagine](docs/BUILD.it.md)
- [Aether Control](apps/README.md)
- [Power Engine e manutenzione](system/README.md)
- [Ripristino e snapshot](system/RECOVERY.md)

## Componenti

| Cartella | Contenuto |
|---|---|
| `apps/` | Control, File e Benvenuto originali, C++/Qt 6/QML e test |
| `design/` | Token VITO DESIGN SYSTEM condivisi e provenienza |
| `desktop/` | Tema, Launchpad, centro rapido, pannelli, Island MPRIS, wallpaper e accesso SDDM |
| `system/` | Profili TLP, telemetria, diagnostica, manutenzione APT, OTA protetto e snapshot Btrfs |
| `build-tools/` | Builder Debian, installer Calamares, repository firmato sul supporto, ISO e collaudo QEMU |
| `updates/` | Pubblicazione firmata, verifica remota e gestione avanzata dei repository |
| `docs/` | Guide, specifiche e limiti del rilascio |

Il sistema include programmi mantenuti dai rispettivi progetti: Firefox ESR,
Konsole, Kate, Gwenview, Okular, Ark, Elisa, Discover e KDE Connect.
La nuova ISO non installa Dolphin esplicitamente. Su un aggiornamento può
rimanere il pacchetto precedente: catalogo, Dock e apertura delle cartelle
espongono un solo gestore, Aether File.
Le parti originali non sostituiscono il kernel Linux, il compositor KWin o
l'implementazione di sicurezza e aggiornamento di Debian.

## Consumi

La progettazione privilegia attività su evento, assenza di animazioni continue,
effetti riducibili, campionamento solo nelle viste attive e profili selezionati
secondo le capacità esposte dall'hardware. Non vengono promessi zero watt,
zero consumo in sospensione o un numero di ore uguale per tutti i computer.

Il comando `aether-power benchmark` può raccogliere misure reali; senza batteria
o sensori accessibili i valori sono dichiarati non disponibili. Non sostituisce
un confronto controllato a parità di luminosità, rete, applicazioni e lavoro.

## Licenze

I componenti originali Aether sono distribuiti con licenza GPL-3.0-or-later,
salvo indicazioni locali. I pacchetti Debian, KDE, Qt e gli altri programmi
mantengono le proprie licenze e attribuzioni in `/usr/share/doc/*/copyright`.
La ISO contiene firmware che può avere licenze differenti da GPL.
Il manifest allegato identifica versioni binarie e pacchetti sorgente Debian;
questo archivio contiene i sorgenti originali Aether e gli script di integrazione.

Il repository pubblico Preview è firmato separatamente dal repository sul
supporto Live. Nessuna delle due firme equivale a una certificazione Secure Boot
dell'immagine o alla qualifica dell'hardware di ogni computer.
