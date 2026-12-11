"""Plain HTTP reading with a browser User-Agent."""
import logging
import threading
import warnings

import requests

log = logging.getLogger("careerpulse.net")

try:  # Use the Windows certificate store, so office networks that inspect HTTPS still work.
    import truststore

    truststore.inject_into_ssl()
except Exception:  # pragma: no cover - optional
    pass

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 Edg/131.0")
HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}
TIMEOUT = 20

_local = threading.local()


def session() -> requests.Session:
    s = getattr(_local, "s", None)
    if s is None:
        s = requests.Session()
        s.headers.update(HEADERS)
        _local.s = s
    return s


class Fetch:
    """Result of one GET or POST."""

    def __init__(self, url, status=None, text="", final_url="", error=""):
        self.url, self.status, self.text = url, status, text
        self.final_url, self.error = final_url or url, error

    @property
    def ok(self):
        return self.status is not None and 200 <= self.status < 300 and bool(self.text)


def get(url, timeout=TIMEOUT, **kw) -> Fetch:
    return _request("GET", url, timeout=timeout, **kw)


def post(url, timeout=TIMEOUT, **kw) -> Fetch:
    return _request("POST", url, timeout=timeout, **kw)


def _request(method, url, timeout=TIMEOUT, **kw) -> Fetch:
    try:
        r = session().request(method, url, timeout=timeout, **kw)
        return Fetch(url, r.status_code, r.text, r.url)
    except requests.exceptions.SSLError:
        # Some firm sites have broken certificate chains. These are public pages
        # read without any login, so read them anyway.
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                r = session().request(method, url, timeout=timeout, verify=False, **kw)
            return Fetch(url, r.status_code, r.text, r.url)
        except Exception as x:  # noqa: BLE001
            return Fetch(url, error=_why(x))
    except Exception as x:  # noqa: BLE001
        return Fetch(url, error=_why(x))


def _why(x: Exception) -> str:
    name = type(x).__name__
    if "Timeout" in name:
        return "The page took too long to answer"
    if "Proxy" in name:
        return "Could not connect through the network proxy"
    if "ConnectionError" in name:
        return "Could not connect to the site"
    return name


def get_json(url, method="GET", timeout=TIMEOUT, **kw):
    f = _request(method, url, timeout=timeout,
                 headers={"Accept": "application/json", **kw.pop("headers", {})}, **kw)
    if not f.ok:
        return None
    try:
        import json

        return json.loads(f.text)
    except ValueError:
        return None
