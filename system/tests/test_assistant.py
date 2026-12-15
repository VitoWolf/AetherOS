"""Local HTTP fixtures exercise opt-in, endpoint policy, bounds and data minimization.

No Ollama engine/model is needed. No model inference or external request is made.
"""

from contextlib import contextmanager
import copy
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import io
import json
from pathlib import Path
import socket
import threading
import time
import unittest
from unittest import mock


SPEC = importlib.util.spec_from_file_location("aether_assistant", Path(__file__).resolve().parents[1] / "aether_assistant.py")
assistant = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(assistant)
REAL_CONNECTION = http.client.HTTPConnection
NAME = "qwen2.5:0.5b"
LOCAL_MODEL = {"name": NAME, "model": NAME, "size": 500000000, "digest": "a" * 64,
               "details": {"format": "gguf", "parameter_size": "494M", "quantization_level": "Q4_K_M"}}
LOCAL_SHOW = {"details": {"format": "gguf"}, "model_info": {"general.architecture": "qwen2"},
              "capabilities": ["completion"]}
LOCAL_REPLY = {"model": NAME, "done": True, "done_reason": "stop",
               "message": {"role": "assistant", "content": "Risposta di prova, senza inferenza reale."}}


class LocalServer:
    def __init__(self, routes=None):
        self.requests = []
        self.connections = []
        self.routes = {"/api/tags": {"models": [copy.deepcopy(LOCAL_MODEL)]},
                       "/api/show": copy.deepcopy(LOCAL_SHOW), "/api/chat": copy.deepcopy(LOCAL_REPLY)}
        self.routes.update(routes or {})
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_GET(self):
                self.respond()

            def do_POST(self):
                self.respond()

            def log_message(self, _format, *_args):
                pass

            def respond(self):
                request_body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                owner.requests.append({"path": self.path, "method": self.command,
                                       "body": request_body, "headers": dict(self.headers)})
                route = owner.routes.get(self.path, (404, {}, b""))
                if callable(route):
                    route(self)
                    return
                if isinstance(route, dict):
                    status, headers, body = 200, {}, json.dumps(route, ensure_ascii=True).encode("utf-8")
                else:
                    status, headers, body = route
                self.send_response(status)
                self.send_header("Content-Type", headers.pop("Content-Type", "application/json"))
                if "Content-Length" not in headers:
                    self.send_header("Content-Length", str(len(body)))
                for key, value in headers.items():
                    self.send_header(key, value)
                self.end_headers()
                try:
                    self.wfile.write(body)
                    self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)

    def __enter__(self):
        self.thread.start()

        def fixed_loopback(host, port, timeout):
            self.connections.append((host, port))
            if host != "127.0.0.1" or port != 11434:
                raise AssertionError("Production code requested a configurable or nonlocal endpoint")
            return REAL_CONNECTION("127.0.0.1", self.server.server_port, timeout=timeout)

        self.patch = mock.patch.object(assistant.http.client, "HTTPConnection", side_effect=fixed_loopback)
        self.patch.start()
        return self

    def __exit__(self, *_args):
        self.patch.stop()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=1)


def run_cli(arguments, stdin=None):
    with mock.patch.object(assistant.sys, "stdout", new_callable=io.StringIO) as output, \
            mock.patch.object(assistant.sys, "stdin", stdin if stdin is not None else io.BytesIO()):
        exit_code = assistant.main(arguments)
        raw = output.getvalue()
    return exit_code, json.loads(raw)


