# Aether Web 3 · verifica della consegna

Data: **15 dicembre 2026**. Sito: **https://aetheros-official.pages.dev/**.
Questo rapporto riguarda il sito e distingue le prove del browser dalle prove
native del sistema operativo.

## Risultato funzionale

- Desktop web con finestre indipendenti, stati conservati tra le app,
  trascinamento, ridimensionamento, riduzione e ingrandimento.
- Tre Spazi della demo, panoramica, spostamento delle finestre, Launchpad e
  ricerca delle funzioni disponibili.
- Appunti locali: salvataggio, ripristino in una nuova visualizzazione ed export
  testuale. Il reset del desktop conserva la nota. Nessuna sincronizzazione
  implicita con Note native.
- Tour guidato manuale in quattro passaggi, utilizzabile anche in formato mobile.
- Wallpaper Studio con lo sfondo originale Prism, quattro palette, scelta
  basata sull'orario, applicazione nella demo ed export SVG e PNG 3840 × 2160.
- Galleria di Control, File e Note con immagini prodotte dal codice Qt nativo,
  fixture temporanee e indicazione esplicita dell'ambito di collaudo.
- Centro risorse: guida adattata a piattaforma e tipo di prova, 16 guide
  ricercabili, roadmap, evidenze hardware, Performance Lab, catalogo app e
  preparazione di bozze GitHub.
- Release Center con filtri, cronologia, note di rilascio testuali, checksum e
  download diretto della ISO quando esiste un asset pubblico valido.
- Italiano/inglese, modalità chiara/scura, movimento ridotto e controlli da
  tastiera. Nessuna richiesta a servizi di analytics, pubblicità o font remoti.

## Test automatici

| Verifica | Esito e copertura |
| --- | --- |
| `test-releases.cjs` | 45 casi superati: scelta stable/preview, asset e URL validi, markup remoto, dati malformati, indisponibilità e filtri |
| `desktop-tests/test-desktop.cjs` | Suite funzionale superata: finestre, stato, Note, Spazi, ricerca, sfondi, modalità compatta e navigazione tra modali |
| `desktop-tests/test-hub.cjs` | 27 casi superati: guide, ricerca, piattaforme, filtri, esportazioni, lingue e bozze non inviate |
| `validate-site.py` | HTML, ID, riferimenti interni/ARIA, slot di compilazione e sintassi di tutti i sei script integrati |

È stata corretta una regressione concreta nella navigazione globale: aprendo
la ricerca da Resource Center o Galleria, il dialog precedente rimaneva sopra
la sezione scelta. Il relativo test ora verifica chiusura, focus, destinazione
e ripristino dello scorrimento.

## Prove effettuate nel browser

Il collaudo interattivo è stato eseguito in Chromium con il sito compilato,
su finestra desktop e con viewport di **360, 390 e 768 pixel**. Sono state
controllate entrambe le lingue e le modalità chiara e scura.

Sono stati aperti e usati File, Control e Appunti contemporaneamente; è stata
scritta una nota, salvata e ritrovata in una seconda visualizzazione. I quattro
passaggi del tour e la panoramica degli Spazi sono stati verificati anche a
360 pixel. I dialog non producono scorrimento orizzontale del documento.

Sono stati eseguiti realmente il download PNG di uno sfondo e quello del
modello JSON del Performance Lab. L'immagine sorgente dello sfondo risulta
caricata a 3840 × 2160; il report contiene campi di misura da compilare,
senza valori di prestazioni inventati.

La galleria permette apertura, navigazione e chiusura; il centro risorse
risponde alla ricerca e adatta i passaggi della guida. Il contrasto dei pulsanti
degli Spazi in Midnight/OLED e il blocco dello scorrimento sotto i dialog
sono stati corretti dopo la verifica visiva mobile.

Questo controllo non certifica ogni browser, tecnologia assistiva o dispositivo
fisico. Le opzioni di accessibilità restano verificabili dal codice e dai
controlli esposti; non viene dichiarata una certificazione WCAG formale.

## Dati e pubblicazione

Il sito è compilato in un singolo `index.html`, compatibile con il comando
Cloudflare esistente. I sorgenti modulari e i test sono conservati in `website/`
sul ramo `gh-pages`. Le directory del repository APT e la chiave pubblica
non sono sostituite dalla pubblicazione del sito.

Il catalogo delle release è letto dall'API pubblica GitHub all'apertura e su
aggiornamento esplicito, senza polling continuo. In assenza di una ISO valida
il pulsante rimane disabilitato e spiega lo stato; l'archivio GitHub rimane un
collegamento distinto. Una release nel repository non viene generata dal sito.

Le note di rilascio e i nomi degli asset remoti sono trattati come testo. Le
bozze della community sono inviate soltanto quando il visitatore le pubblica
su GitHub. Nessun comando preparato dalla guida viene eseguito dal sito.

## Ambito delle immagini native

Le immagini incluse provengono dal rendering di applicazioni compilate da
`development/aurora`, commit [`2db47f4`](https://github.com/VitoWolf/AetherOS/commit/2db47f465648ad401562f63d143c62162b63ddc6). Il manifest locale è conservato in
`gallery-assets/native-render-result.json`; i test completi e gli artefatti
sono descritti nella documentazione del ramo Aurora.

I rendering dimostrano l'esistenza delle interfacce native e il caricamento
dei componenti. Non dimostrano un avvio completo della ISO, l'autonomia di un
portatile, la compatibilità della GPU o un aggiornamento OTA già distribuito.

## CI nativa collegata

Il [run Aurora 49542717965](https://github.com/VitoWolf/AetherOS/actions/runs/49542717965)
del commit `2db47f465648ad401562f63d143c62162b63ddc6` è terminato con successo:
8 CTest, 182 test sistema, 72 desktop, 26 updater, 33 installer e 23 strumenti
di build (**344 test**), oltre a 25 casi di caricamento/rendering nativo.
La pipeline ha validato sei DEB coordinati con 203 file e ha eseguito le prove
di firma e rifiuto degli archivi alterati. Gli artefatti sono
`aether-native-gallery` e `aether-upgrade-packages`.

Separatamente, il centro risorse collega il
[rapporto di qualifica RC4](https://github.com/VitoWolf/AetherOS/blob/90710f20c962a0919bfeee31fc0668edf006765f/docs/releases/RC4-QUALIFICATION.it.md).
Le prove di Live, installazione, UEFI e recupero in quel rapporto riguardano
gli artifact RC4 del sorgente `f08b132`, non i nuovi pacchetti Aurora.
