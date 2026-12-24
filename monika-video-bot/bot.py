#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MonikaKabirVideoBot — free cloud version (Railway / Render).
Env vars: BOT_TOKEN, CHANNEL1 (default @MonikaKabir000), GROUP2 (optional;
empty = skip second join step), VIDEO_URL / VIDEO_URLS (Google Drive
share links supported) or VIDEO_FILE_ID, DELETE_MINUTES (default 30),
YOUTUBE_URL, PORT (health server).
Stdlib only. Polling mode; health HTTP server on $PORT for cloud platforms.
"""
import json, os, re, sqlite3, sys, threading, time
import urllib.error, urllib.parse, urllib.request, uuid
from http.server import BaseHTTPRequestHandler, HTTPServer

def parse_chat_ref(raw):
    raw = (raw or "").strip()
    if not raw:
        return "", ""
    if re.fullmatch(r"-?\d+", raw):
        return raw, ""
    m = re.search(r"(?:t\.me/|@)([A-Za-z0-9_]{4,})", raw)
    name = m.group(1) if m else raw.lstrip("@")
    return "@" + name, "https://t.me/" + name

_ch1 = parse_chat_ref(os.environ.get("CHANNEL1") or "@MonikaKabir000")
_g2 = parse_chat_ref(os.environ.get("GROUP2", ""))
CFG = {
    "token": os.environ.get("BOT_TOKEN", "").strip(),
    "channel1_id": _ch1[0], "channel1_url": _ch1[1],
    "group2_id": _g2[0], "group2_url": _g2[1],
    "video_file_id": os.environ.get("VIDEO_FILE_ID", "").strip(),
    "delete_minutes": max(1, int(os.environ.get("DELETE_MINUTES", "30") or 30)),
}
YOUTUBE_URL = os.environ.get("YOUTUBE_URL", "https://youtube.com/@PlayVerse-USA?sub_confirmation=1")
DB_PATH = os.environ.get("DB_PATH", "/tmp/bot.db")
BOT_USERNAME = ""

# ------------------------------------------------------------- media ---
def split_urls(raw):
    """VIDEO_URLS: comma / semicolon / newline / space separated list."""
    return [u.strip() for u in re.split(r"[,;\s]+", raw or "") if u.strip()]

def drive_direct_url(url):
    """Google Drive share link -> direct download link.
    Supports /file/d/ID/view, open?id=ID, uc?id=ID, docs.google.com/.../d/ID.
    File must be shared 'Anyone with the link'. Returns url unchanged if
    it is not a Drive link."""
    m = re.search(r"(?:drive|docs)\.google\.com/(?:file/d/|document/d/|spreadsheets/d/|presentation/d/)([A-Za-z0-9_-]{10,})", url)
    if not m:
        m = re.search(r"(?:drive|docs)\.google\.com/[^?]*\?(?:[^#]*&)?id=([A-Za-z0-9_-]{10,})", url)
    if not m:
        return url
    fid = m.group(1)
    # usercontent host + confirm=t skips the large-file virus-scan page
    return f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t"

def media_list():
    """Ordered media sources: VIDEO_URLS rotation, else VIDEO_URL,
    else VIDEO_FILE_ID. Drive links converted to direct download."""
    urls = split_urls(os.environ.get("VIDEO_URLS", ""))
    if not urls and os.environ.get("VIDEO_URL", "").strip():
        urls = [os.environ["VIDEO_URL"].strip()]
    if urls:
        return [drive_direct_url(u) for u in urls]
    if CFG["video_file_id"]:
        return [CFG["video_file_id"]]
    return []

def media_kind(source, content_type=""):
    ct = (content_type or "").lower()
    if ct.startswith("image/"):
        return "photo"
    if ct.startswith("video/"):
        return "video"
    path = urllib.parse.urlparse(source).path.lower()
    if path.endswith((".jpg", ".jpeg", ".png", ".webp", ".gif")):
        return "photo"
    return "video"

# ------------------------------------------------------------------- api ---
def api(method, data=None, files=None):
    url = f"https://api.telegram.org/bot{CFG['token']}/{method}"
    if files:
        boundary = "----" + uuid.uuid4().hex
        body = b""
        for k, v in (data or {}).items():
            body += (f"--{boundary}\r\nContent-Disposition: form-data; "
                     f'name="{k}"\r\n\r\n{v}\r\n').encode()
        for k, spec in files.items():
            path, ctype = spec if isinstance(spec, tuple) else (spec, "video/mp4")
            with open(path, "rb") as fh:
                content = fh.read()
            body += (f"--{boundary}\r\nContent-Disposition: form-data; "
                     f'name="{k}"; filename="{os.path.basename(path)}"\r\n'
                     f"Content-Type: {ctype}\r\n\r\n").encode() + content + b"\r\n"
        body += f"--{boundary}--\r\n".encode()
        req = urllib.request.Request(
            url, data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    else:
        req = urllib.request.Request(
            url, data=urllib.parse.urlencode(data or {}).encode())
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode())
        except Exception:
            return {"ok": False, "error_code": e.code, "description": str(e)}


def send(chat, text, buttons=None):
    d = {"chat_id": chat, "text": text, "parse_mode": "HTML"}
    if buttons:
        d["reply_markup"] = json.dumps({"inline_keyboard": buttons})
    return api("sendMessage", d)


# -------------------------------------------------------------------- db ---
db = sqlite3.connect(DB_PATH, check_same_thread=False)
db.row_factory = sqlite3.Row
db_lock = threading.Lock()
with db_lock:
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        user_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT,
        step TEXT DEFAULT 'start', yt_done INTEGER DEFAULT 0,
        completed INTEGER DEFAULT 0, created_at INTEGER);
    CREATE TABLE IF NOT EXISTS deletions(
        id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER,
        message_id INTEGER, user_id INTEGER, delete_at INTEGER,
        done INTEGER DEFAULT 0, created_at INTEGER);
    """)
    cols = [r[1] for r in db.execute("PRAGMA table_info(users)")]
    if "deliveries" not in cols:
        db.execute("ALTER TABLE users ADD COLUMN deliveries INTEGER DEFAULT 0")
    db.commit()


