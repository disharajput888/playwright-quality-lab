"""Local support desk demo with a small JSON API (no external services)."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from pathlib import Path

class TicketServer(ThreadingHTTPServer):
    daemon_threads = True
    def __init__(self, address):
        super().__init__(address, TicketHandler)
        self.tickets = []
        self.lock = Lock()

class TicketHandler(BaseHTTPRequestHandler):
    def log_message(self, *_): pass

    def reply(self, status, payload):
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def read_json(self):
        try:
            payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            return payload if isinstance(payload, dict) else {}
        except (ValueError, TypeError, UnicodeError):
            return {}

    def do_GET(self):
        if self.path == "/":
            data = Path(__file__).with_name("index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        elif self.path == "/api/tickets":
            with self.server.lock:
                self.reply(200, self.server.tickets)
        else:
            self.reply(404, {"error":"Not found"})

    def do_POST(self):
        if self.path != "/api/tickets":
            return self.reply(404, {"error":"Not found"})
        body = self.read_json()
        title, priority = body.get("title"), body.get("priority")
        if not isinstance(title, str) or not title.strip() or len(title.strip()) > 100:
            return self.reply(400, {"error":"Title must contain 1–100 characters"})
        if priority not in ("Low", "Medium", "High"):
            return self.reply(400, {"error":"Choose a valid priority"})
        with self.server.lock:
            ticket = {"id": len(self.server.tickets)+1, "title": title.strip(),
                      "priority": priority, "status": "Open"}
            self.server.tickets.append(ticket)
            self.reply(201, ticket)

    def do_PATCH(self):
        parts = self.path.split("/")
        if len(parts) != 4 or parts[1:3] != ["api","tickets"] or not parts[3].isdigit():
            return self.reply(404, {"error":"Not found"})
        status = self.read_json().get("status")
        if status not in ("Open", "Resolved"):
            return self.reply(400, {"error":"Invalid status"})
        with self.server.lock:
            for ticket in self.server.tickets:
                if ticket["id"] == int(parts[3]):
                    ticket["status"] = status
                    return self.reply(200, ticket)
        self.reply(404, {"error":"Ticket not found"})

if __name__ == "__main__":
    print("Support Desk: http://localhost:8000")
    TicketServer(("127.0.0.1", 8000)).serve_forever()
