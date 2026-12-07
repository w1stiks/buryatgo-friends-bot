# MAX channel check. Token comes from MAX_TOKEN, never from the page.
import json
import os
import re
import ssl
import time
import urllib.request

from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import service_account

API = "https://platform-api.max.ru"
FS = "https://firestore.googleapis.com/v1/projects/buryatgo/databases/(default)/documents"
MARKER_FILE = os.getenv("MAX_MARKER_FILE", "/tmp/max_marker")
CHANNEL_FILE = os.getenv("MAX_CHANNEL_FILE", "/tmp/max_channel_id")
DEFAULT_CHANNEL = "-81068984965712"
CTX = ssl.create_default_context()

def log(msg):
    line = str(msg)
    print(line, flush=True)
    with open("/tmp/max_check.log", "a") as fh:
        fh.write(line + "\n")

def token():
    return os.environ["MAX_TOKEN"].strip()

def api(method, path, body=None, timeout=40):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        API + path,
        data=data,
        method=method,
        headers={"Authorization": token(), "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
            raw = resp.read().decode()
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode()
        try:
            parsed = json.loads(raw)
        except Exception:
            parsed = {"raw": raw[:300]}
        return exc.code, parsed

import urllib.error

def fs_headers():
    creds = service_account.Credentials.from_service_account_file(
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"],
        scopes=["https://www.googleapis.com/auth/datastore"],
    )
    creds.refresh(GoogleRequest())
    return {"Authorization": "Bearer " + creds.token, "Content-Type": "application/json"}

def fs_patch(path, fields):
    body = {"fields": {}}
    masks = []
    for key, value in fields.items():
        masks.append(key)
        if isinstance(value, bool):
            body["fields"][key] = {"booleanValue": value}
        elif isinstance(value, int):
            body["fields"][key] = {"integerValue": str(value)}
        else:
            body["fields"][key] = {"stringValue": str(value)}
    query = "&".join("updateMask.fieldPaths=" + key for key in masks)
    req = urllib.request.Request(
        FS + "/" + path + "?" + query,
        data=json.dumps(body).encode(),
        method="PATCH",
        headers=fs_headers(),
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        resp.read()

def read_id(path):
    if not os.path.exists(path):
        return None
    value = open(path).read().strip()
    return value or None

def write_id(path, value):
    open(path, "w").write(str(value))

def channel_id():
    env = os.getenv("MAX_CHANNEL_ID", "").strip()
    if env:
        return env
    saved = read_id(CHANNEL_FILE)
    return saved or DEFAULT_CHANNEL

def is_member(user_id):
    cid = channel_id()
    if not cid:
        return None
    status, data = api("GET", f"/chats/{cid}/members?user_ids={user_id}", timeout=20)
    if status != 200:
        print("members", status, data)
        return None
    members = data.get("members") or []
    return len(members) > 0

def say(user_id, text):
    api(
        "POST",
        f"/messages?user_id={user_id}",
        {"text": text},
        timeout=20,
    )

def handle(update):
    kind = update.get("update_type")
    if kind in ("bot_added", "user_added") and update.get("is_channel") and update.get("chat_id"):
        write_id(CHANNEL_FILE, update["chat_id"])
        log("channel " + str(update["chat_id"]))
    if kind != "bot_started":
        return
    payload = update.get("payload") or ""
    match = re.fullmatch(r"v([a-z0-9]{4,12})", payload)
    user = update.get("user") or {}
    user_id = user.get("user_id")
    if not match or not user_id:
        return
    code = match.group(1)
    member = is_member(user_id)
    if member is True:
        fs_patch(f"ref_checks/{code}", {
            "verified": True,
            "max_id": int(user_id),
            "at": int(time.time() * 1000),
        })
        say(user_id, "Подписка на MAX подтверждена. Вернись на страницу — ссылка уже открыта.")
        log("ok " + code)
        return
    if member is False:
        fs_patch(f"ref_checks/{code}", {"verified": False, "max_id": int(user_id), "at": int(time.time() * 1000)})
        say(user_id, "Подписки на канал MAX нет. Подпишись и снова нажми «Проверить» на странице.")
        log("no " + code)
        return
    say(user_id, "Пока не вижу канал. Добавь этого бота админом в канал MAX и нажми «Проверить» ещё раз.")
    log("no-channel " + code)

def loop():
    marker = read_id(MARKER_FILE)
    while True:
        path = "/updates?limit=50&timeout=25"
        if marker:
            path += "&marker=" + marker
        try:
            status, data = api("GET", path, timeout=40)
        except Exception as exc:
            log("poll error " + str(exc))
            time.sleep(3)
            continue
        if status != 200:
            log("poll " + str(status) + " " + str(data)[:200])
            time.sleep(3)
            continue
        for update in data.get("updates") or []:
            try:
                handle(update)
            except Exception as exc:
                log("handle " + str(exc))
        if data.get("marker") is not None:
            marker = str(data["marker"])
            write_id(MARKER_FILE, marker)

if __name__ == "__main__":
    print("max check started", "channel", channel_id())
    loop()
