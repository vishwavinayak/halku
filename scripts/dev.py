"""Run the whole app on your own machine at http://localhost:8080, with no AWS account and no cost.

Uses the real API code and live weather. The database is in memory, and notifications are not sent.
"""
import json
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

store, push = Store(FakeTable()), FakePush()
app.store, app.push = lambda: store, lambda: push
app.audio_url = lambda text, language_code: "/sample.mp3"
app.publish = lambda subject, message: print(f"[email] {subject}\n{message}")
KNOWN = {"GET /config", "POST /farmers", "GET /me", "PUT /me", "DELETE /me", "PUT /me/language", "PUT /me/notifications",
         "POST /me/practice", "POST /me/answer", "POST /me/callback"}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args):
        super().__init__(*args, directory=ROOT / "web")

    def handle_api(self):
        path = self.path.removeprefix("/api").split("?")[0]
        route, parameters = f"{self.command} {path}", {}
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
        if self.path == "/sample.mp3":
            self.send_response(200)
            self.send_header("content-type", "audio/mpeg")
            self.end_headers()
            return self.wfile.write((ROOT / "samples/churu-alert-hi.mp3").read_bytes())
        super().do_GET()

    do_POST = do_PUT = do_DELETE = handle_api


def replay(date):
    """Run the real workflow file for a past night, without waiting."""
    from fakes import run_state_machine
    from pala.night import Night
    night = Night(store, push, app.publish)
    return run_state_machine(lambda p: getattr(night, p["task"])(p["input"]), {"date": date, "wait_seconds": 0})


if __name__ == "__main__":
    if "--replay" in sys.argv:
        print("Replaying 14 December 2024:", json.dumps(replay("2024-12-14")))
    print("http://localhost:8080 (farmer app)  http://localhost:8080/kvk.html (KVK)", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 8080), Handler).serve_forever()
