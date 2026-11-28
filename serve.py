"""Café LAN server: Speisekarte, Theke, Kasse und Bestell-API."""
from __future__ import annotations

import json
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent
PORT = 8753
ORDERS_PATH = ROOT / "orders.json"
ORDERS: list[dict] = []
NEXT_NO = 1
LOCK = threading.Lock()


def _load_orders() -> None:
    global ORDERS, NEXT_NO
    if not ORDERS_PATH.exists():
        ORDERS = []
        NEXT_NO = 1
        return
    try:
        data = json.loads(ORDERS_PATH.read_text(encoding="utf-8"))
        ORDERS = data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        ORDERS = []
    nos = [int(order.get("no") or 0) for order in ORDERS]
    NEXT_NO = max(nos, default=0) + 1


def _save_orders() -> None:
    ORDERS_PATH.write_text(
        json.dumps(ORDERS, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


_load_orders()


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".woff2": "font/woff2",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        if self.path.startswith("/api/orders"):
            self._json(200, ORDERS)
            return
        super().do_GET()

    def do_POST(self):
        if self.path.rstrip("/") == "/api/orders":
            body = self._body()
            if not isinstance(body, dict):
                self.send_error(400, "Bestellung ungültig")
                return
            with LOCK:
                global NEXT_NO
                body.setdefault("id", f"o{int(__import__('time').time() * 1000)}")
                body.setdefault("status", "neu")
                body.setdefault("created", __import__("datetime").datetime.now().isoformat(timespec="seconds"))
                incoming = int(body.get("no") or 0)
                if incoming >= NEXT_NO:
                    NEXT_NO = incoming + 1
                elif not incoming:
                    body["no"] = NEXT_NO
                    NEXT_NO += 1
                ORDERS.insert(0, body)
                del ORDERS[200:]
                _save_orders()
            self._json(201, body)
            return
        if self.path.rstrip("/") == "/api/karte":
            self._save_karte()
            return
        self.send_error(404)

    def do_PUT(self):
        if self.path.rstrip("/") != "/api/karte":
            self.send_error(404)
            return
        self._save_karte()

    def _save_karte(self):
        body = self._body()
        if not isinstance(body, dict) or "items" not in body:
            self.send_error(400, "karte.json ungültig")
            return
        path = ROOT / "karte.json"
        with LOCK:
            path.write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        self._json(200, {"ok": True, "items": len(body.get("items") or [])})

    def do_PATCH(self):
        prefix = "/api/orders/"
        if not self.path.startswith(prefix):
            self.send_error(404)
            return
        order_id = unquote(self.path[len(prefix) :].split("?", 1)[0])
        body = self._body()
        if not isinstance(body, dict):
            self.send_error(400, "Patch ungültig")
            return
        with LOCK:
            for index, order in enumerate(ORDERS):
                if order.get("id") == order_id:
                    ORDERS[index] = {**order, **body}
                    _save_orders()
                    self._json(200, ORDERS[index])
                    return
        self.send_error(404)

    def _body(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode("utf-8") or "{}")

    def _json(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        print("[%s] %s" % (self.log_date_time_string(), fmt % args), flush=True)


class Server(ThreadingHTTPServer):
    allow_reuse_address = True


if __name__ == "__main__":
    server = Server(("0.0.0.0", PORT), Handler)
    print(f"Speisekarte: http://127.0.0.1:{PORT}/", flush=True)
    print(f"Theke:       http://127.0.0.1:{PORT}/theke.html", flush=True)
    print(f"Kasse:       http://127.0.0.1:{PORT}/kasse.html", flush=True)
    print(f"Editor:      http://127.0.0.1:{PORT}/editor.html", flush=True)
    print(f"QR:          http://127.0.0.1:{PORT}/qr.html", flush=True)
    print(f"Orders:      {ORDERS_PATH.name} · nächster Bon {NEXT_NO}", flush=True)
    print("API:         /api/orders + /api/karte", flush=True)
    server.serve_forever()
