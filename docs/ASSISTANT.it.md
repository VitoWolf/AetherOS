# Aether Assistant · motore locale opzionale

L'anteprima Aurora include un'interfaccia testuale per un motore **Ollama già installato dall'utente**, raggiungibile esclusivamente su `http://127.0.0.1:11434`. Aether Assistant non include un modello, non installa Ollama, non scarica pesi e non avvia servizi. Senza motore e modello compatibile mostra uno stato esplicito, non una risposta simulata.

La funzionalità è un'anteprima di integrazione. I test automatizzati usano un server HTTP locale di prova: non dimostrano qualità delle risposte, velocità, compatibilità GPU o inferenza reale su una ISO pubblicata.

## Utilizzo nel pannello nativo

Apri **Assistant** in Aether Control, aggiorna l'elenco dei modelli e seleziona un modello locale disponibile. Scrivi la domanda, conferma il consenso mostrato dal pannello e scegli **Invia**. Il pannello non invia domande all'apertura e non memorizza una cronologia. Ogni invio contiene soltanto la domanda corrente.

Le risposte sono testo da valutare. Un comando scritto dal modello rimane testo: il pannello non esegue shell, funzioni, installazioni o modifiche al sistema. Non vengono letti documenti, appunti, cartelle, note, rapporti diagnostici o contenuti delle altre app. Se vuoi includere una frase nella domanda, devi inserirla tu.

**Annulla** termina il client e chiude la connessione. L'effettiva interruzione del lavoro del motore dipende dal comportamento di Ollama dopo la disconnessione; il client non controlla il suo processo e non invia comandi amministrativi.

## Requisiti del motore

- Un'installazione di Ollama che esponga l'API sulla sola interfaccia locale prevista.
- Un modello locale già presente, formato GGUF, con metadati validi e capacità `completion`.
- Risorse sufficienti per quel modello. La presenza nell'elenco non certifica che la RAM o la GPU siano adeguate.
- Nessuna credenziale cloud è necessaria né richiesta da Aether Assistant.

Ollama può inoltrare alcuni modelli al cloud anche se il client usa un indirizzo locale. Per questo Aether filtra nomi cloud e metadati remoti nell'elenco, poi controlla di nuovo `/api/show` **prima** di inviare la domanda. Modelli remoti, metadati incompleti, formati diversi da GGUF e modelli dedicati soltanto agli embedding vengono rifiutati. Un alias con nome ordinario ma metadati `remote_host` o `remote_model` viene bloccato.

Per un motore gestito esclusivamente in locale, Ollama documenta anche l'opzione server `OLLAMA_NO_CLOUD=1` oppure `disable_ollama_cloud: true` nel proprio file di configurazione. La configurazione è responsabilità dell'utente/amministratore e richiede il riavvio del motore. **Aether non la modifica**, non legge quel file e non può attestare la configurazione interna di un servizio estraneo. Impostare una variabile soltanto nel processo client non cambia un daemon già avviato. Consulta la [FAQ ufficiale di Ollama](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features).

La politica garantita dal client è: connessioni soltanto all'indirizzo loopback fisso, nessun proxy o URL configurabile, nessun redirect e nessun modello dichiarato remoto. Come per qualsiasi client locale, la fiducia nel servizio che occupa quella porta rimane necessaria: il client non può provare che un daemon alterato dica la verità sui propri metadati.

## Interfaccia a riga di comando

L'installer Aether copia l'eseguibile Python in `/usr/bin/aether-assistant`; non serve un servizio separato. Avviarlo senza argomenti restituisce `disabled` e non contatta il motore.

```sh
aether-assistant
aether-assistant status
aether-assistant models
aether-assistant list
```

`status`, `models` e l'alias `list` effettuano soltanto una richiesta a `/api/tags`. Non caricano modelli e non fanno inferenza. Il risultato include `enabled: false` anche quando il motore è disponibile: rilevare un modello non abilita automaticamente l'invio.

Una domanda richiede **entrambi** i flag espliciti `--enable` e `--stdin`, insieme a un modello restituito dall'elenco:

```sh
aether-assistant chat --model qwen2.5:0.5b --enable --stdin
```

Il nome è un esempio, non una promessa che quel modello sia installato. Scrivi il testo su stdin e chiudi l'input con `Ctrl+D`; il limite di attesa dello stdin è 15 secondi. Il pannello nativo scrive lo stdin e lo chiude automaticamente. Non esiste un'opzione `--prompt`: il contenuto non viene messo negli argomenti visibili nell'elenco dei processi. Non esistono opzioni URL, host, porta, file di contesto, strumenti, download o cronologia.

Senza `--enable`, `chat` restituisce `disabled` senza leggere stdin e senza contattare Ollama. Il consenso vale per quel singolo processo/invio; non viene salvato in una preferenza persistente.

## Contratto JSON

Ogni operazione restituisce un singolo oggetto JSON su stdout. `--help` è l'eccezione convenzionale che stampa l'aiuto. Gli errori non includono il prompt, corpi HTTP grezzi, traceback, variabili d'ambiente o percorsi personali.

