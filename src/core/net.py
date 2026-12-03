"""Richieste HTTP con la sola libreria standard (nessuna dipendenza nativa: perfetto per Android)."""

import json
import ssl
import urllib.error
import urllib.parse
import urllib.request

try:  # su Android/iOS i certificati di sistema non sono visibili a Python: usiamo certifi
    import certifi

    _CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:  # pragma: no cover
    _CTX = ssl.create_default_context()

_UA = "ConfrontaPrezzi/2.0"


class ApiError(RuntimeError):
    pass


def _send(req: urllib.request.Request, timeout: int) -> dict:
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        body = e.read()
        try:
            data = json.loads(body)
            msg = (
                data.get("error")
                or data.get("error_description")
                or (data.get("errors") or [{}])[0].get("message")
                or f"HTTP {e.code}"
            )
        except Exception:
            msg = f"HTTP {e.code}"
        raise ApiError(str(msg)) from None
    except urllib.error.URLError as e:
        raise ApiError(f"Errore di rete: {e.reason}") from None
    except TimeoutError:
        raise ApiError("Tempo scaduto: il servizio non risponde") from None

    try:
        return json.loads(raw)
    except ValueError:
        raise ApiError("Risposta non valida dal servizio") from None


def get_json(url: str, params: dict | None = None, headers: dict | None = None, timeout: int = 25) -> dict:
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": _UA, **(headers or {})})
    return _send(req, timeout)


def post_form(url: str, fields: dict, headers: dict | None = None, timeout: int = 25) -> dict:
    body = urllib.parse.urlencode(fields).encode()
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={"User-Agent": _UA, "Content-Type": "application/x-www-form-urlencoded", **(headers or {})},
    )
    return _send(req, timeout)
