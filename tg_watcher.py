#!/usr/bin/env python3
"""Telegram sender for H3 Scene Manager finals. Runs on the Vast server (supervisor keeps it alive).
Watches output/h3sm_projects/*/finals/*.mp4; when a new final is complete (size stable), sends it to Telegram.
Token: /root/tg/token. Chat: /root/tg/chat_id (found automatically from the first message sent to the bot).
  python3 tg_watcher.py             -> watch forever (files already there at first start are not sent)
  python3 tg_watcher.py --send-latest -> send the newest final once, then exit (test)"""
import glob
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = "/workspace/ComfyUI/output/h3sm_projects"
D = "/root/tg"
TOKEN = open(os.path.join(D, "token")).read().strip()
API = f"https://api.telegram.org/bot{TOKEN}"
SENT = os.path.join(D, "sent.json")
LIMIT = 49 * 1024 * 1024   # bot upload limit is 50 MB


def log(*a):
    with open(os.path.join(D, "watcher.log"), "a") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(map(str, a)) + "\n")


def chat_id():
    p = os.path.join(D, "chat_id")
    if os.path.exists(p):
        return open(p).read().strip()
    try:
        d = json.load(urllib.request.urlopen(API + "/getUpdates", timeout=30))
        for u in reversed(d.get("result", [])):
            c = (u.get("message") or u.get("channel_post") or {}).get("chat")
            if c:
                open(p, "w").write(str(c["id"]))
                log("chat found:", c.get("type"))
                curl(["-F", f"chat_id={c['id']}", "-F", "text=Ã¢Å“â€¦ H3 render sender is connected. Finished finals will arrive here."], "sendMessage")
                return str(c["id"])
    except Exception as e:
        log("getUpdates failed")  # Exception text can contain the bot URL/token.
    return None


def curl(args, method):
    r = subprocess.run(["curl", "-s", "-m", "900", *args, f"{API}/{method}"], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except Exception:
        return {"ok": False, "description": (r.stdout or r.stderr)[:200]}


def shrink(path):   # re-encode to fit the 50 MB bot limit
    out = "/tmp/tg_small.mp4"
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                               capture_output=True, text=True).stdout.strip() or 15)
    kbps = int(LIMIT * 8 / 1024 / dur * 0.9) - 128
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", path, "-c:v", "libx264", "-b:v", f"{kbps}k", "-c:a", "aac", "-b:a", "128k",
                    "-movflags", "+faststart", out])
    return out


def send(path, cid):
    name = os.path.basename(path)
    ep = path.split("/h3sm_projects/")[-1].split("/")[0]
    f = path if os.path.getsize(path) <= LIMIT else shrink(path)
    cap = f"Ã°Å¸Å½Â¬ {ep}\n{name}" + ("" if f == path else "\n(compressed to fit Telegram's 50 MB limit)")
    # sent as a FILE (document), so Telegram keeps the original bytes and doesn't recompress it as a video
    r = curl(["-F", f"chat_id={cid}", "-F", f"document=@{f}", "-F", f"caption={cap}", "-F", "disable_content_type_detection=true"], "sendDocument")
    log("sent" if r.get("ok") else "FAILED", name)
    return bool(r.get("ok"))


def finals():
    return sorted(glob.glob(os.path.join(ROOT, "*", "finals", "*.mp4")), key=os.path.getmtime)


def main():
    if "--send-latest" in sys.argv:
        cid = chat_id()
        fs = finals()
        if not cid:
            print("no chat yet: send /start to the bot first"); return
        if not fs:
            print("no finals found"); return
        print("sent" if send(fs[-1], cid) else "failed", os.path.basename(fs[-1]))
        return
    sent = json.load(open(SENT)) if os.path.exists(SENT) else None
    if sent is None:   # first start: don't flood old files
        sent = {p: True for p in finals()}
        json.dump(sent, open(SENT, "w"))
    seen = {}
    log("watching", ROOT)
    while True:
        try:
            cid = chat_id()
            for p in finals():
                if p in sent or os.path.basename(p).startswith("."):
                    continue
                st = os.stat(p)
                key = (st.st_size, st.st_mtime)
                if seen.get(p) == key and time.time() - st.st_mtime > 20 and cid:   # unchanged since last look = finished
                    if send(p, cid):
                        sent[p] = True
                        json.dump(sent, open(SENT, "w"))
                else:
                    seen[p] = key
        except Exception as e:
            log("watcher error")  # Never record exception URLs or secret values.
        time.sleep(20)


main()
