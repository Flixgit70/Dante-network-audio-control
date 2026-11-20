#!/usr/bin/env python3
"""Serve the NetAudio web UI with four in-memory demo devices."""

from __future__ import annotations

import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
WEBAPP = ROOT / "packages/netaudio/src/netaudio/daemon/http/webapp"
CHANNELS = 16
LOCK = threading.RLock()
CLIENTS: list[object] = []


def make_device(name: str, suffix: str) -> dict:
    def channels(prefix: str) -> dict:
        return {
            str(number): {
                "name": f"{prefix} {number:02d}",
                "can_rename": True,
                "can_subscribe_self": False,
            }
            for number in range(1, CHANNELS + 1)
        }

    return {
        "name": name,
        "server_name": f"{name}.{suffix}",
        "online": True,
        "availability_state": "online",
        "active_latency_ms": 1.0,
        "sample_rate": 48000,
        "encoding": "24 bit",
        "channels": {
            "receivers": channels("Input"),
            "transmitters": channels("Output"),
        },
        "subscriptions": [],
    }


DEVICES = {
    device["server_name"]: device
    for device in [
        make_device("Demo Stagebox", "dummy.local."),
        make_device("Demo Console", "dummy.local."),
        make_device("Demo Recorder", "dummy.local."),
        make_device("Demo Playback", "dummy.local."),
    ]
}


def snapshot() -> dict:
    with LOCK:
        return {"event": "snapshot", "devices": DEVICES}


class DemoHandler(BaseHTTPRequestHandler):
    server_version = "NetAudioDemo/1.0"

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"{self.address_string()} - {fmt % args}")

    def send_json(self, payload: object, status: int = 200) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json(self) -> dict:
        return json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/events":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            with LOCK:
                CLIENTS.append(self)
            try:
                self.wfile.write(f"data: {json.dumps(snapshot())}\n\n".encode())
                self.wfile.flush()
                while True:
                    threading.Event().wait(15)
                    self.wfile.write(b": keepalive\n\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                with LOCK:
                    if self in CLIENTS:
                        CLIENTS.remove(self)
            return
        if path == "/devices":
            return self.send_json(DEVICES)
        if path == "/settings":
            return self.send_json({"interfaces": []})
        if path == "/issues":
            return self.send_json({"schema_version": 1, "count": 0, "active_count": 0, "issues": []})
        if path == "/event-journal":
            return self.send_json({"schema_version": 1, "retention_limit": 1000, "count": 0, "events": []})

        relative = "index.html" if path in ("", "/") or not Path(path).suffix else path.lstrip("/")
        target = (WEBAPP / relative).resolve()
        if not target.is_relative_to(WEBAPP.resolve()) or not target.is_file():
            return self.send_error(404)
        content_type = {
            ".html": "text/html; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".svg": "image/svg+xml",
            ".json": "application/json",
        }.get(target.suffix, "application/octet-stream")
        body = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        body = self.read_json()
        if path in ("/subscribe", "/unsubscribe"):
            with LOCK:
                device = next(
                    (d for d in DEVICES.values() if body.get("rx_device") in (d["name"], d["server_name"])), None
                )
                if device is None:
                    return self.send_json({"error": "Unknown demo receiver"}, 404)
                number = int(body["rx_channel"])
                device["subscriptions"] = [s for s in device["subscriptions"] if int(s["rx_channel_number"]) != number]
                if path == "/subscribe":
                    tx_device = next(
                        (d for d in DEVICES.values() if body.get("tx_device") in (d["name"], d["server_name"])), None
                    )
                    if tx_device is None:
                        return self.send_json({"error": "Unknown demo transmitter"}, 404)
                    tx_channel = next(
                        (
                            channel
                            for channel in tx_device["channels"]["transmitters"].values()
                            if body["tx_channel"] in (channel["name"], str(channel.get("number", "")))
                        ),
                        None,
                    )
                    if tx_channel is None:
                        tx_channel = next(
                            (
                                channel
                                for number, channel in tx_device["channels"]["transmitters"].items()
                                if body["tx_channel"] == number
                            ),
                            None,
                        )
                    if tx_channel is None:
                        return self.send_json({"error": "Unknown demo transmitter channel"}, 404)
                    device["subscriptions"].append(
                        {
                            "rx_channel_number": number,
                            "rx_channel": device["channels"]["receivers"][str(number)]["name"],
                            "tx_device": tx_device["name"],
                            "tx_channel": tx_channel["name"],
                            "status": {"severity": "ok", "state": "subscribed"},
                        }
                    )
            self.send_json({"ok": True})
            self.publish_snapshot()
            return
        self.send_json({"ok": True})

    def publish_snapshot(self) -> None:
        event = f"data: {json.dumps(snapshot())}\n\n".encode()
        with LOCK:
            clients = list(CLIENTS)
        for client in clients:
            try:
                client.wfile.write(event)
                client.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                with LOCK:
                    if client in CLIENTS:
                        CLIENTS.remove(client)


if __name__ == "__main__":
    address = ("127.0.0.1", 8765)
    server = ThreadingHTTPServer(address, DemoHandler)
    print(f"NetAudio demo: http://{address[0]}:{address[1]}/routing")
    threading.Timer(0.8, lambda: webbrowser.open(f"http://{address[0]}:{address[1]}/routing")).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nNetAudio demo stopped.")
    finally:
        server.server_close()
