# Aether OS 1.0.0-rc.4 · Prism

**15 dicembre 2026 · PC Intel/AMD x86-64 · Debian 13 · Plasma 6 / Wayland**

Prism rinnova desktop, accesso e applicazioni originali con il VITO DESIGN
SYSTEM. Mantiene la base Debian e introduce aggiornamenti Aether protetti,
recupero dei pacchetti e automazione opzionale. È una **Preview, release
candidate**, con qualificazione software e in macchina virtuale; il rapporto
non certifica autonomia o compatibilità di ogni computer fisico.

## Il nuovo ambiente

- **Desktop coordinato:** wallpaper Prism originale, palette Chiaro/Scuro/OLED,
  dock flottante, Launchpad con ricerca delle applicazioni reali, centro rapido,
  schermata SDDM e controlli delle finestre. Trasparenza e blur usano KWin;
  rendering software, profilo Ultra ed effetti disattivati scelgono superfici
  opache per contenere il lavoro grafico.
- **VITO DESIGN SYSTEM:** token condivisi per colori, spazi, tipografia e
  gerarchia di desktop, icone e applicazioni. La migrazione conserva pannelli
  personali, collegamenti del dock e preferenze esplicite, con backup privato
  della configurazione Aether coinvolta.
- **Applicazioni native:** Control riunisce dodici sezioni; File gestisce
  navigazione locale, anteprime raster, ordinamento, cartelle, copia file,
  spostamento locale, rinomina e cestino; Benvenuto collega le impostazioni
  effettive. Le operazioni avanzate e i NAS rimangono disponibili in Dolphin.
- **Energia:** profili TLP limitati alle capacità del dispositivo, telemetria
  soltanto sulle viste attive e Island multimediale basata sugli eventi MPRIS.
  Nessuno sfondo animato continuamente. I sensori assenti restano indicati
  come non disponibili.
- **Hardware:** inventario passivo di dispositivi e driver; librerie runtime
  per Qt/KDE, audio PipeWire/Bluetooth, formati multimediali, archivi, KIO/SMB
  e VPN. La presenza dei componenti non sostituisce le prove sulle periferiche.

## Aggiornamenti e recupero

Dalla RC3 già iscritta al canale firmato: **Aether Control → Aggiornamenti →
Controlla online → Installa aggiornamenti**. La versione compare dopo che la
pipeline ne ha completato firma, pubblicazione e verifica HTTPS. Il primo
passaggio usa il client RC3; APT installa anche le nuove dipendenze. Non serve
reinstallare il sistema o rifare l'attivazione OTA.

Il client RC4 offre **Decido io**, **Controlla**, **Scarica** e **Installa**.
L'automazione è inizialmente disattivata. L'installazione automatica riguarda i
sei componenti Aether e richiede alimentazione, rete non a consumo, inattività,
spazio, piano APT e punto di recupero compatibili. Il timer non sveglia il PC
né riavvia automaticamente la sessione. Gli aggiornamenti Debian rimangono
separati e sotto il controllo dell'utente.

Le transazioni protette conservano gli archivi verificati precedenti e nuovi.
Un errore può attivare il recupero dei pacchetti; un'interruzione viene
riconciliata al boot. Il ripristino esplicito è disponibile in **Ripristino**
quando esiste una transazione recuperabile. Questa protezione riguarda i sei
pacchetti Aether, non kernel, EFI, partizioni o un'immagine completa del disco,
e non è retroattiva sul primo aggiornamento eseguito dal vecchio client RC3.

## Consegna e prove

La consegna usa due canali: pacchetti firmati per i sistemi già installati e
un singolo file **Aether-OS-1.0.0-rc.4-amd64.iso** per nuovi computer. I manifesti
di pubblicazione vincolano i byte qualificati; una ricompilazione dello stesso
numero di versione non può sostituirli silenziosamente.

Il sorgente del prodotto è
`f08b132149748a39af3d20f3e267350c8a6ae9f6`. Le suite native, sistema, desktop,
updater, installer e builder comprendono **271 test riusciti**. Il rapporto
collega gli esiti reali di aggiornamento, rollback, recupero dopo unpack,
interruzione e boot, bootstrap RC3, nuova ISO e installazione indipendente.

- [Rapporto RC4 e prove osservate](releases/RC4-QUALIFICATION.it.md)
- [Aggiornamento dalla RC3, preferenze e automazione](RC4-UPGRADE.it.md)
- [Avvio da chiavetta e installazione](QUICKSTART.it.md)
- [Funzioni effettive e limiti](FEATURES.it.md)
- [Release e download](https://github.com/VitoWolf/AetherOS/releases)

Le prove virtuali non misurano batteria, watt, Wi-Fi, Bluetooth, audio o ripresa
su hardware fisico. Secure Boot e installazione BIOS non sono certificati da
questa qualifica. Il desktop è originale Aether e usa componenti Debian/KDE:
non include il renderer proprietario Apple né la compatibilità automatica con
app macOS o iOS. I componenti originali restano GPL-3.0-or-later; gli altri
pacchetti mantengono le proprie licenze.

## Storico

Le [note RC1](history/RC1-RELEASE-NOTES.it.md) e il
[collaudo RC3](RC3-COLLAUDO.it.md) restano conservati come documentazione delle
versioni precedenti; i loro risultati non vengono attribuiti alla ISO RC4.
