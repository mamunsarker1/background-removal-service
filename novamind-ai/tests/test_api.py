import json, os, subprocess, sys, time, unittest, urllib.request
from pathlib import Path

ROOT = Path(__file__).parent.parent
PORT = "18765"
BASE = f"http://127.0.0.1:{PORT}"

def call(method, path, body=None, raw=None, ctype="application/json"):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": ctype})
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status, json.loads(r.read() or b"{}")

class TestNovaMind(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = {**os.environ, "PORT": PORT}
        env.pop("OPENAI_API_KEY", None)
        cls.proc = subprocess.Popen([sys.executable, "app.py"], cwd=ROOT, env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try:
                call("GET", "/api/health"); return
            except Exception:
                time.sleep(0.2)
        raise RuntimeError("server did not start")

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate(); cls.proc.wait(timeout=5)

    def test_health_demo(self):
        _, d = call("GET", "/api/health")
        self.assertTrue(d["ok"]); self.assertEqual(d["mode"], "demo")

    def test_chat_flow_bengali(self):
        _, c = call("POST", "/api/chats", {})
        _, r = call("POST", f"/api/chats/{c['id']}/messages", {"content": "তোমার নাম কী?"})
        self.assertIn("NovaMind", r["content"])
        _, full = call("GET", f"/api/chats/{c['id']}")
        self.assertEqual(len(full["messages"]), 2)
        call("DELETE", f"/api/chats/{c['id']}")

    def test_maths(self):
        _, c = call("POST", "/api/chats", {})
        _, r = call("POST", f"/api/chats/{c['id']}/messages", {"content": "25 * 4 + 10"})
        self.assertIn("110", r["content"])

    def test_settings_key_write_only(self):
        call("POST", "/api/settings", {"api_key": "sk-test-dummy", "model": "gpt-4o-mini"})
        _, s = call("GET", "/api/settings")
        self.assertTrue(s["has_key"]); self.assertNotIn("api_key", s)
        call("POST", "/api/settings", {"api_key": ""})  # back to demo

    def test_upload(self):
        boundary = "----testboundary"
        raw = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
               f"filename=\"hello.txt\"\r\nContent-Type: text/plain\r\n\r\n"
               f"hello novamind\r\n--{boundary}--\r\n").encode()
        status, d = call("POST", "/api/upload", raw=raw,
                         ctype=f"multipart/form-data; boundary={boundary}")
        self.assertEqual(status, 201); self.assertTrue(d["url"].startswith("/uploads/"))
        with urllib.request.urlopen(BASE + d["url"], timeout=5) as r:
            self.assertIn(b"hello novamind", r.read())

    def test_run_code(self):
        _, d = call("POST", "/api/run", {"code": "print(6*7)"})
        self.assertIn("42", d["stdout"]); self.assertEqual(d["exit_code"], 0)

    def test_run_timeout(self):
        _, d = call("POST", "/api/run", {"code": "import time; time.sleep(30)"})
        self.assertEqual(d["exit_code"], -1)

if __name__ == "__main__":
    unittest.main()

class TestUpgrade(unittest.TestCase):
    # uses same server via separate port setup in setUpClass of main class? standalone:
    @classmethod
    def setUpClass(cls):
        import subprocess, sys, time, os
        env={**os.environ,"PORT":"18766"}; env.pop("OPENAI_API_KEY",None)
        cls.proc=subprocess.Popen([sys.executable,"app.py"],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        cls.base="http://127.0.0.1:18766"
        for _ in range(50):
            try:
                urllib.request.urlopen(cls.base+"/api/health",timeout=2); return
            except Exception: time.sleep(0.2)
        raise RuntimeError("no server")
    @classmethod
    def tearDownClass(cls): cls.proc.terminate(); cls.proc.wait(timeout=5)
    def call2(self,method,path,body=None,token=None):
        data=json.dumps(body).encode() if body is not None else None
        h={"Content-Type":"application/json"}
        if token: h["Authorization"]="Bearer "+token
        req=urllib.request.Request(self.base+path,data=data,method=method,headers=h)
        with urllib.request.urlopen(req,timeout=10) as r: return r.status,json.loads(r.read() or b"{}")
    def test_auth_memory_plan_search_plugins(self):
        import uuid
        email=f"u{uuid.uuid4().hex[:8]}@example.com"
        _,d=self.call2("POST","/api/auth/register",{"name":"Test","email":email,"password":"secret123"})
        tok=d["token"]; self.assertEqual(d["user"]["plan"],"free")
        _,d2=self.call2("POST","/api/auth/login",{"email":email,"password":"secret123"})
        self.assertIn("token",d2)
        _,m=self.call2("POST","/api/memories",{"text":"I live in Sirajganj"},tok)
        _,mems=self.call2("GET","/api/memories",token=tok); self.assertTrue(any("Sirajganj" in x["text"] for x in mems))
        _,sub=self.call2("POST","/api/subscribe",{"plan":"plus"},tok); self.assertEqual(sub["plan"],"plus")
        _,sr=self.call2("POST","/api/search",{"query":"dhaka weather"},tok); self.assertIn("note",sr)
        _,pl=self.call2("GET","/api/plugins"); self.assertGreaterEqual(len(pl),5)
        _,plans=self.call2("GET","/api/plans"); self.assertEqual(len(plans),3)