def ensure_user(u):
    with db_lock:
        row = db.execute("SELECT * FROM users WHERE user_id=?",
                         (u["id"],)).fetchone()
        if not row:
            db.execute(
                "INSERT INTO users(user_id,username,first_name,created_at) "
                "VALUES(?,?,?,?)",
                (u["id"], u.get("username", ""), u.get("first_name", ""),
                 int(time.time())))
            db.commit()
            row = db.execute("SELECT * FROM users WHERE user_id=?",
                             (u["id"],)).fetchone()
        return row


def set_step(uid, step):
    with db_lock:
        db.execute("UPDATE users SET step=? WHERE user_id=?", (step, uid))
        db.commit()


def joined(chat_ref, uid):
    """User ওই channel/group-এর member কিনা। বটকে সেখানে admin হতে হবে।"""
    if not chat_ref:
        return True
    r = api("getChatMember", {"chat_id": chat_ref, "user_id": uid})
    if not r.get("ok"):
        print("getChatMember error:", chat_ref, r.get("description"))
        return False
    return r.get("result", {}).get("status") in (
        "member", "administrator", "creator", "restricted")


# ----------------------------------------------------------------- steps ---
def step1(chat, uid):
    set_step(uid, "step1")
    btn = []
    if CFG.get("channel1_url"):
        btn.append([{"text": "📢 Telegram Channel Join",
                     "url": CFG["channel1_url"]}])
    btn.append([{"text": "✅ Join করেছি — যাচাই করো",
                 "callback_data": "check1"}])
    if CFG.get("group2_id"):
        steps = ("🎬 <b>ভিডিওটা পেতে ৪টা ধাপ শেষ করুন:</b>\n"
                 "1️⃣ Telegram channel-এ Join\n"
                 "2️⃣ YouTube Subscribe\n"
                 "3️⃣ আরেকটা Telegram group-এ Join\n"
                 "4️⃣ Done — ভিডিও আপনার কাছে চলে যাবে\n\n")
    else:
        steps = ("🎬 <b>ভিডিওটা পেতে ৩টা ধাপ শেষ করুন:</b>\n"
                 "1️⃣ Telegram channel-এ Join\n"
                 "2️⃣ YouTube Subscribe\n"
                 "3️⃣ Done — ভিডিও আপনার কাছে চলে যাবে\n\n")
    send(chat, steps +
         "<b>ধাপ ১:</b> channel-এ join করে যাচাই বাটনে চাপ দিন।", btn)


