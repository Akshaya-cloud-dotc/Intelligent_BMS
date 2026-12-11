#!/usr/bin/env python3
"""
laptop_relay_pusher.py - forwards the local backend's live snapshot to the
cloud dashboard (Render relay), replacing the Pi's relay pusher.

  local backend  GET http://127.0.0.1:5000/api/telemetry
        -> cloud POST <RELAY_BASE>/api/relay/push  (X-Ingest-Token)

Config (from ../.env):
  INGEST_TOKEN    required - must match the token set on Render
  RELAY_PUSH_URL  optional - default: <scheme://host of DASHBOARD_URL>/api/relay/push
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from dotenv import load_dotenv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(ROOT, ".env"))

TOKEN = os.getenv("INGEST_TOKEN", "").strip()
LOCAL_URL = os.getenv("LOCAL_TELEMETRY_URL", "http://127.0.0.1:5000/api/telemetry")
_dash = urlsplit(os.getenv("DASHBOARD_URL", "https://intelligent-bms-1.onrender.com/live-monitor"))
PUSH_URL = os.getenv("RELAY_PUSH_URL", f"{_dash.scheme}://{_dash.netloc}/api/relay/push")
INTERVAL = float(os.getenv("RELAY_PUSH_INTERVAL", "1.0"))


def log(msg):
    print(time.strftime("[%H:%M:%S] ") + msg, flush=True)


def main():
    if not TOKEN:
        log("ERROR: INGEST_TOKEN missing in .env - cannot push to the cloud dashboard.")
        sys.exit(1)
    log(f"Forwarding {LOCAL_URL}  ->  {PUSH_URL}")
    ok_count, last_note = 0, 0.0
    while True:
        try:
            with urllib.request.urlopen(LOCAL_URL, timeout=5) as r:
                snap = json.loads(r.read().decode("utf-8"))
            req = urllib.request.Request(
                PUSH_URL, data=json.dumps(snap).encode("utf-8"),
                headers={"Content-Type": "application/json", "X-Ingest-Token": TOKEN})
            with urllib.request.urlopen(req, timeout=20) as r:
                r.read()
            ok_count += 1
            if ok_count == 1 or time.time() - last_note > 30:
                row = snap.get("live_row") or snap.get("raw_row") or {}
                log(f"Cloud updated ({ok_count} pushes) | BT connected={snap.get('bluetooth_connected')} "
                    f"| V={row.get('voltage')} I={row.get('current')} T={row.get('temperature')}")
                last_note = time.time()
        except urllib.error.HTTPError as e:
            if e.code == 401:
                log("ERROR 401: cloud rejected INGEST_TOKEN. Check .env matches Render's INGEST_TOKEN.")
                sys.exit(1)
            log(f"Cloud HTTP {e.code} {e.reason} - retrying")
            time.sleep(3)
        except Exception as e:
            log(f"Waiting ({type(e).__name__}: {e})")
            time.sleep(3)
            continue
        time.sleep(INTERVAL)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
