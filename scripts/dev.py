"""Run the whole app on your own machine at http://localhost:8080, with no AWS account and no cost.

Uses the real API code and live weather. The database is in memory, and notifications are not sent.
"""
import json
import os
import threading
import time
import pathlib
import sys
import types
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
for name in ("boto3", "botocore", "botocore.config", "botocore.exceptions"):
    sys.modules[name] = types.ModuleType(name)
sys.modules["botocore.config"].Config = sys.modules["botocore.exceptions"].ClientError = Exception

import app  # noqa: E402
from fakes import FakePush, FakeTable  # noqa: E402
from pala.store import Store  # noqa: E402

os.environ["HALKU_LOCAL"] = "1"
running = threading.Lock()
store, push = Store(FakeTable()), FakePush()
app.store, app.push = lambda: store, lambda: push
app.audio_url = lambda text, language_code: None
app.publish = lambda subject, message: print(f"[simulated email] {subject}")
KNOWN = {"GET /config", "POST /farmers", "GET /me", "PUT /me", "DELETE /me", "PUT /me/language", "PUT /me/notifications",
         "POST /me/feedback", "POST /me/practice", "POST /me/answer", "POST /me/callback"}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args):
        super().__init__(*args, directory=ROOT / "web")

    def handle_api(self):
        path = self.path.removeprefix("/api").split("?")[0]
        route, parameters = f"{self.command} {path}", {}
        if route == "POST /rehearse" and self.headers.get("X-Halku") == "local":
            if running.acquire(blocking=False):
                threading.Thread(target=rehearse, daemon=True).start()
            self.send_response(202)
            self.end_headers()
            return
        if route.startswith("GET /nights/"):
            route, parameters = "GET /nights/{run_id}", {"run_id": path.split("/")[2]}
        elif route not in KNOWN:
            return self.send_error(404)
        body = self.rfile.read(int(self.headers.get("content-length") or 0)).decode()
        result = app.api({"routeKey": route, "pathParameters": parameters, "body": body,
                          "headers": {k.lower(): v for k, v in self.headers.items()}}, None)
        self.send_response(result["statusCode"])
        for name, value in result["headers"].items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(result["body"].encode())

    def do_GET(self):
        if self.path.startswith("/api/"):
            return self.handle_api()
        super().do_GET()

    do_POST = do_PUT = do_DELETE = handle_api


def rehearse():
    try:
        replay("2023-01-16", 15)
    finally:
        running.release()


def replay(date, seconds=0):
    """Run the real workflow file for a past night, with optional pauses."""
    from fakes import run_state_machine
    from pala.night import Night
    night = Night(store, push, app.publish)
    return run_state_machine(lambda p: getattr(night, p["task"])(p["input"]), {"date": date, "wait_seconds": seconds},
                             lambda _: time.sleep(seconds))


if __name__ == "__main__":
    if "--replay" in sys.argv:
        print("Replaying 16 January 2023:", json.dumps(replay("2023-01-16")))
    print("http://localhost:8080 (farmer app)  http://localhost:8080/kvk.html (KVK)", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8080), Handler).serve_forever()
