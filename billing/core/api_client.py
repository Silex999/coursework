import json
import urllib.error
import urllib.request

from django.conf import settings


def call(base, path, method="GET", payload=None):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        base.rstrip("/") + path,
        data=data,
        method=method,
        headers={
            "X-Api-Token": settings.API_TOKEN,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=4) as response:
            raw = response.read().decode("utf-8")
            return (json.loads(raw) if raw else {}), None
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            message = json.loads(raw).get("error") or raw
        except json.JSONDecodeError:
            message = raw or "Сервис ответил ошибкой."
        return None, message
    except urllib.error.URLError:
        return None, "Смежная программа не запущена."
