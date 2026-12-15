# Aether OS 1.0.0-rc.3

Aether OS è una distribuzione Live e installabile per PC **x86-64**, basata su
Debian 13, Plasma 6 e applicazioni native. Il progetto comprende un desktop
originale, il centro di controllo Qt/C++ e strumenti per energia e manutenzione.

**Questo rilascio è un candidato al collaudo, non una certificazione Stable.**
L'avvio e l'installazione in macchina virtuale sono verifiche distinte dalla
compatibilità di un portatile e dall'autonomia della sua batteria. Consultare il
rapporto di collaudo allegato alla ISO per gli esiti effettivamente ottenuti.

## Aggiornamento RC3

La nuova candidata aggiorna sei componenti coordinati, con centro di controllo
nativo a dodici sezioni, Quick Center Plasma, migrazione del desktop e del profilo
energetico, avanzamento APT per fase e cronologia verificata. I pacchetti compilati
aggiornano una precedente installazione Aether su disco.

Il collaudo RC3 comprende **196 test automatizzati superati**, l'aggiornamento
effettivo di una precedente installazione con riavvio, l'avvio della nuova ISO
come USB virtuale in BIOS e UEFI e una nuova installazione grafica UEFI completa.
Il sistema installato si avvia dal disco senza ISO, conserva il canale Aether
firmato e apre le applicazioni Control e Update. I dettagli e i limiti della
qualifica in macchina virtuale sono nel rapporto seguente.

- [Installazione, novità e pubblicazione OTA](docs/RC3-UPGRADE.it.md)
- [Rapporto di collaudo RC3 e limiti verificati](docs/RC3-COLLAUDO.it.md)
- [Verifica del desktop RC3](desktop/VALIDATION-RC3.it.md)
- [API energia e manutenzione](system/API.md)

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
| `apps/` | Applicazione originale Aether Control, C++/Qt 6/QML e test |
| `desktop/` | Tema, palette, pannelli, Island MPRIS, wallpaper, Plymouth e integrazione Plasma |
| `system/` | Profili TLP, telemetria, diagnostica, manutenzione APT e snapshot Btrfs |
| `build-tools/` | Builder Debian, installer Calamares, repository firmato sul supporto, ISO e collaudo QEMU |
| `updates/` | Centro aggiornamenti Qt, firme APT, compatibilità e installer del bundle |
| `docs/` | Guide, specifiche e limiti del rilascio |

Il sistema include programmi mantenuti dai rispettivi progetti: Firefox ESR,
Dolphin, Konsole, Kate, Gwenview, Okular, Ark, Elisa, Discover e KDE Connect.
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

La firma del repository sul supporto riguarda i pacchetti per l'installazione
offline. Non equivale a certificazione Secure Boot della ISO o a un servizio
pubblico di aggiornamenti Aether.
