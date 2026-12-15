#!/usr/bin/python3 -I
# SPDX-License-Identifier: GPL-3.0-or-later
"""Aether Assistant: explicit, bounded text requests to a local Ollama engine.

No daemon, model installation, document access, tools, shell commands or history.
Only the fixed loopback endpoint is supported. Importing this module does nothing.
"""

import argparse
import http.client
import io
import json
import os
from pathlib import Path
import re
import select
import socket
import sys
import threading
import time


VERSION = "1.0.0-rc.4+aurora.1"
ENDPOINT = "http://127.0.0.1:11434"
HOST = "127.0.0.1"
PORT = 11434
MAX_PROMPT_BYTES = 8192
MAX_RESPONSE_BYTES = 65536
MAX_METADATA_BYTES = 262144
MAX_MODELS = 128
STATUS_TIMEOUT = 5.0
CHAT_TIMEOUT = 60.0
STDIN_TIMEOUT = 15.0
MAX_OUTPUT_TOKENS = 512
ALLOWED_REQUESTS = frozenset({("GET", "/api/tags"), ("POST", "/api/show"), ("POST", "/api/chat")})
MODEL_PATTERN = re.compile(r"(?:[A-Za-z0-9][A-Za-z0-9_-]{0,62}/)?[A-Za-z0-9][A-Za-z0-9_.-]{0,95}(?::[A-Za-z0-9][A-Za-z0-9_.-]{0,63})?\Z")
CLOUD_PATTERN = re.compile(r"(?:^|[-_/:])cloud(?:$|[-_.:])", re.IGNORECASE)
DIGEST_PATTERN = re.compile(r"(?:sha256:)?[0-9a-f]{64}\Z", re.IGNORECASE)
MESSAGES = {
    "disabled": "Assistente disattivato. Per inviare una domanda al motore locale servono --enable e --stdin.",
    "not_installed": "Ollama non è raggiungibile e non è rilevato nei percorsi standard. Il motore e i modelli non sono inclusi né installati automaticamente.",
    "unavailable": "Ollama è rilevato ma la comunicazione con il motore locale non è disponibile.",
    "no_model": "Il motore risponde, ma non offre modelli locali GGUF compatibili. Nessun modello viene scaricato automaticamente.",
    "ready": "Modelli locali rilevati. L'inferenza rimane disattivata fino all'invio esplicito di una domanda.",
    "success": "Risposta testuale del modello locale. Può contenere errori; nessuna azione è stata eseguita.",
    "invalid_arguments": "Argomenti non validi. Usa status, models oppure chat --model NOME --enable --stdin.",
    "invalid_prompt": "La domanda deve essere testo UTF-8 non vuoto, senza caratteri di controllo, entro 8192 byte.",
    "prompt_too_large": "La domanda supera il limite di 8192 byte. Nessun contenuto è stato inviato.",
    "stdin_timeout": "Tempo scaduto durante la lettura della domanda. Nessun contenuto è stato inviato.",
    "invalid_model": "Nome modello non valido. Seleziona un modello locale restituito da models.",
    "unknown_model": "Il modello selezionato non è presente nell'elenco locale compatibile. Nessuna domanda è stata inviata.",
    "remote_model_denied": "Il modello indica un'origine remota o cloud ed è stato bloccato.",
    "unsupported_model": "I metadati non attestano un modello locale GGUF con capacità di completamento. Nessuna domanda è stata inviata.",
    "endpoint_denied": "È consentita soltanto l'API locale prevista; URL e percorsi alternativi sono bloccati.",
    "redirect_denied": "Il motore ha restituito un reindirizzamento. L'assistente non segue reindirizzamenti.",
    "timeout": "Il motore locale ha superato il tempo disponibile. La richiesta è stata chiusa.",
    "connection_failed": "Impossibile comunicare con il motore locale.",
    "http_error": "Il motore locale ha rifiutato la richiesta. Il corpo dell'errore non viene esportato.",
    "response_too_large": "La risposta del motore supera il limite consentito ed è stata scartata.",
    "invalid_response": "Il motore ha restituito una risposta non valida o non supportata.",
    "tool_call_denied": "Il modello ha richiesto una funzione. Questo assistente accetta esclusivamente testo e non esegue funzioni.",
    "cancelled": "Richiesta interrotta. Nessuna azione di sistema è stata eseguita.",
    "internal_error": "Errore interno dell'assistente. Nessun dettaglio privato viene esportato.",
}


class AssistantError(Exception):
    """Only a fixed public error code; never retain server bodies or prompts."""

    def __init__(self, code):
        self.code = code if code in MESSAGES else "internal_error"
        super().__init__(self.code)


