#!/usr/bin/env python3
"""PhotoLab Agent — self-hosted price calculator + client reply generator.
No dependencies. Run: python3 agent.py  -> http://localhost:8765
CLI: python3 agent.py quote --service clipping --count 100
     python3 agent.py reply --name Alex --service ghost --count 50
"""
import argparse, json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

SERVICES = {
 "clipping": ("Clipping Path / Background Removal", 0.29),
 "masking": ("Image Masking", 0.49), "shadow": ("Shadow Creation", 0.49),
 "ghost": ("Ghost Mannequin", 0.99), "product": ("Product Retouching", 0.99),
 "jewelry": ("Jewelry Retouching", 1.99), "realestate": ("Real Estate Editing", 0.99),
 "wedding": ("Wedding Retouching", 0.99), "restore": ("Photo Restoration", 2.99),
}
SITE = "https://mamunsarker1.github.io/background-removal-service/photolabretouching/"

def quote(service, count):
    name, unit = SERVICES[service]; count = max(1, int(count))
    discount = 0.20 if count >= 500 else 0.10 if count >= 100 else 0.0
    total = round(unit * count * (1 - discount), 2)
    return {"service": name, "count": count, "unit_usd": unit,
            "bulk_discount_pct": int(discount*100), "total_usd": total,
            "delivery": "24 hours", "free_sample": True, "website": SITE}

def reply(name="there", service="clipping", count=10):
    q = quote(service, count)
    return (f"Hi {name}, thanks for reaching out! I can do your {q['service'].lower()} "
      f"({count} images) for ${q['total_usd']:.2f} total"
      + (f" including {q['bulk_discount_pct']}% bulk discount" if q['bulk_discount_pct'] else "")
      + f", delivery within 24 hours. Send 2-3 images and I'll do a free sample first "
        f"so you can check quality before ordering. Details: {SITE} — PhotoLab Retouching")

HTML = """<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>
<title>PhotoLab Agent</title><style>body{font-family:system-ui;background:#0b1220;color:#e5e7eb;display:grid;place-items:center;min-height:100vh;margin:0}
.card{background:#111827;padding:28px;border-radius:18px;width:min(480px,92vw)}select,input,button{width:100%;padding:12px;margin:8px 0;border-radius:10px;border:1px solid #374151;background:#1f2937;color:#fff}
button{background:#a3e635;color:#111;font-weight:700}pre{white-space:pre-wrap;background:#030712;padding:14px;border-radius:10px}</style>
<div class=card><h1>📸 PhotoLab Agent</h1><p>Instant price + client reply. Free sample included.</p>
<select id=s></select><input id=n type=number value=100 min=1><input id=name placeholder='Client name'>
<button onclick=go()>Get Quote + Reply</button><pre id=o></pre></div>
<script>fetch('/api/services').then(r=>r.json()).then(d=>{s.innerHTML=Object.entries(d).map(([k,v])=>`<option value=${k}>${v[0]} — $${v[1]}</option>`).join('')});
async function go(){let r=await fetch(`/api/reply?service=${s.value}&count=${n.value}&name=${encodeURIComponent(name.value||'there')}`);o.textContent=(await r.json()).reply}</script>"""

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path == "/": body, ct = HTML.encode(), "text/html"
            elif u.path == "/api/services": body, ct = json.dumps(SERVICES).encode(), "application/json"
            elif u.path == "/api/quote": body, ct = json.dumps(quote(q.get("service","clipping"), q.get("count",10))).encode(), "application/json"
            elif u.path == "/api/reply": body, ct = json.dumps({"reply": reply(q.get("name","there"), q.get("service","clipping"), q.get("count",10))}).encode(), "application/json"
            else: self.send_response(404); self.end_headers(); return
        except Exception as e:
            body, ct = json.dumps({"error": str(e)}).encode(), "application/json"
        self.send_response(200); self.send_header("Content-Type", ct); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass

if __name__ == "__main__":
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest="cmd")
    for c in ("quote", "reply"):
        s = sub.add_parser(c); s.add_argument("--service", default="clipping", choices=SERVICES)
        s.add_argument("--count", type=int, default=10); s.add_argument("--name", default="there")
    a = p.parse_args()
    if a.cmd == "quote": print(json.dumps(quote(a.service, a.count), indent=2))
    elif a.cmd == "reply": print(reply(a.name, a.service, a.count))
    else: print("PhotoLab Agent: http://localhost:8765"); HTTPServer(("0.0.0.0", 8765), H).serve_forever()
