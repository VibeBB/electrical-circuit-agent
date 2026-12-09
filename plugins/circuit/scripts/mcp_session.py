"""Persistent stdio client for Docker MCP workers."""

from __future__ import annotations

import json
import os
import select
import subprocess
import time
from typing import Any, cast


class MCPSession:
    def __init__(self, argv: list[str]) -> None:
        self.process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.buffer = bytearray()
        self.request_id = 0
        try:
            self.request(
                "initialize",
                {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "circuit-broker", "version": "1"},
                },
            )
            self._send({"method": "notifications/initialized"})
        except BaseException:
            self.close()
            raise

    def _send(self, message: dict[str, object]) -> None:
        stream = self.process.stdin
        assert stream is not None
        stream.write(json.dumps({"jsonrpc": "2.0", **message}).encode() + b"\n")
        stream.flush()

    def request(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        stream = self.process.stdout
        assert stream is not None
        self.request_id += 1
        self._send({"id": self.request_id, "method": method, "params": params})
        deadline = time.monotonic() + 900
        while (remaining := deadline - time.monotonic()) > 0:
            if (end := self.buffer.find(b"\n")) < 0:
                if not select.select([stream], [], [], remaining)[0]:
                    break
                data = os.read(stream.fileno(), 65536)
                if not data:
                    raise RuntimeError("MCP worker closed its output")
                self.buffer.extend(data)
                continue
            message: object = json.loads(self.buffer[:end])
            del self.buffer[: end + 1]
            if not isinstance(message, dict):
                raise RuntimeError("invalid MCP worker response")
            response = cast(dict[str, Any], message)
            if response.get("id") == self.request_id:
                result: object = response.get("result")
                if not isinstance(result, dict):
                    raise RuntimeError(str(response.get("error", "invalid MCP worker result")))
                return cast(dict[str, Any], result)
        raise RuntimeError("MCP worker exceeded its 900-second deadline")

    def close(self) -> None:
        if self.process.stdin is not None:
            self.process.stdin.close()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        if self.process.stdout is not None:
            self.process.stdout.close()