class AssistantOptInTests(unittest.TestCase):
    def test_default_is_disabled_without_io(self):
        with mock.patch.object(assistant.LocalOllama, "request") as network, \
                mock.patch.object(assistant, "read_prompt") as read:
            code, data = run_cli([])
        self.assertEqual((code, data["state"], data["enabled"]), (0, "disabled", False))
        network.assert_not_called()
        read.assert_not_called()

    def test_chat_without_enable_does_not_read_prompt_or_contact_engine(self):
        with mock.patch.object(assistant.LocalOllama, "request") as network, \
                mock.patch.object(assistant, "read_prompt") as read:
            _, data = run_cli(["chat", "--model", NAME, "--stdin"])
        self.assertEqual(data["state"], "disabled")
        network.assert_not_called()
        read.assert_not_called()

    def test_direct_chat_requires_opt_in_too(self):
        with mock.patch.object(assistant.LocalOllama, "request") as network:
            self.assertEqual(assistant.chat(NAME, "test")["state"], "disabled")
        network.assert_not_called()

    def test_cli_accepts_stdin_only_and_never_echoes_unknown_arguments(self):
        private = "PRIVATE-ARGUMENT-DO-NOT-ECHO"
        with mock.patch.object(assistant.LocalOllama, "request") as network:
            code, data = run_cli(["chat", "--model", NAME, "--enable", "--prompt", private])
        self.assertEqual(code, 1)
        self.assertEqual(data["error"]["code"], "invalid_arguments")
        self.assertNotIn(private, json.dumps(data))
        network.assert_not_called()

    def test_missing_stdin_flag_is_an_error(self):
        with mock.patch.object(assistant, "read_prompt") as read:
            code, data = run_cli(["chat", "--model", NAME, "--enable"])
        self.assertEqual((code, data["error"]["code"]), (1, "invalid_arguments"))
        read.assert_not_called()

    def test_missing_engine_is_explicit_and_probing_does_not_install_it(self):
        with mock.patch.object(assistant, "engine_binary_detected", return_value=False), \
                mock.patch.object(assistant.LocalOllama, "request", side_effect=assistant.AssistantError("connection_failed")):
            code, data = run_cli(["status"])
        self.assertEqual((code, data["state"], data["engine_detected"]), (0, "not_installed", False))
        self.assertFalse(data["capabilities"]["model_downloads"])

    def test_installed_but_offline_engine_is_unavailable(self):
        with mock.patch.object(assistant, "engine_binary_detected", return_value=True), \
                mock.patch.object(assistant.LocalOllama, "request", side_effect=assistant.AssistantError("connection_failed")):
            self.assertEqual(assistant.status()["state"], "unavailable")