def result(state, *, code=None, available=False, enabled=False, models=None, response=None,
           model=None, detected=None, excluded=0, finish_reason=None, submission_attempted=False):
    message_key = code or ("ready" if state == "success" and response is None else state)
    return {
        "schema_version": 1,
        "version": VERSION,
        "state": state,
        "available": bool(available),
        "enabled": bool(enabled),
        "prompt_submission_attempted": bool(submission_attempted),
        "engine": "ollama",
        "endpoint": ENDPOINT,
        "engine_detected": detected,
        "models": models if models is not None else [],
        "excluded_models": excluded,
        "model": model,
        "response": response,
        "finish_reason": finish_reason,
        "message": MESSAGES.get(message_key, MESSAGES["internal_error"]),
        "error": {"code": code, "message": MESSAGES[code]} if code else None,
        "capabilities": {
            "text_only": True, "automatic_document_access": False,
            "command_execution": False, "model_downloads": False,
            "cloud_models": False, "persistent_history": False,
        },
        "limits": {"prompt_bytes": MAX_PROMPT_BYTES, "response_bytes": MAX_RESPONSE_BYTES,
                   "chat_seconds": CHAT_TIMEOUT, "output_tokens": MAX_OUTPUT_TOKENS},
    }


def engine_binary_detected():
    # Metadata checks only, no executable lookup through PATH and no process launch.
    return any(Path(path).is_file() and os.access(path, os.X_OK)
               for path in ("/usr/bin/ollama", "/usr/local/bin/ollama"))


def valid_model_name(value):
    return (isinstance(value, str) and len(value) <= 160
            and bool(MODEL_PATTERN.fullmatch(value)) and not CLOUD_PATTERN.search(value))


def has_remote_metadata(value):
    if not isinstance(value, dict):
        return True
    # Unknown, malformed or nonempty remote markers fail closed.
    return any(key in value and value[key] not in (None, "")
               for key in ("remote_host", "remote_model", "remote_url")) or value.get("cloud") not in (None, False)


def bounded_label(value):
    if not isinstance(value, str) or len(value) > 80 or any(ord(char) < 32 for char in value):
        return None
    return value


def catalog(data):
    raw = data.get("models")
    if not isinstance(raw, list) or len(raw) > MAX_MODELS:
        raise AssistantError("invalid_response")
    models, excluded, names = [], 0, set()
    for item in raw:
        if not isinstance(item, dict):
            raise AssistantError("invalid_response")
        name = item.get("name") or item.get("model")
        details = item.get("details")
        size = item.get("size")
        digest = item.get("digest")
        if (has_remote_metadata(item) or not valid_model_name(name)
                or not isinstance(details, dict) or has_remote_metadata(details)
                or details.get("format") != "gguf"
                or type(size) is not int or size <= 0 or size > 2 ** 50
                or not isinstance(digest, str) or not DIGEST_PATTERN.fullmatch(digest)):
            excluded += 1
            continue
        if name in names:
            raise AssistantError("invalid_response")
        names.add(name)
        models.append({"name": name, "size": size,
                       "parameter_size": bounded_label(details.get("parameter_size")),
                       "quantization": bounded_label(details.get("quantization_level")),
                       "format": "gguf", "verified_for_chat": False})
    return sorted(models, key=lambda item: item["name"].casefold()), excluded


def verify_model(data):
    if has_remote_metadata(data) or has_remote_metadata(data.get("details", {})):
        raise AssistantError("remote_model_denied")
    details, info, capabilities = data.get("details"), data.get("model_info"), data.get("capabilities")
    if (not isinstance(details, dict) or details.get("format") != "gguf"
            or not isinstance(info, dict) or not bounded_label(info.get("general.architecture"))
            or not isinstance(capabilities, list) or "completion" not in capabilities):
        raise AssistantError("unsupported_model")


def _strict_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate key")
        value[key] = item
    return value


def _invalid_constant(_value):
    raise ValueError("nonfinite value")