| Campo | Significato |
| --- | --- |
| `schema_version` | Versione del contratto, attualmente `1`. |
| `version` | Versione Aether dell'helper. |
| `state` | `disabled`, `not_installed`, `unavailable`, `no_model`, `error` oppure `success`. |
| `available` | L'elenco contiene candidati locali compatibili, oppure la domanda è stata completata. Non certifica le prestazioni del modello. |
| `enabled` | `true` soltanto per un tentativo di domanda con consenso esplicito; non rappresenta una preferenza salvata. |
| `prompt_submission_attempted` | Il client ha iniziato il tentativo di invio della domanda. Può essere `true` anche se la risposta fallisce. |
| `engine_detected` | Motore rilevato tramite risposta API o binario nei percorsi standard; `null` se non accertato. |
| `endpoint` | Sempre `http://127.0.0.1:11434`. |
| `models` | Elenco filtrato con `name`, `size`, `parameter_size`, `quantization`, `format` e `verified_for_chat`. |
| `excluded_models` | Numero di voci escluse dal catalogo perché remote o non compatibili. |
| `response` | Testo della risposta oppure `null`. Il consumatore deve renderizzarlo come testo semplice. |
| `model` | Nome del modello della risposta completata oppure `null`. |
| `finish_reason` | Motivo della fine, quando fornito; `length` segnala che il limite di generazione è stato raggiunto. |
| `error` | `null` oppure oggetto con `code` stabile e `message` per l'utente. |
| `capabilities`, `limits` | Confini della funzione e limiti applicati. |

`not_installed` significa che l'API non è raggiungibile e che il binario non è rilevato in `/usr/bin/ollama` o `/usr/local/bin/ollama`: non è una scansione esaustiva delle installazioni possibili. Un servizio funzionante in un altro ambiente ma esposto sulla porta locale viene comunque riconosciuto dalla risposta API. `unavailable` distingue un motore rilevato con comunicazione non disponibile. `no_model` indica un motore raggiungibile senza candidati locali supportati.

`models[].verified_for_chat` rimane `false` nell'elenco: l'ulteriore verifica dei metadati avviene soltanto quando viene richiesta una domanda. L'elenco non comporta caricamento dei pesi.

Gli stati attesi di `status/models/list` terminano con codice `0`, anche quando il motore è assente. Errori di protocollo/uso e domande fallite usano codice `1`, ma conservano il JSON. I consumatori devono leggere il JSON anche con exit code `1`. Il codice non avvia shell né processi esterni.

## Limiti applicati

| Risorsa | Limite |
| --- | --- |
| Domanda | 8.192 byte UTF-8, non soltanto caratteri. |
| Attesa stdin | 15 secondi, per pipe o terminale. |
| Verifica stato | 5 secondi totali. |
| Domanda API | 60 secondi totali, compresi catalogo e verifica del modello. |
| Risposta HTTP della domanda | 65.536 byte totali. |
| Risposta HTTP dei metadati | 262.144 byte. |
| Catalogo | Massimo 128 voci; oltre il limite la risposta viene rifiutata. |
| Generazione | `num_predict: 512`, `num_ctx: 4096`, `stream: false`. |
| Permanenza del modello | `keep_alive: 0`, richiesta al motore di scaricarlo dalla memoria dopo la risposta. |

Il tempo massimo viene applicato anche a un server che invia lentamente piccoli frammenti. Risposte compresse, JSON ambiguo o non valido, reindirizzamenti e contenuti oltre limite sono rifiutati. Una risposta interrotta o incompleta non viene presentata come successo. Il modello non riceve strumenti; eventuali `tool_calls` vengono rifiutate.

Non viene memorizzata cronologia dal client. Questo non è una garanzia sull'eventuale cache o sui log del motore Ollama, del sistema operativo o dell'ambiente che lo gestisce. Per dati sensibili va valutata anche quella configurazione.

## Verifica riproducibile

Dal repository:

```sh
python3 -m unittest discover -s system/tests -p test_assistant.py -v
python3 system/aether_assistant.py status
```

La suite usa soltanto un server HTTP fake su `127.0.0.1` e inietta la porta effimera nel trasporto durante i test; il programma distribuito non espone questa configurazione. Verifica consenso, stdin, limiti UTF-8, endpoint fisso, proxy ignorati, redirect, esclusione dei modelli remoti, JSON malformato, errori privati, scadenze assolute, assenza di cronologia e di chiamate a strumenti. Nessun test scarica o avvia modelli. Un risultato `success` nella suite rappresenta esclusivamente una risposta fixture.

Riferimenti tecnici: [Ollama, elenco modelli](https://docs.ollama.com/api/tags), [Ollama, chat](https://docs.ollama.com/api/chat), [tipi ufficiali dell'API e campi remoti](https://github.com/ollama/ollama/blob/main/api/types.go), [FAQ Ollama](https://docs.ollama.com/faq).