class AssistantHTTPTests(unittest.TestCase):
    def test_status_and_list_only_fetch_metadata_never_load_or_chat(self):
        with LocalServer() as server:
            for command in ("status", "models", "list"):
                code, data = run_cli([command])
                self.assertEqual((code, data["state"], data["available"]), (0, "success", True))
                self.assertFalse(data["enabled"])
                self.assertEqual(data["models"][0]["name"], NAME)
            self.assertEqual([request["path"] for request in server.requests], ["/api/tags"] * 3)

    def test_empty_model_catalog_is_clear_and_no_download_is_attempted(self):
        with LocalServer({"/api/tags": {"models": []}}) as server:
            data = assistant.status()
            self.assertEqual(data["state"], "no_model")
            self.assertFalse(data["available"])
            self.assertEqual(len(server.requests), 1)

    def test_successful_chat_sends_only_explicit_text_with_no_tools_history_or_secrets(self):
        private = "ENVIRONMENT-SECRET-DO-NOT-SEND"
        prompt = "Spiega questa frase: <script>non è codice</script>."
        with mock.patch.dict(assistant.os.environ, {"OLLAMA_HOST": "https://evil.invalid", "HTTP_PROXY": "http://evil.invalid", "HTTPS_PROXY": "http://evil.invalid", "SECRET_KEY": private}), \
                LocalServer() as server:
            code, data = run_cli(["chat", "--model", NAME, "--enable", "--stdin"], io.BytesIO(prompt.encode()))
            self.assertEqual((code, data["state"]), (0, "success"))
            self.assertEqual([entry["path"] for entry in server.requests], ["/api/tags", "/api/show", "/api/chat"])
            body = json.loads(server.requests[-1]["body"])
            self.assertEqual(body["messages"], [{"role": "user", "content": prompt}])
            self.assertEqual(set(body), {"model", "stream", "think", "keep_alive", "messages", "options"})
            self.assertEqual(body["keep_alive"], 0)
            self.assertFalse(body["stream"])
            self.assertFalse(body["think"])
            self.assertEqual(body["options"]["num_predict"], assistant.MAX_OUTPUT_TOKENS)
            self.assertNotIn(private, repr(server.requests))
            self.assertNotIn("evil.invalid", repr(server.requests))
            self.assertTrue(all(host == "127.0.0.1" and port == 11434 for host, port in server.connections))
            self.assertTrue(data["prompt_submission_attempted"])
            self.assertNotIn(prompt, json.dumps(data))

    def test_chat_does_not_carry_history_into_a_second_request(self):
        with LocalServer() as server:
            assistant.chat(NAME, "Prima domanda privata", enable=True)
            assistant.chat(NAME, "Seconda domanda", enable=True)
            bodies = [json.loads(item["body"]) for item in server.requests if item["path"] == "/api/chat"]
        self.assertEqual(len(bodies), 2)
        self.assertEqual(bodies[1]["messages"], [{"role": "user", "content": "Seconda domanda"}])

    def test_remote_urls_and_unlisted_endpoints_are_rejected_before_connection(self):
        with LocalServer() as server:
            for path in ("https://evil.invalid/api/chat", "http://127.0.0.1:11435/api/chat", "//evil.invalid/api/chat", "/api/pull", "/api/create", "/api/chat?host=evil", "/api/../chat"):
                with self.subTest(path=path), self.assertRaises(assistant.AssistantError) as error:
                    assistant.LocalOllama().request("POST", path, payload={}, deadline=time.monotonic() + 1)
                self.assertEqual(error.exception.code, "endpoint_denied")
            self.assertEqual(server.connections, [])

    def test_redirects_including_local_redirects_are_never_followed(self):
        for location in ("https://evil.invalid/collect", "http://127.0.0.1:11434/api/chat", "/api/tags"):
            with self.subTest(location=location), LocalServer({"/api/tags": (307, {"Location": location}, b"")}) as server:
                data = assistant.status()
                self.assertEqual(data["error"]["code"], "redirect_denied")
                self.assertEqual(len(server.requests), 1)

    def test_redirect_from_chat_does_not_resend_prompt(self):
        with LocalServer({"/api/chat": (302, {"Location": "https://evil.invalid"}, b"")}) as server:
            data = assistant.chat(NAME, "private question", enable=True)
            self.assertEqual(data["error"]["code"], "redirect_denied")
            self.assertEqual(len(server.requests), 3)
            self.assertTrue(data["prompt_submission_attempted"])

    def test_remote_models_are_excluded_even_when_using_an_ordinary_local_name(self):
        remote = copy.deepcopy(LOCAL_MODEL)
        remote["remote_host"] = "https://ollama.com"
        with LocalServer({"/api/tags": {"models": [remote]}}) as server:
            data = assistant.chat(NAME, "private question", enable=True)
            self.assertEqual(data["state"], "no_model")
            self.assertEqual(data["excluded_models"], 1)
            self.assertEqual(len(server.requests), 1)
            self.assertFalse(data["prompt_submission_attempted"])

    def test_show_remote_metadata_blocks_prompt_before_chat(self):
        for key in ("remote_host", "remote_model", "remote_url"):
            remote = {**LOCAL_SHOW, key: "remote-value"}
            with self.subTest(key=key), LocalServer({"/api/show": remote}) as server:
                data = assistant.chat(NAME, "private question", enable=True)
                self.assertEqual(data["error"]["code"], "remote_model_denied")
                self.assertEqual(len(server.requests), 2)
                self.assertNotIn("private question", repr(server.requests))

    def test_unknown_and_malicious_model_names_never_reach_chat(self):
        for name in ("https://evil.invalid/model", "../model", "model:cloud", "gpt-oss:20b-cloud", "model%2fcloud", "model\nX-Test: secret", "model@sha256:abcd"):
            with self.subTest(name=name), LocalServer() as server:
                data = assistant.chat(name, "private question", enable=True)
                self.assertEqual(data["error"]["code"], "invalid_model")
                self.assertEqual(server.requests, [])
        with LocalServer() as server:
            data = assistant.chat("missing:latest", "private question", enable=True)
            self.assertEqual(data["error"]["code"], "unknown_model")
            self.assertEqual(len(server.requests), 1)

    def test_incomplete_or_embedding_only_model_metadata_blocks_inference(self):
        variants = [dict(LOCAL_SHOW, capabilities=["embedding"]), dict(LOCAL_SHOW, model_info={}),
                    dict(LOCAL_SHOW, details={"format": "unknown"}), {"details": {"format": "gguf"}}]
        for metadata in variants:
            with self.subTest(metadata=metadata), LocalServer({"/api/show": metadata}) as server:
                data = assistant.chat(NAME, "private question", enable=True)
                self.assertEqual(data["error"]["code"], "unsupported_model")
                self.assertEqual(len(server.requests), 2)

    def test_model_errors_never_export_the_raw_server_body(self):
        secret = b'{"error":"PRIVATE-RAW-SERVER-ERROR"}'
        with LocalServer({"/api/chat": (500, {}, secret)}) as server:
            data = assistant.chat(NAME, "private question", enable=True)
            self.assertEqual(data["error"]["code"], "http_error")
            self.assertNotIn("PRIVATE-RAW", json.dumps(data))

    def test_tool_calls_are_rejected_without_execution(self):
        reply = copy.deepcopy(LOCAL_REPLY)
        reply["message"]["tool_calls"] = [{"function": {"name": "run_shell", "arguments": {"command": "do not run"}}}]
        with LocalServer({"/api/chat": reply}) as server:
            data = assistant.chat(NAME, "test", enable=True)
            self.assertEqual(data["error"]["code"], "tool_call_denied")
            self.assertIsNone(data["response"])
            self.assertEqual(len(server.requests), 3)

    def test_ai_html_or_command_text_is_returned_only_as_inert_text(self):
        text = '<script>alert("test")</script>\n$(do-not-execute)'
        reply = copy.deepcopy(LOCAL_REPLY)
        reply["message"]["content"] = text
        with LocalServer({"/api/chat": reply}):
            data = assistant.chat(NAME, "test", enable=True)
        self.assertEqual(data["response"], text)
        self.assertFalse(data["capabilities"]["command_execution"])
        self.assertNotIn("actions", data)

    def test_malformed_json_wrong_types_and_nonfinite_data_are_rejected(self):
        for raw in (b"[]", b"not json", b'{"models":NaN}', b'{"models":[],"models":[]}', b'{"models":"bad"}', b'\xff'):
            with self.subTest(raw=raw), LocalServer({"/api/tags": (200, {}, raw)}):
                data = assistant.status()
                self.assertEqual(data["error"]["code"], "invalid_response")

    def test_protocol_rejects_non_json_compression_and_invalid_length(self):
        cases = [({"Content-Type": "text/html"}, b"{}"), ({"Content-Encoding": "gzip"}, b"{}"),
                 ({"Content-Length": "invalid"}, b"{}")]
        for headers, body in cases:
            with self.subTest(headers=headers), LocalServer({"/api/tags": (200, headers, body)}):
                self.assertEqual(assistant.status()["error"]["code"], "invalid_response")

    def test_declared_oversized_response_is_rejected_without_reading_it(self):
        with LocalServer({"/api/tags": (200, {"Content-Length": str(assistant.MAX_METADATA_BYTES + 1)}, b"")}):
            self.assertEqual(assistant.status()["error"]["code"], "response_too_large")

    def test_actual_oversized_chat_response_is_rejected(self):
        reply = copy.deepcopy(LOCAL_REPLY)
        reply["message"]["content"] = "x" * (assistant.MAX_RESPONSE_BYTES + 1)
        with LocalServer({"/api/chat": reply}):
            data = assistant.chat(NAME, "test", enable=True)
        self.assertEqual(data["error"]["code"], "response_too_large")
        self.assertIsNone(data["response"])

    def test_unframed_response_is_still_bounded(self):
        def send_large(handler):
            handler.send_response(200)
            handler.send_header("Content-Type", "application/json")
            handler.send_header("Connection", "close")
            handler.end_headers()
            handler.wfile.write(b"x" * (assistant.MAX_METADATA_BYTES + 1))
            handler.close_connection = True

        with LocalServer({"/api/tags": send_large}):
            self.assertEqual(assistant.status()["error"]["code"], "response_too_large")

    def test_absolute_deadline_stops_a_server_that_trickles_data(self):
        def trickle(handler):
            handler.send_response(200)
            handler.send_header("Content-Type", "application/json")
            handler.send_header("Connection", "close")
            handler.end_headers()
            try:
                for _ in range(20):
                    handler.wfile.write(b" ")
                    handler.wfile.flush()
                    time.sleep(0.02)
            except (BrokenPipeError, ConnectionResetError):
                pass
            handler.close_connection = True

        started = time.monotonic()
        with LocalServer({"/api/tags": trickle}), mock.patch.object(assistant, "STATUS_TIMEOUT", 0.09):
            data = assistant.status()
        self.assertEqual(data["error"]["code"], "timeout")
        self.assertLess(time.monotonic() - started, 1.0)

    def test_response_must_be_complete_and_match_the_selected_model(self):
        variants = [dict(LOCAL_REPLY, done=False), dict(LOCAL_REPLY, model="other:latest"),
                    dict(LOCAL_REPLY, message={"role": "assistant", "content": ""}),
                    dict(LOCAL_REPLY, message={"role": "assistant", "content": "\ud800"}),
                    dict(LOCAL_REPLY, remote_host="https://ollama.com")]
        for reply in variants:
            with self.subTest(reply=repr(reply)), LocalServer({"/api/chat": reply}):
                data = assistant.chat(NAME, "test", enable=True)
                self.assertEqual(data["state"], "error")
                self.assertIsNone(data["response"])