class LocalOllama:
    """No endpoint parameter, environment override, proxy, redirect or auth handling."""

    def request(self, method, path, *, payload=None, deadline, max_bytes=MAX_METADATA_BYTES):
        if (method, path) not in ALLOWED_REQUESTS:
            raise AssistantError("endpoint_denied")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise AssistantError("timeout")
        body = None if payload is None else json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
        if body is not None and len(body) > MAX_PROMPT_BYTES * 8 + 4096:
            raise AssistantError("prompt_too_large")
        # HTTPConnection uses the literal address directly and does not consult proxy variables.
        connection = http.client.HTTPConnection(HOST, PORT, timeout=min(remaining, STATUS_TIMEOUT))
        connection_socket = None
        timer = None
        expired = threading.Event()

        def expire():
            expired.set()
            if connection_socket is not None:
                try:
                    connection_socket.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

        try:
            connection.connect()
            connection_socket = connection.sock
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise AssistantError("timeout")
            connection_socket.settimeout(remaining)
            timer = threading.Timer(remaining, expire)
            timer.daemon = True
            timer.start()
            connection.request(method, path, body=body,
                               headers={"Accept": "application/json", "Content-Type": "application/json",
                                        "Accept-Encoding": "identity", "Connection": "close",
                                        "User-Agent": "AetherAssistant/1"})
            reply = connection.getresponse()
            if 300 <= reply.status < 400:
                raise AssistantError("redirect_denied")
            if not 200 <= reply.status < 300:
                raise AssistantError("http_error")
            if reply.getheader("Content-Encoding", "identity").strip().lower() not in ("", "identity"):
                raise AssistantError("invalid_response")
            content_type = reply.getheader("Content-Type", "").split(";", 1)[0].strip().lower()
            if content_type != "application/json":
                raise AssistantError("invalid_response")
            declared = reply.getheader("Content-Length")
            if declared is not None:
                if not declared.isascii() or not declared.isdecimal():
                    raise AssistantError("invalid_response")
                if int(declared) > max_bytes:
                    raise AssistantError("response_too_large")
            received = bytearray()
            while True:
                if expired.is_set() or time.monotonic() >= deadline:
                    raise AssistantError("timeout")
                chunk = reply.read1(min(4096, max_bytes + 1 - len(received)))
                if not chunk:
                    break
                received.extend(chunk)
                if len(received) > max_bytes:
                    raise AssistantError("response_too_large")
            if expired.is_set() or time.monotonic() >= deadline:
                raise AssistantError("timeout")
            if declared is not None and len(received) != int(declared):
                raise AssistantError("invalid_response")
            try:
                data = json.loads(received.decode("utf-8"), object_pairs_hook=_strict_object,
                                  parse_constant=_invalid_constant)
            except (UnicodeError, ValueError, RecursionError):
                raise AssistantError("invalid_response") from None
            if not isinstance(data, dict) or "error" in data:
                raise AssistantError("invalid_response")
            return data
        except AssistantError:
            raise
        except (socket.timeout, TimeoutError):
            raise AssistantError("timeout") from None
        except (OSError, http.client.HTTPException):
            raise AssistantError("timeout" if expired.is_set() else "connection_failed") from None
        finally:
            if timer is not None:
                timer.cancel()
            connection.close()


def status():
    detected = engine_binary_detected()
    try:
        data = LocalOllama().request("GET", "/api/tags", deadline=time.monotonic() + STATUS_TIMEOUT)
        models, excluded = catalog(data)
        return result("success" if models else "no_model", available=bool(models), models=models,
                      detected=True, excluded=excluded)
    except AssistantError as error:
        if error.code == "connection_failed":
            return result("unavailable" if detected else "not_installed", detected=detected)
        return result("error", code=error.code, detected=detected)


def validate_prompt(prompt):
    if not isinstance(prompt, str):
        raise AssistantError("invalid_prompt")
    try:
        size = len(prompt.encode("utf-8"))
    except UnicodeError:
        raise AssistantError("invalid_prompt") from None
    if size > MAX_PROMPT_BYTES:
        raise AssistantError("prompt_too_large")
    if not prompt.strip() or any((ord(char) < 32 and char not in "\n\r\t") or ord(char) == 127 for char in prompt):
        raise AssistantError("invalid_prompt")


