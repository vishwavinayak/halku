"""Web Push without any dependency.

The push itself carries no content: it wakes the app, which then fetches the farmer's alert over HTTPS.
So nothing about a farmer passes through the browser vendor's push service. Requests are signed (VAPID)
with a KMS key whose private half never leaves AWS.
"""
import base64
import json
import time
import urllib.error
import urllib.parse
import urllib.request

# Farmers' browsers give us this URL, so only real push services are allowed.
PUSH_HOSTS = ("fcm.googleapis.com", "web.push.apple.com")
PUSH_SUFFIXES = (".push.services.mozilla.com", ".push.apple.com", ".notify.windows.com")


class Undeliverable(Exception):
    """The farmer turned notifications off or removed the app. Retrying will not help."""


class PushError(Exception):
    """Any other failure, worth retrying."""


def b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def is_push_endpoint(url):
    if not isinstance(url, str) or len(url) > 1000:
        return False
    try:
        parts = urllib.parse.urlsplit(url)
        host, port = parts.hostname or "", parts.port
    except ValueError:
        return False
    return (parts.scheme == "https" and port in (None, 443) and not parts.username
            and (host in PUSH_HOSTS or host.endswith(PUSH_SUFFIXES)))


def raw_signature(der):
    """KMS returns an ASN.1 signature; web tokens need the two 32-byte numbers side by side."""
    def number(at):
        if der[at] != 2:
            raise ValueError("Not an ECDSA signature")
        end = at + 2 + der[at + 1]
        return int.from_bytes(der[at + 2:end], "big").to_bytes(32, "big"), end
    r, next_at = number(2)
    s, _ = number(next_at)
    return r + s


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Push:
    def __init__(self, sign, public_key, contact, opener=None):
        """`sign` takes bytes and returns an ASN.1 ECDSA P-256 signature."""
        self._sign, self.public_key, self._contact = sign, b64url(public_key), contact
        self._open = opener or urllib.request.build_opener(NoRedirect).open
        self._tokens = {}

    def _token(self, origin):
        token, expires = self._tokens.get(origin, (None, 0))
        if expires - time.time() < 3600:
            expires = int(time.time()) + 12 * 3600
            parts = ({"typ": "JWT", "alg": "ES256"}, {"aud": origin, "exp": expires, "sub": self._contact})
            unsigned = ".".join(b64url(json.dumps(p, separators=(",", ":")).encode()) for p in parts)
            token = f"{unsigned}.{b64url(raw_signature(self._sign(unsigned.encode())))}"
            self._tokens[origin] = (token, expires)
        return token

    def wake(self, endpoint):
        if not is_push_endpoint(endpoint):
            raise Undeliverable("No usable notification address")
        origin = "https://" + urllib.parse.urlsplit(endpoint).hostname
        request = urllib.request.Request(endpoint, data=b"", method="POST", headers={
            "TTL": str(10 * 3600), "Urgency": "high", "Content-Length": "0",
            "Authorization": f"vapid t={self._token(origin)}, k={self.public_key}"})
        try:
            with self._open(request, timeout=10):
                pass
        except urllib.error.HTTPError as error:
            if error.code in (404, 410):
                raise Undeliverable(f"Notification address expired ({error.code})") from None
            raise PushError(f"Push service answered {error.code}: {error.read()[:200]!r}") from None
        except OSError as error:
            raise PushError(f"Push service unreachable: {error}") from None
