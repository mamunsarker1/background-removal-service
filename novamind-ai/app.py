#!/usr/bin/env python3
"""NovaMind AI — full-stack AI chat (Python stdlib only, no pip install needed).

Backend: http.server + SQLite. Frontend: public/index.html.
Demo mode works without an API key. Add an OpenAI-compatible key in Settings
(stored server-side in data/settings.json, never sent back to the browser).
Run:  python3 app.py   ->  http://localhost:8000
"""
import hashlib, hmac, json, os, re, secrets, sqlite3, subprocess, sys, tempfile, time, urllib.parse, urllib.request, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, unquote

ROOT = Path(__file__).parent
DATA = ROOT / "data"; UPLOADS = ROOT / "uploads"; PUBLIC = ROOT / "public"
DATA.mkdir(exist_ok=True); UPLOADS.mkdir(exist_ok=True)
DB = DATA / "novamind.db"; SETTINGS = DATA / "settings.json"
PORT = int(os.environ.get("PORT", "8000"))
MAX_UPLOAD = 10 * 1024 * 1024  # 10 MB

def db():
    conn = sqlite3.connect(DB); conn.row_factory = sqlite3.Row
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS chats(id TEXT PRIMARY KEY, title TEXT, created REAL, user_id INTEGER);
    CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id TEXT, role TEXT, content TEXT, created REAL);
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE, name TEXT, pw_hash TEXT, plan TEXT DEFAULT 'free', created REAL);
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER, created REAL);
    CREATE TABLE IF NOT EXISTS memories(id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER, text TEXT, created REAL);
    """)
    cols=[r[1] for r in conn.execute("PRAGMA table_info(chats)")]
    if "user_id" not in cols: conn.execute("ALTER TABLE chats ADD COLUMN user_id INTEGER")
    return conn

def load_settings():
    cfg = {"api_base": os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1"),
           "api_key": os.environ.get("OPENAI_API_KEY", ""),
           "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
           "search_api_url": os.environ.get("SEARCH_API_URL",""), "search_api_key": os.environ.get("SEARCH_API_KEY","")}
    if SETTINGS.exists():
        try: cfg.update({k: v for k, v in json.loads(SETTINGS.read_text()).items() if v})
        except Exception: pass
    return cfg

def save_settings(cfg):
    SETTINGS.write_text(json.dumps(cfg))
    try: os.chmod(SETTINGS, 0o600)
    except Exception: pass

# ---------- Demo brain (English + Bengali) ----------
def demo_reply(q):
    s = q.lower(); bn = bool(re.search(r"[\u0980-\u09FF]", q))
    if re.search(r"hello|hi\b|সালাম|হ্যালো", s):
        return "আসসালামু আলাইকুম! আমি NovaMind AI। কেমন আছেন?" if bn else "Hello! I'm NovaMind AI. How can I help you today?"
    if re.search(r"your name|তোমার নাম|নাম কী", s):
        return "আমার নাম NovaMind AI।" if bn else "My name is NovaMind AI — a ChatGPT-style assistant you can run yourself."
    if re.search(r"what can you|কী কী করতে|কি কি করতে", s):
        return ("আমি প্রশ্নের উত্তর, গল্প/কবিতা লেখা, অনুবাদ, হিসাব আর আইডিয়া দিতে পারি। "
                "এখন ডেমো মোডে আছি — আসল AI-এর জন্য Settings-এ API key বসান।") if bn else \
               ("I can answer questions, write stories and poems, translate, calculate, and brainstorm ideas. "
                "I'm in demo mode right now — add an API key in Settings for real AI answers.")
    if re.search(r"story|গল্প", s):
        return ("এক ছিল ছোট্ট বিড়াল মিনি। বাজারে কুকুরের তাড়া খেয়ে সে ছাদে ছাদে লাফিয়ে বাড়ি পৌঁছে গেল। "
                "সবাই বলল — মিনি ছোট, কিন্তু সাহস বড়! 🐱") if bn else \
               "Once there was a little cat named Mini. Chased by a dog at the market, she leapt from roof to roof and made it home. Everyone said: Mini is small, but brave! 🐱"
    if re.search(r"poem|কবিতা", s):
        return "বৃষ্টি নামে টিনের চালে,\nমন ভিজে যায় সুরের তালে। 🌧️" if bn else \
               "Rain falls soft on the tin roof,\nthe heart hums along in tune. 🌧️"
    if re.search(r"thank|ধন্যবাদ", s):
        return "আপনাকেও ধন্যবাদ! 😊" if bn else "You're welcome! 😊"
    math = re.sub(r"[^0-9+\-*/(). ]", "", s).strip()
    if re.fullmatch(r"[\d+\-*/(). ]+", math or "") and re.search(r"[+\-*/]", math):
        try:
            v = eval(math, {"__builtins__": {}}, {})  # digits/operators only, checked above
            if isinstance(v, (int, float)): return f"{math} = {v}"
        except Exception: pass
    if bn:
        return f'বুঝেছি! আপনি বললেন: "{q}"\n\nআমি এখন ডেমো মোডে আছি। Settings-এ নিজের API key বসালে আসল AI উত্তর দেব।'
    return f'Got it! You said: "{q}"\n\nI\'m in demo mode right now. Add your API key in Settings for real AI answers.'

def ai_reply(history):
    cfg = load_settings()
    body = json.dumps({"model": cfg["model"], "messages": [
        {"role": "system", "content": "You are NovaMind AI, a friendly assistant. Reply in the user's language (Bengali script for Bengali)."},
        *history]}).encode()
    req = urllib.request.Request(cfg["api_base"].rstrip("/") + "/chat/completions", data=body,
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + cfg["api_key"]})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read())
    return data["choices"][0]["message"]["content"]

# ---------- Code runner (sandbox notes in README) ----------
def run_code(code):
    """Run Python in a subprocess: 5s timeout, temp cwd, minimal env, capped output.
    NOTE: this is a basic sandbox for local/personal use, NOT safe for untrusted
    public users — use Docker/gVisor/Firecracker isolation before exposing publicly."""
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "main.py"; f.write_text(code[:20000])
        try:
            p = subprocess.run([sys.executable, "-I", str(f)], cwd=td, timeout=5,
                capture_output=True, text=True,
                env={"PATH": os.environ.get("PATH", ""), "HOME": td, "PYTHONDONTWRITEBYTECODE": "1"})
            return {"stdout": p.stdout[:8000], "stderr": p.stderr[:4000], "exit_code": p.returncode}
        except subprocess.TimeoutExpired:
            return {"stdout": "", "stderr": "Timed out after 5 seconds.", "exit_code": -1}

# ---------- Auth / memory / plugins ----------
def hash_pw(pw, salt=None):
    salt=salt or secrets.token_hex(16)
    return salt+"$"+hashlib.pbkdf2_hmac("sha256",pw.encode(),bytes.fromhex(salt),120000).hex()
def check_pw(pw, stored):
    try: return hmac.compare_digest(hash_pw(pw, stored.split("$")[0]), stored)
    except Exception: return False
PLUGINS=[{"id":"web-search","name":"🌐 Web Search","desc":"Search the web (needs Search API in Settings)"},
 {"id":"code","name":"▶ Code Runner","desc":"Run Python code"},
 {"id":"image","name":"🖼️ Image Upload","desc":"Upload & preview images"},
 {"id":"file","name":"📎 Files","desc":"Upload documents"},
 {"id":"voice","name":"🎤 Voice","desc":"Talk & listen"},
 {"id":"memory","name":"🧠 Memory","desc":"NovaMind remembers your notes"}]
PLANS=[{"id":"free","name":"Free","price":"$0","features":["Demo chat","10 chats","Basic tools"]},
 {"id":"plus","name":"Plus","price":"$9/mo","features":["Real AI (your API key)","Unlimited chats","Memory + plugins"]},
 {"id":"pro","name":"Pro","price":"$19/mo","features":["Everything in Plus","Priority tools","Team workspace (soon)"]}]

# ---------- HTTP ----------
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)
    def current_user(self):
        tok=""
        auth=self.headers.get("Authorization","")
        if auth.startswith("Bearer "): tok=auth[7:]
        if not tok:
            m=re.search(r"novamind_token=([^;]+)", self.headers.get("Cookie",""))
            if m: tok=m.group(1)
        if not tok: return None
        conn=db(); r=conn.execute("SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=?",(tok,)).fetchone()
        return dict(r) if r else None
    def read_json(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/health":
            return self.send_json({"ok": True, "app": "NovaMind AI",
                                   "mode": "ai" if load_settings()["api_key"] else "demo"})
        if path == "/api/me":
            u=self.current_user()
            return self.send_json({"user":({k:u[k] for k in ("id","email","name","plan")} if u else None)})
        if path == "/api/plugins": return self.send_json(PLUGINS)
        if path == "/api/plans": return self.send_json(PLANS)
        if path == "/api/memories":
            u=self.current_user()
            if not u: return self.send_json({"error":"login required"},401)
            conn=db(); rows=conn.execute("SELECT id,text,created FROM memories WHERE user_id=? ORDER BY id DESC",(u["id"],)).fetchall()
            return self.send_json([dict(r) for r in rows])
        if path == "/api/settings":
            cfg = load_settings()
            return self.send_json({"api_base": cfg["api_base"], "model": cfg["model"],
                                   "has_key": bool(cfg["api_key"]),
                                   "search_api_url": cfg.get("search_api_url",""),
                                   "has_search_key": bool(cfg.get("search_api_key"))})
        if path == "/api/chats":
            conn = db()
            u=self.current_user()
            rows = conn.execute("SELECT * FROM chats WHERE user_id IS ? ORDER BY created DESC",(u["id"] if u else None,)).fetchall() if False else conn.execute("SELECT * FROM chats WHERE (user_id=? OR (? IS NULL AND user_id IS NULL)) ORDER BY created DESC",(u["id"] if u else None,u["id"] if u else None)).fetchall()
            return self.send_json([dict(r) for r in rows])
        m = re.fullmatch(r"/api/chats/([\w-]+)", path)
        if m:
            conn = db()
            chat = conn.execute("SELECT * FROM chats WHERE id=?", (m.group(1),)).fetchone()
            if not chat: return self.send_json({"error": "not found"}, 404)
            msgs = conn.execute("SELECT role,content FROM messages WHERE chat_id=? ORDER BY id",
                                 (m.group(1),)).fetchall()
            return self.send_json({**dict(chat), "messages": [dict(x) for x in msgs]})
        if path.startswith("/uploads/"):
            f = UPLOADS / Path(unquote(path[9:])).name
            if f.exists() and f.is_file():
                data = f.read_bytes()
                self.send_response(200); self.send_header("Content-Length", str(len(data)))
                self.end_headers(); return self.wfile.write(data)
            return self.send_json({"error": "not found"}, 404)
        # static frontend
        f = PUBLIC / ("index.html" if path in ("/", "") else Path(unquote(path)).name)
        if f.exists() and f.suffix in (".html", ".css", ".js"):
            data = f.read_bytes()
            ctype = {".html": "text/html", ".css": "text/css", ".js": "text/javascript"}[f.suffix]
            self.send_response(200); self.send_header("Content-Type", ctype + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data))); self.end_headers()
            return self.wfile.write(data)
        return self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            if path in ("/api/auth/register","/api/auth/login"):
                d=self.read_json(); email=(d.get("email") or "").strip().lower(); pw=d.get("password") or ""; name=(d.get("name") or email.split("@")[0]).strip()
                if "@" not in email or len(pw)<6: return self.send_json({"error":"valid email + password 6+ chars"},400)
                conn=db()
                if path.endswith("register"):
                    if conn.execute("SELECT 1 FROM users WHERE email=?",(email,)).fetchone(): return self.send_json({"error":"email already registered"},409)
                    cur=conn.execute("INSERT INTO users(email,name,pw_hash,created) VALUES(?,?,?,?)",(email,name,hash_pw(pw),time.time())); uid=cur.lastrowid
                else:
                    r=conn.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
                    if not r or not check_pw(pw,r["pw_hash"]): return self.send_json({"error":"wrong email or password"},401)
                    uid=r["id"]; name=r["name"]
                tok=secrets.token_urlsafe(32)
                conn.execute("INSERT INTO sessions VALUES(?,?,?)",(tok,uid,time.time())); conn.commit()
                u=dict(conn.execute("SELECT id,email,name,plan FROM users WHERE id=?",(uid,)).fetchone())
                return self.send_json({"token":tok,"user":u})
            if path == "/api/auth/logout":
                tok=(self.headers.get("Authorization","")[7:] if self.headers.get("Authorization","").startswith("Bearer ") else "")
                conn=db(); conn.execute("DELETE FROM sessions WHERE token=?",(tok,)); conn.commit()
                return self.send_json({"ok":True})
            if path == "/api/memories":
                u=self.current_user()
                if not u: return self.send_json({"error":"login required"},401)
                text=(self.read_json().get("text") or "").strip()
                if not text: return self.send_json({"error":"empty memory"},400)
                conn=db(); cur=conn.execute("INSERT INTO memories(user_id,text,created) VALUES(?,?,?)",(u["id"],text[:500],time.time())); conn.commit()
                return self.send_json({"id":cur.lastrowid,"text":text},201)
            if path == "/api/subscribe":
                u=self.current_user()
                if not u: return self.send_json({"error":"login required"},401)
                plan=self.read_json().get("plan")
                if plan not in ("free","plus","pro"): return self.send_json({"error":"unknown plan"},400)
                conn=db(); conn.execute("UPDATE users SET plan=? WHERE id=?",(plan,u["id"])); conn.commit()
                return self.send_json({"ok":True,"plan":plan,"note":"Demo only — no real payment charged. Connect Stripe/Paddle/bKash for real billing."})
            if path == "/api/search":
                q=(self.read_json().get("query") or "").strip()
                if not q: return self.send_json({"error":"empty query"},400)
                cfg=load_settings()
                if not cfg.get("search_api_url"):
                    return self.send_json({"query":q,"results":[],"note":"Web search not configured. Add a Search API URL+key in Settings (e.g. Tavily/Bing/Brave) for live results."})
                try:
                    url=cfg["search_api_url"].replace("{q}",urllib.parse.quote(q))
                    req=urllib.request.Request(url,headers={"Authorization":"Bearer "+cfg.get("search_api_key",""),"Accept":"application/json"})
                    with urllib.request.urlopen(req,timeout=20) as r: data=json.loads(r.read())
                    return self.send_json({"query":q,"results":data})
                except Exception as e: return self.send_json({"error":f"search failed: {e}"},502)
            if path == "/api/chats":
                cid = uuid.uuid4().hex[:12]
                u=self.current_user(); conn = db(); conn.execute("INSERT INTO chats(id,title,created,user_id) VALUES(?,?,?,?)", (cid, "New chat", time.time(), u["id"] if u else None))
                conn.commit(); return self.send_json({"id": cid, "title": "New chat"}, 201)
            m = re.fullmatch(r"/api/chats/([\w-]+)/messages", path)
            if m:
                content = (self.read_json().get("content") or "").strip()
                if not content: return self.send_json({"error": "empty message"}, 400)
                conn = db(); cid = m.group(1)
                if not conn.execute("SELECT 1 FROM chats WHERE id=?", (cid,)).fetchone():
                    return self.send_json({"error": "chat not found"}, 404)
                first = conn.execute("SELECT COUNT(*) c FROM messages WHERE chat_id=?", (cid,)).fetchone()["c"] == 0
                conn.execute("INSERT INTO messages(chat_id,role,content,created) VALUES(?,?,?,?)",
                             (cid, "user", content, time.time()))
                if first: conn.execute("UPDATE chats SET title=? WHERE id=?", (content[:42], cid))
                conn.commit()
                history = [dict(r) for r in conn.execute(
                    "SELECT role,content FROM messages WHERE chat_id=? ORDER BY id", (cid,))]
                u=self.current_user(); mems=[]
                if u: mems=[r["text"] for r in conn.execute("SELECT text FROM memories WHERE user_id=? ORDER BY id DESC LIMIT 10",(u["id"],))]
                if re.search(r"remember|মনে রাখ", content, re.I) and u:
                    note=re.sub(r"^(please\s+)?(remember( that)?|মনে রাখো?)[:\s]*","",content,flags=re.I).strip()
                    if note: conn.execute("INSERT INTO memories(user_id,text,created) VALUES(?,?,?)",(u["id"],note[:500],time.time())); conn.commit()
                try:
                    if load_settings()["api_key"]:
                        hist=([{"role":"system","content":"User memories: "+"; ".join(mems)}] if mems else [])+history
                        reply = ai_reply(hist)
                    else: reply = demo_reply(content)
                except Exception as e:
                    reply = f"⚠️ API error: {e}. Check Settings (key, base URL, model)."
                conn.execute("INSERT INTO messages(chat_id,role,content,created) VALUES(?,?,?,?)",
                             (cid, "assistant", reply, time.time())); conn.commit()
                return self.send_json({"role": "assistant", "content": reply})
            if path == "/api/settings":
                data = self.read_json(); cfg = load_settings()
                for k in ("api_base", "model", "search_api_url"):
                    if data.get(k): cfg[k] = str(data[k]).strip()
                if "api_key" in data: cfg["api_key"] = str(data["api_key"] or "").strip()
                if data.get("search_api_key"): cfg["search_api_key"]=str(data["search_api_key"]).strip()
                save_settings(cfg)
                return self.send_json({"ok": True, "has_key": bool(cfg["api_key"])})
            if path == "/api/upload":
                return self.handle_upload()
            if path == "/api/run":
                code = self.read_json().get("code") or ""
                if not code.strip(): return self.send_json({"error": "empty code"}, 400)
                return self.send_json(run_code(code))
            return self.send_json({"error": "not found"}, 404)
        except Exception as e:
            return self.send_json({"error": str(e)}, 500)

    def handle_upload(self):
        ctype = self.headers.get("Content-Type", "")
        m = re.search(r"boundary=(.+)", ctype)
        n = int(self.headers.get("Content-Length", 0))
        if not m or n == 0: return self.send_json({"error": "multipart form expected"}, 400)
        if n > MAX_UPLOAD: return self.send_json({"error": "file too large (max 10 MB)"}, 413)
        raw = self.rfile.read(n); boundary = m.group(1).strip().strip('"').encode()
        for part in raw.split(b"--" + boundary):
            head, _, body = part.partition(b"\r\n\r\n")
            if b"filename=" not in head: continue
            name = re.search(rb'filename="([^"]*)"', head).group(1).decode(errors="ignore")
            if not name: continue
            safe = re.sub(r"[^\w.\-]", "_", Path(name).name) or "file"
            final = f"{uuid.uuid4().hex[:8]}_{safe}"
            (UPLOADS / final).write_bytes(body.rstrip(b"\r\n"))
            return self.send_json({"ok": True, "name": safe, "url": "/uploads/" + final,
                                   "size": len(body.rstrip(b"\r\n"))}, 201)
        return self.send_json({"error": "no file found"}, 400)

    def do_DELETE(self):
        mm=re.fullmatch(r"/api/memories/(\d+)", urlparse(self.path).path)
        if mm:
            u=self.current_user()
            if not u: return self.send_json({"error":"login required"},401)
            conn=db(); conn.execute("DELETE FROM memories WHERE id=? AND user_id=?",(int(mm.group(1)),u["id"])); conn.commit()
            return self.send_json({"ok":True})
        m = re.fullmatch(r"/api/chats/([\w-]+)", urlparse(self.path).path)
        if m:
            conn = db()
            conn.execute("DELETE FROM messages WHERE chat_id=?", (m.group(1),))
            conn.execute("DELETE FROM chats WHERE id=?", (m.group(1),)); conn.commit()
            return self.send_json({"ok": True})
        return self.send_json({"error": "not found"}, 404)

if __name__ == "__main__":
    db().close()
    print(f"NovaMind AI running at http://localhost:{PORT}  (mode: "
          f"{'AI' if load_settings()['api_key'] else 'demo'})")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