def read_prompt(stream):
    """Read only explicit stdin, with a byte bound and a deadline for pipes/TTYs."""
    reader = getattr(stream, "buffer", stream)
    try:
        descriptor = reader.fileno()
    except (AttributeError, io.UnsupportedOperation, OSError):
        # In-memory streams used by callers/tests have no blocking descriptor.
        data = reader.read(MAX_PROMPT_BYTES + 1)
    else:
        deadline = time.monotonic() + STDIN_TIMEOUT
        chunks, total = [], 0
        while total <= MAX_PROMPT_BYTES:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not select.select([descriptor], [], [], remaining)[0]:
                raise AssistantError("stdin_timeout")
            chunk = os.read(descriptor, min(4096, MAX_PROMPT_BYTES + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
        data = b"".join(chunks)
    if isinstance(data, str):
        prompt = data
    elif isinstance(data, bytes):
        if len(data) > MAX_PROMPT_BYTES:
            raise AssistantError("prompt_too_large")
        try:
            prompt = data.decode("utf-8")
        except UnicodeError:
            raise AssistantError("invalid_prompt") from None
    else:
        raise AssistantError("invalid_prompt")
    validate_prompt(prompt)
    return prompt


def chat(model, prompt, *, enable=False):
    if not enable:
        return result("disabled")
    submission_attempted = False
    try:
        validate_prompt(prompt)
        if not valid_model_name(model):
            raise AssistantError("invalid_model")
        deadline = time.monotonic() + CHAT_TIMEOUT
        client = LocalOllama()
        models, excluded = catalog(client.request("GET", "/api/tags", deadline=deadline))
        if not models:
            return result("no_model", enabled=True, detected=True, excluded=excluded)
        if model not in {item["name"] for item in models}:
            raise AssistantError("unknown_model")
        verify_model(client.request("POST", "/api/show", payload={"model": model, "verbose": False}, deadline=deadline))
        submission_attempted = True
        data = client.request("POST", "/api/chat", deadline=deadline, max_bytes=MAX_RESPONSE_BYTES,
                              payload={"model": model, "stream": False, "think": False, "keep_alive": 0,
                                       "messages": [{"role": "user", "content": prompt}],
                                       "options": {"num_predict": MAX_OUTPUT_TOKENS, "num_ctx": 4096}})
        if has_remote_metadata(data):
            raise AssistantError("remote_model_denied")
        message = data.get("message")
        if not isinstance(message, dict):
            raise AssistantError("invalid_response")
        if message.get("tool_calls"):
            raise AssistantError("tool_call_denied")
        content = message.get("content")
        if (data.get("done") is not True or data.get("model") != model
                or message.get("role") != "assistant" or not isinstance(content, str)
                or not content.strip()):
            raise AssistantError("invalid_response")
        try:
            if len(content.encode("utf-8")) > MAX_RESPONSE_BYTES:
                raise AssistantError("response_too_large")
        except UnicodeError:
            raise AssistantError("invalid_response") from None
        finish_reason = data.get("done_reason")
        if finish_reason not in (None, "stop", "length", "load", "unload"):
            finish_reason = "unknown"
        return result("success", available=True, enabled=True, response=content, model=model,
                      detected=True, finish_reason=finish_reason, submission_attempted=True)
    except AssistantError as error:
        if error.code == "connection_failed":
            detected = engine_binary_detected()
            return result("unavailable" if detected or submission_attempted else "not_installed",
                          enabled=True, detected=detected or submission_attempted, submission_attempted=submission_attempted)
        return result("error", code=error.code, enabled=True, submission_attempted=submission_attempted)


class JsonParser(argparse.ArgumentParser):
    def error(self, _message):
        # argparse's default error echoes raw argv, potentially including user text.
        raise AssistantError("invalid_arguments")


def main(argv=None):
    parser = JsonParser(description="Assistente testuale locale opzionale. Nessuna installazione o inferenza automatica.")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("status", help="Verifica il solo motore locale, senza inferenza.")
    commands.add_parser("models", aliases=["list"], help="Elenca candidati locali compatibili, senza caricarli.")
    conversation = commands.add_parser("chat", help="Invia una singola domanda esplicita, senza cronologia.")
    conversation.add_argument("--model", required=True)
    conversation.add_argument("--enable", action="store_true", help="Consenso esplicito per questo invio.")
    conversation.add_argument("--stdin", action="store_true", help="Leggi il testo da stdin UTF-8 (massimo 8192 byte).")
    command = None
    try:
        args = parser.parse_args(argv)
        command = args.command
        if command in ("status", "models", "list"):
            output = status()
        elif command == "chat":
            if not args.enable:
                output = result("disabled")
            elif not args.stdin:
                raise AssistantError("invalid_arguments")
            elif not valid_model_name(args.model):
                raise AssistantError("invalid_model")
            else:
                output = chat(args.model, read_prompt(sys.stdin), enable=True)
        else:
            # Running without arguments is safe and does not contact the engine.
            output = result("disabled")
    except AssistantError as error:
        output = result("error", code=error.code)
    except KeyboardInterrupt:
        output = result("error", code="cancelled")
    except (OSError, UnicodeError, ValueError):
        output = result("error", code="internal_error")
    try:
        print(json.dumps(output, ensure_ascii=True, allow_nan=False, separators=(",", ":")))
    except BrokenPipeError:
        return 1
    if command in ("status", "models", "list") and output["state"] != "error":
        return 0
    return 0 if output["state"] in ("success", "disabled") else 1


if __name__ == "__main__":
    sys.exit(main())