def step2(chat, uid):
    set_step(uid, "step2")
    send(chat,
         "✅ ধাপ ১ complete!\n\n<b>ধাপ ২:</b> YouTube-এ <b>PlayVerse USA</b> "
         "channel-টা Subscribe করুন, তারপর ফিরে এসে Done চাপুন।",
         [[{"text": "▶️ YouTube Subscribe", "url": YOUTUBE_URL}],
          [{"text": "↩️ Back — Subscribe করেছি, Done",
            "callback_data": "yt_done"}]])


def step3(chat, uid):
    set_step(uid, "step3")
    btn = []
    if CFG.get("group2_url"):
        btn.append([{"text": "👥 Telegram Group Join",
                     "url": CFG["group2_url"]}])
    btn.append([{"text": "✅ Join করেছি — যাচাই করো",
                 "callback_data": "check3"}])
    send(chat,
         "✅ ধাপ ২ complete!\n\n<b>ধাপ ৩:</b> এবার এই Telegram group-টাতেও "
         "join করুন, তারপর যাচাই বাটনে চাপ দিন।", btn)


def step4(chat, uid):
    set_step(uid, "step4")
    done_no = "৩" if CFG.get("group2_id") else "২"
    send(chat,
         f"✅ ধাপ {done_no} complete!\n\n<b>শেষ ধাপ:</b> সব ঠিক আছে কিনা আমি যাচাই করব। "
         "নিচের বাটনে চাপ দিন — সব complete হলে ভিডিওটা সরাসরি আপনার এই "
         "chat-এ চলে যাবে।\n"
         f"⏰ ভিডিওটা {CFG['delete_minutes']} মিনিট পর auto delete হয়ে "
         "যাবে, তাই তাড়াতাড়ি দেখে নিন।",
         [[{"text": "🔍 I will check / Done", "callback_data": "final_check"}]])


def schedule_delete(chat, message_id, uid):
    delete_at = int(time.time()) + CFG["delete_minutes"] * 60
    with db_lock:
        db.execute(
            "INSERT INTO deletions(chat_id,message_id,user_id,delete_at,"
            "created_at) VALUES(?,?,?,?,?)",
            (chat, message_id, uid, delete_at, int(time.time())))
        db.commit()
    return delete_at