class AssistantInputTests(unittest.TestCase):
    def test_prompt_limit_counts_utf8_bytes_not_just_characters(self):
        for prompt in ("x" * (assistant.MAX_PROMPT_BYTES + 1), "é" * (assistant.MAX_PROMPT_BYTES // 2 + 1)):
            with self.subTest(length=len(prompt)), mock.patch.object(assistant.LocalOllama, "request") as network:
                data = assistant.chat(NAME, prompt, enable=True)
                self.assertEqual(data["error"]["code"], "prompt_too_large")
                network.assert_not_called()
        self.assertEqual(assistant.read_prompt(io.BytesIO(b"x" * assistant.MAX_PROMPT_BYTES)), "x" * assistant.MAX_PROMPT_BYTES)

    def test_stdin_bytes_bound_and_invalid_utf8_fail_before_network(self):
        for raw, code in ((b"x" * (assistant.MAX_PROMPT_BYTES + 1), "prompt_too_large"), (b"\xff", "invalid_prompt")):
            with self.subTest(code=code), mock.patch.object(assistant.LocalOllama, "request") as network:
                _, data = run_cli(["chat", "--model", NAME, "--enable", "--stdin"], io.BytesIO(raw))
                self.assertEqual(data["error"]["code"], code)
                network.assert_not_called()

    def test_empty_control_character_and_surrogate_prompts_are_rejected(self):
        for prompt in ("", " \n\t", "text\0", "text\x1b[31m", "text\x7f", "\ud800"):
            with self.subTest(prompt=repr(prompt)), mock.patch.object(assistant.LocalOllama, "request") as network:
                self.assertEqual(assistant.chat(NAME, prompt, enable=True)["error"]["code"], "invalid_prompt")
                network.assert_not_called()

    def test_catalog_filters_nonlocal_and_malformed_entries(self):
        invalid = [dict(LOCAL_MODEL, size=True), dict(LOCAL_MODEL, size=-1), dict(LOCAL_MODEL, digest="bad"),
                   dict(LOCAL_MODEL, remote_model="cloud-model"), dict(LOCAL_MODEL, name="evil:cloud"),
                   dict(LOCAL_MODEL, details={"format": "safetensors"})]
        models, excluded = assistant.catalog({"models": invalid + [LOCAL_MODEL]})
        self.assertEqual([model["name"] for model in models], [NAME])
        self.assertEqual(excluded, len(invalid))

    def test_catalog_duplicate_names_and_unbounded_counts_are_rejected(self):
        for models in ([LOCAL_MODEL, LOCAL_MODEL], [{}] * (assistant.MAX_MODELS + 1)):
            with self.assertRaises(assistant.AssistantError) as error:
                assistant.catalog({"models": models})
            self.assertEqual(error.exception.code, "invalid_response")

    def test_production_source_has_no_process_execution_file_content_reads_or_downloads(self):
        source = (Path(__file__).resolve().parents[1] / "aether_assistant.py").read_text()
        for token in ("import subprocess", "os.system(", "os.popen(", "read_text(", "read_bytes(", "/api/pull", "urllib", "OLLAMA_HOST", "getenv("):
            self.assertNotIn(token, source)


if __name__ == "__main__":
    unittest.main()
