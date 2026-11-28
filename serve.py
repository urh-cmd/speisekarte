"""Café LAN server: Speisekarte, Theke, Kasse und Bestell-API."""
from __future__ import annotations

import json
import threading
from collections import defaultdict
from datetime import datetime, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

ROOT = Path(__file__).resolve().parent
PORT = 8753
ORDERS_PATH = ROOT / "orders.json"
ORDERS: list[dict] = []
NEXT_NO = 1
LOCK = threading.Lock()
KEEP_DAYS = 365


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", ""))
    except ValueError:
        return None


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


def _prune_locked() -> None:
    """Drop very old paid orders; keep open ones."""
    cutoff = datetime.now() - timedelta(days=KEEP_DAYS)
    kept: list[dict] = []
    for order in ORDERS:
        status = order.get("status")
        if status not in ("paid",):
            kept.append(order)
            continue
        stamp = _parse_dt(order.get("paidAt") or order.get("created"))
        if stamp is None or stamp >= cutoff:
            kept.append(order)
    ORDERS[:] = kept


def _in_range(order: dict, start: datetime | None, end: datetime | None) -> bool:
    stamp = _parse_dt(order.get("created"))
    if stamp is None:
        return False
    if start and stamp < start:
        return False
    if end and stamp > end:
        return False
    return True


def _stats(start: datetime | None, end: datetime | None) -> dict:
    selected = [order for order in ORDERS if _in_range(order, start, end)]
    paid = [order for order in selected if order.get("status") == "paid"]
    open_orders = [order for order in selected if order.get("status") != "paid"]

    revenue = sum(int(order.get("total") or 0) for order in paid)
    ordered = sum(int(order.get("total") or 0) for order in selected)
    by_hour: dict[int, dict] = defaultdict(lambda: {"orders": 0, "revenue": 0})
    by_day: dict[str, dict] = defaultdict(lambda: {"orders": 0, "revenue": 0, "paid": 0})
    by_table: dict[str, dict] = defaultdict(lambda: {"orders": 0, "revenue": 0})
    items: dict[str, dict] = defaultdict(lambda: {"qty": 0, "revenue": 0})
    status_counts: dict[str, int] = defaultdict(int)

    for order in selected:
        status = str(order.get("status") or "neu")
        status_counts[status] += 1
        stamp = _parse_dt(order.get("created"))
        total = int(order.get("total") or 0)
        table = str(order.get("table") or "?")
        is_paid = status == "paid"

        if stamp:
            hour_bucket = by_hour[stamp.hour]
            hour_bucket["orders"] += 1
            if is_paid:
                hour_bucket["revenue"] += total
            day_key = stamp.date().isoformat()
            day_bucket = by_day[day_key]
            day_bucket["orders"] += 1
            if is_paid:
                day_bucket["revenue"] += total
                day_bucket["paid"] += 1

        table_bucket = by_table[table]
        table_bucket["orders"] += 1
        if is_paid:
            table_bucket["revenue"] += total

        for line in order.get("lines") or []:
            name = str(line.get("name") or "—")
            qty = int(line.get("qty") or 0)
            amount = int(line.get("amount") or 0)
            items[name]["qty"] += qty
            if is_paid:
                items[name]["revenue"] += amount

    top_items = sorted(
        [{"name": name, **vals} for name, vals in items.items()],
        key=lambda row: (-row["qty"], -row["revenue"]),
    )[:15]

    return {
        "from": start.isoformat(timespec="seconds") if start else None,
        "to": end.isoformat(timespec="seconds") if end else None,
        "orders": len(selected),
        "paidOrders": len(paid),
        "openOrders": len(open_orders),
        "revenue": revenue,
        "orderedTotal": ordered,
        "avgBon": int(round(revenue / len(paid))) if paid else 0,
        "byHour": [
            {"hour": hour, "orders": by_hour[hour]["orders"], "revenue": by_hour[hour]["revenue"]}
            for hour in range(24)
            if hour in by_hour
        ],
        "byDay": [
            {"day": day, **by_day[day]}
            for day in sorted(by_day.keys())
        ],
        "byTable": sorted(
            [{"table": table, **vals} for table, vals in by_table.items()],
            key=lambda row: (-row["revenue"], -row["orders"], str(row["table"])),
        ),
        "topItems": top_items,
        "byStatus": dict(status_counts),
    }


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
        parsed = urlparse(self.path)
        if parsed.path.rstrip("/") == "/api/stats":
            query = parse_qs(parsed.query)
            start = _parse_dt((query.get("from") or [None])[0])
            end = _parse_dt((query.get("to") or [None])[0])
            if end and end.hour == 0 and end.minute == 0 and end.second == 0 and "T" not in ((query.get("to") or [""])[0] or ""):
                end = end.replace(hour=23, minute=59, second=59)
            with LOCK:
                payload = _stats(start, end)
            self._json(200, payload)
            return
        if parsed.path.startswith("/api/orders"):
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
                body.setdefault("id", f"o{int(datetime.now().timestamp() * 1000)}")
                body.setdefault("status", "neu")
                body.setdefault("created", _now())
                incoming = int(body.get("no") or 0)
                if incoming >= NEXT_NO:
                    NEXT_NO = incoming + 1
                elif not incoming:
                    body["no"] = NEXT_NO
                    NEXT_NO += 1
                ORDERS.insert(0, body)
                _prune_locked()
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
                    merged = {**order, **body, "updated": _now()}
                    status = merged.get("status")
                    if status == "done" and not merged.get("doneAt"):
                        merged["doneAt"] = _now()
                    if status == "paid" and not merged.get("paidAt"):
                        merged["paidAt"] = _now()
                    ORDERS[index] = merged
                    _prune_locked()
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
    print(f"Auswertung:  http://127.0.0.1:{PORT}/auswertung.html", flush=True)
    print(f"QR:          http://127.0.0.1:{PORT}/qr.html", flush=True)
    print(f"Orders:      {ORDERS_PATH.name} · nächster Bon {NEXT_NO} · {KEEP_DAYS} Tage Historie", flush=True)
    print("API:         /api/orders + /api/stats + /api/karte", flush=True)
    server.serve_forever()
