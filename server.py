"""MediCore HMS web server and REST API (Python standard library only)."""

import datetime as dt
import hmac
import json
import os
import secrets
import sqlite3
from http.cookies import SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import database

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_BODY_BYTES = 100_000
SESSIONS = {}  # session id -> username (cleared when the server restarts)


class RequestHandler(SimpleHTTPRequestHandler):
    """Serves the static front end and the JSON API under /api/."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC_DIR), **kwargs)

    def log_message(self, format, *args):
        """Keep the console quiet."""

    # ---------- HTTP verbs ----------

    def do_GET(self):
        if urlparse(self.path).path.startswith("/api/"):
            self.handle_api("GET")
        else:
            super().do_GET()

    def do_POST(self):
        self.handle_api("POST")

    def do_PUT(self):
        self.handle_api("PUT")

    def do_DELETE(self):
        self.handle_api("DELETE")

    # ---------- Helpers ----------

    def send_json(self, payload, status=200, cookie=None):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def session_id(self):
        morsel = SimpleCookie(self.headers.get("Cookie", "")).get("sid")
        return morsel.value if morsel else None

    def read_json(self):
        # Requiring a JSON content type blocks cross-site form submissions.
        if not self.headers.get("Content-Type", "").startswith("application/json"):
            raise ValueError("JSON body required")
        length = int(self.headers.get("Content-Length", 0))
        if not 0 <= length <= MAX_BODY_BYTES:
            raise ValueError("Request body too large")
        return json.loads(self.rfile.read(length) or b"{}")

    # ---------- API ----------

    def handle_api(self, method):
        parts = urlparse(self.path).path.strip("/").split("/")[1:]
        resource = parts[0] if parts else ""
        connection = database.connect()
        try:
            if resource == "login" and method == "POST":
                self.login(connection)
            elif self.session_id() not in SESSIONS:
                self.send_json({"error": "Please sign in to continue."}, 401)
            elif resource == "logout" and method == "POST":
                SESSIONS.pop(self.session_id(), None)
                self.send_json({"ok": True})
            elif resource == "data" and method == "GET":
                self.send_json(database.fetch_all(connection))
            elif resource in database.TABLES:
                record_id = int(parts[1]) if len(parts) > 1 else None
                self.modify(connection, method, resource, record_id)
            else:
                self.send_json({"error": "Resource not found."}, 404)
        except sqlite3.IntegrityError as error:
            self.send_json({"error": describe_integrity_error(error)}, 400)
        except (ValueError, AttributeError):
            self.send_json({"error": "Invalid request."}, 400)
        finally:
            connection.close()

    def login(self, connection):
        data = self.read_json()
        username = str(data.get("username", ""))
        password = str(data.get("password", ""))
        user = connection.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()

        if not user or not hmac.compare_digest(
            user["hash"], database.hash_password(password, user["salt"])
        ):
            self.send_json({"error": "Invalid username or password."}, 401)
            return

        session_id = secrets.token_urlsafe(32)
        SESSIONS[session_id] = user["username"]
        self.send_json(
            {"ok": True},
            cookie=f"sid={session_id}; HttpOnly; SameSite=Strict; Path=/",
        )

    def modify(self, connection, method, table, record_id):
        """Create, update or delete a single record inside a transaction."""
        with connection:
            if method == "POST" and record_id is None:
                database.insert(connection, table, self.clean_values(table))
            elif method == "PUT" and record_id is not None:
                database.update(connection, table, record_id, self.clean_values(table))
            elif method == "DELETE" and record_id is not None:
                database.delete(connection, table, record_id)
            else:
                self.send_json({"error": "Method not allowed."}, 405)
                return
        self.send_json({"ok": True})

    def clean_values(self, table):
        """Read the request body and return values in column order."""
        data = self.read_json()
        record = {}
        for column in database.TABLES[table]:
            value = data.get(column)
            record[column] = None if value in ("", None) else str(value).strip()

        if table == "rooms":
            # The admission date only applies while a patient occupies the room.
            if record["patient_id"]:
                record["admitted_on"] = record["admitted_on"] or dt.date.today().isoformat()
            else:
                record["admitted_on"] = None

        return list(record.values())


def describe_integrity_error(error):
    """Translate a database constraint error into a user-friendly message."""
    message = str(error)
    if "appointments.doctor_id" in message:
        return "This doctor is already booked for the selected time slot."
    if "rooms.patient_id" in message:
        return "This patient is already admitted to another room."
    if "rooms.room_no" in message and "UNIQUE" in message:
        return "A room with this number already exists."
    return "Please fill in all required fields with valid values."


def main():
    database.init_db()
    port = int(os.environ.get("PORT", 8000))
    server = ThreadingHTTPServer(("127.0.0.1", port), RequestHandler)
    print(f"MediCore HMS is running at http://localhost:{port}  (login: admin / admin123)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
