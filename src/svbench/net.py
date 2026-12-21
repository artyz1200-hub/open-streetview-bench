"""Polite HTTP: pauses, retries, and a JSON cache on disk."""
import gzip
import json
import os
import threading
import time

import requests

UA = {"User-Agent": "open-streetview-bench (research script)"}
_local = threading.local()


class CellTooHeavy(Exception):
    """The server could not answer for this area. Ask for a smaller one."""


def session():
    if not hasattr(_local, "s"):
        _local.s = requests.Session()
        _local.s.headers.update(UA)
    return _local.s


def get(url, params=None, headers=None, timeout=60, tries=4, pause=0.15):
    """GET with retries for network errors and 429/5xx. Never puts secrets into error text."""
    last = "no answer"
    for i in range(tries):
        try:
            r = session().get(url, params=params, headers=headers, timeout=timeout)
            time.sleep(pause)
            if r.status_code < 400:
                return r
            last = f"HTTP {r.status_code}"
            if "without finding" in r.text[:500]:       # Mapillary: a retry cannot help, see sources/mapillary.py
                last = "scan limit"
                break
            if r.status_code in (401, 403, 404, 410):
                break
        except requests.Timeout:
            last = "timeout"
        except requests.ConnectionError:
            last = "connection error"
        time.sleep(1.5 * 2 ** i)
    raise requests.HTTPError(f"{last} for {url.split('?')[0]}")


def write_atomic(path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.part")
    tmp.write_bytes(data)
    tmp.replace(path)


def save_json(path, obj):
    write_atomic(path, gzip.compress(json.dumps(obj).encode()))


def load_json(path):
    return json.loads(gzip.decompress(path.read_bytes()))