def download_media(url):
    """Download media (e.g. Drive direct link) to /tmp, max 50MB
    (Telegram bot upload limit). Returns (path, content_type)."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        ctype = (r.headers.get("Content-Type") or "").split(";")[0].strip()
        if "text/html" in ctype:
            raise RuntimeError("Drive file public নয় — 'Anyone with the link' share করুন")
        data = r.read(50 * 1024 * 1024 + 1)
    if len(data) > 50 * 1024 * 1024:
        raise RuntimeError("file 50MB-এর বড় — Telegram bot পাঠাতে পারবে না")
    ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp",
           "image/gif": ".gif"}.get(ctype, ".mp4")
    path = f"/tmp/media-{uuid.uuid4().hex}{ext}"
    with open(path, "wb") as fh:
        fh.write(data)
    return path, ctype or "video/mp4"


def deliver_video(chat, uid):
    sources = media_list()
    if not sources:
        send(chat, "🎬 সব ধাপ complete! কিন্তু video সেট করা নেই — "
                   "admin VIDEO_URL / VIDEO_URLS / VIDEO_FILE_ID env সেট করুন।")
        return
    # rotation: প্রতিবার complete হলে পরের video/image (VIDEO_URLS থাকলে)
    with db_lock:
        row = db.execute("SELECT deliveries FROM users WHERE user_id=?",
                         (uid,)).fetchone()
        idx = (row["deliveries"] if row else 0) % len(sources)
        db.execute("UPDATE users SET completed=1, step='done', "
                   "deliveries=COALESCE(deliveries,0)+1 WHERE user_id=?", (uid,))
        db.commit()
    source = sources[idx]
    caption = (f"🎬 আপনার ভিডিও! ⏰ {CFG['delete_minutes']} মিনিট পর এই "
               "message-টা auto delete হয়ে যাবে।")
    msg_id = None
    tmp_path = None
    try:
        if os.path.exists(source):            # local file path
            kind = media_kind(source)
            method = "sendPhoto" if kind == "photo" else "sendVideo"
            field = "photo" if kind == "photo" else "video"
            r = api(method, {"chat_id": chat, "caption": caption,
                             "protect_content": "true"}, {field: source})
        elif source.startswith("http"):
            kind = media_kind(source)
            method = "sendPhoto" if kind == "photo" else "sendVideo"
            field = "photo" if kind == "photo" else "video"
            # 1) Telegram নিজে URL থেকে নিক (Drive direct link সহ)
            r = api(method, {"chat_id": chat, field: source,
                             "caption": caption, "protect_content": "true"})
            if not r.get("ok"):
                # 2) বট নিজে download করে upload করুক (Drive link user
                #    দেখতে পায় না; raw link কখনো পাঠানো হয় না)
                tmp_path, ctype = download_media(source)
                kind = media_kind(source, ctype)
                method = "sendPhoto" if kind == "photo" else "sendVideo"
                field = "photo" if kind == "photo" else "video"
                r = api(method, {"chat_id": chat, "caption": caption,
                                 "protect_content": "true"},
                        {field: (tmp_path, ctype)})
        else:                                  # VIDEO_FILE_ID
            r = api("sendVideo", {"chat_id": chat, "video": source,
                                  "caption": caption,
                                  "protect_content": "true"})
        if not r.get("ok"):
            raise RuntimeError(r.get("description", "send failed"))
        msg_id = r["result"]["message_id"]
    except Exception as e:
        print("deliver_video error:", e)
        send(chat, "⚠️ ভিডিও পাঠাতে সমস্যা হয়েছে। একটু পরে আবার Done "
                   "বাটনে চাপ দিন।")
        return
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)
    if msg_id:
        # শুধু Telegram message delete হয়; Drive-এর আসল file থেকে যায়
        schedule_delete(chat, msg_id, uid)
    send(chat, "🎉 অভিনন্দন! সব ধাপ complete।")


def final_check(chat, uid):
    row = ensure_user({"id": uid})
    if not joined(CFG.get("channel1_id", ""), uid):
        send(chat, "❌ ধাপ ১ বাকি: Telegram channel-এ join পাইনি।")
        return step1(chat, uid)
    if not row["yt_done"]:
        send(chat, "❌ ধাপ ২ বাকি: YouTube Subscribe ধাপটা Done করা হয়নি।")
        return step2(chat, uid)
    if CFG.get("group2_id") and not joined(CFG["group2_id"], uid):
        send(chat, "❌ ধাপ ৩ বাকি: দ্বিতীয় Telegram group-এ join পাইনি।")
        return step3(chat, uid)
    deliver_video(chat, uid)


def handle_callback(cq):
    uid = cq["from"]["id"]
    chat = cq["message"]["chat"]["id"]
    data = cq.get("data", "")
    ensure_user(cq["from"])
    try:
        api("answerCallbackQuery", {"callback_query_id": cq["id"]})
    except Exception:
        pass
    if data == "check1":
        if joined(CFG.get("channel1_id", ""), uid):
            step2(chat, uid)
        else:
            send(chat, "❌ এখনো channel-এ join পাইনি। আগে join করুন, "
                       "তারপর আবার যাচাই করুন।")
            step1(chat, uid)
    elif data == "yt_done":
        with db_lock:
            db.execute("UPDATE users SET yt_done=1 WHERE user_id=?", (uid,))
            db.commit()
        if CFG.get("group2_id"):
            step3(chat, uid)
        else:
            step4(chat, uid)
    elif data == "check3":
        if joined(CFG.get("group2_id", ""), uid):
            step4(chat, uid)
        else:
            send(chat, "❌ এখনো group-এ join পাইনি। আগে join করুন, "
                       "তারপর আবার যাচাই করুন।")
            step3(chat, uid)
    elif data == "final_check":
        final_check(chat, uid)


def handle_message(m):
    u = m["from"]
    chat = m["chat"]["id"]
    ensure_user(u)
    if m.get("photo"):
        send(chat, "🖼 এই photo-র file_id:\n<code>" +
             m["photo"][-1]["file_id"] + "</code>")
        return
    if m.get("video"):   # admin video পাঠালে file_id ফেরত দেয় (VIDEO_FILE_ID-এর জন্য)
        send(chat, "🎬 এই video-র file_id:\n<code>" +
             m["video"]["file_id"] + "</code>\nRailway-তে VIDEO_FILE_ID env-এ বসান।")
        return
    step1(chat, u["id"])   # /start বা যেকোনো message-এ ধাপ ১ থেকে শুরু


def deletion_worker():
    """সময় হলে video message delete করে। Schedule DB-তে থাকে বলে
    বট restart হলেও delete বাকি থাকে না।"""
    while True:
        try:
            with db_lock:
                due = db.execute(
                    "SELECT * FROM deletions WHERE done=0 AND delete_at<=?",
                    (int(time.time()),)).fetchall()
            for d in due:
                r = api("deleteMessage", {"chat_id": d["chat_id"],
                                          "message_id": d["message_id"]})
                if not r.get("ok"):
                    print("deleteMessage:", r.get("description"))
                with db_lock:
                    db.execute("UPDATE deletions SET done=1 WHERE id=?",
                               (d["id"],))
                    db.commit()
        except Exception as e:
            print("deletion_worker error:", e)
        time.sleep(20)



# ------------------------------------------------------------------ main ---
class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"ok"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a):
        pass

def main():
    global BOT_USERNAME
    if not CFG["token"]:
        raise SystemExit("BOT_TOKEN env সেট নেই")
    port = int(os.environ.get("PORT", "8080"))
    threading.Thread(target=lambda: HTTPServer(("0.0.0.0", port), Health).serve_forever(), daemon=True).start()
    print(f"health server :{port}", flush=True)
    # webhook থাকলে polling conflict হবে, তাই মুছে দাও
    api("deleteWebhook", {"drop_pending_updates": "false"})
    me = api("getMe")
    if not me.get("ok"):
        raise SystemExit(f"Token Telegram নেয়নি: {me.get('description')}")
    BOT_USERNAME = me["result"].get("username", "")
    print(f"✅ বট চালু: @{BOT_USERNAME} | channel={CFG['channel1_id']} group={CFG['group2_id']} delete={CFG['delete_minutes']}m", flush=True)
    threading.Thread(target=deletion_worker, daemon=True).start()
    offset = 0
    while True:
        try:
            r = api("getUpdates", {"offset": offset, "timeout": 30})
            for up in r.get("result", []):
                offset = up["update_id"] + 1
                if "message" in up:
                    handle_message(up["message"])
                elif "callback_query" in up:
                    handle_callback(up["callback_query"])
        except Exception as e:
            print("error:", e, flush=True)
            time.sleep(3)

if __name__ == "__main__":
    main()
