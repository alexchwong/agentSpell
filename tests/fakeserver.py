"""Scripted OpenAI-compatible Chat Completions server for deterministic API-route tests."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def text_reply(text, finish="stop", usage=(10, 5)):
    return {"id": "r", "model": "fake", "choices": [{"index": 0, "message": {"role": "assistant", "content": text},
            "finish_reason": finish}],
            "usage": None if usage is None else {"prompt_tokens": usage[0], "completion_tokens": usage[1],
                                                 "total_tokens": usage[0] + usage[1]}}


def tool_reply(calls, text=None, finish="tool_calls", usage=(10, 5)):
    tcs = [{"id": cid, "type": "function", "function": {"name": name, "arguments": args if isinstance(args, str) else json.dumps(args)}}
           for cid, name, args in calls]
    return {"id": "r", "model": "fake", "choices": [{"index": 0, "message": {"role": "assistant", "content": text,
            "tool_calls": tcs}, "finish_reason": finish}],
            "usage": None if usage is None else {"prompt_tokens": usage[0], "completion_tokens": usage[1],
                                                 "total_tokens": usage[0] + usage[1]}}


class FakeServer:
    def __init__(self, script):
        self.script = list(script)
        self.requests: list[dict] = []
        self.block = None  # threading.Event to hold a response
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                n = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(n))
                outer.requests.append(body)
                if outer.block is not None:
                    outer.block.wait(10)
                if not outer.script:
                    resp, status = {"error": {"message": "script exhausted"}}, 500
                else:
                    item = outer.script.pop(0)
                    resp, status = (item if isinstance(item, tuple) else (item, 200))
                data = json.dumps(resp).encode()
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    @property
    def url(self):
        return f"http://127.0.0.1:{self.httpd.server_address[1]}/v1"

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *a):
        if self.block is not None:
            self.block.set()
        self.httpd.shutdown()
        self.httpd.server_close()
