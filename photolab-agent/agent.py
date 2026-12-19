#!/usr/bin/env python3
"""PhotoLab Agent v2 — self-hosted studio agent + marketplace image maker.

One Python file. Your photos never leave your computer.

Run web UI:   python3 agent.py            -> http://localhost:8765
Price quote:  python3 agent.py quote --service clipping --count 100
Client reply: python3 agent.py reply --name Alex --service ghost --count 50
White BG:     python3 agent.py whitebg photo.png out.jpg --size 2000
Batch folder: python3 agent.py whitebg ./photos ./done --size 2000

The white-background / square-padding tool needs Pillow (pip install pillow).
Quote, reply, web UI and API work with zero dependencies.
"""
import argparse, base64, io, json, os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

SERVICES = {
    "clipping": ("Clipping Path / Background Removal", 0.29),
    "masking": ("Image Masking", 0.49),
    "shadow": ("Shadow Creation", 0.49),
    "ghost": ("Ghost Mannequin", 0.99),
    "product": ("Product Retouching", 0.99),
    "jewelry": ("Jewelry Retouching", 1.99),
    "realestate": ("Real Estate Editing", 0.99),
    "wedding": ("Wedding Retouching", 0.99),
    "restore": ("Photo Restoration", 2.99),
}
SITE = "https://mamunsarker1.github.io/background-removal-service/photolabretouching/"
VERSION = "2.0.0"


def quote(service, count):
    if service not in SERVICES:
        raise ValueError(f"unknown service: {service}")
    name, unit = SERVICES[service]
    count = max(1, int(count))
    discount = 0.20 if count >= 500 else 0.10 if count >= 100 else 0.0
    return {
        "service": name, "count": count, "unit_usd": unit,
        "bulk_discount_pct": int(discount * 100),
        "total_usd": round(unit * count * (1 - discount), 2),
        "delivery": "24 hours", "free_sample": True, "website": SITE,
    }


def reply(name="there", service="clipping", count=10):
    q = quote(service, count)
    return (
        f"Hi {name}, thanks for reaching out! I can do your {q['service'].lower()} "
        f"({count} images) for ${q['total_usd']:.2f} total"
        + (f" including {q['bulk_discount_pct']}% bulk discount" if q["bulk_discount_pct"] else "")
        + f", delivery within 24 hours. Send 2-3 images and I'll do a free sample first "
          f"so you can check quality before ordering. Details: {SITE} — PhotoLab Retouching"
    )


# ---------- image tool: pure-white, square, marketplace-ready ----------
def make_white_square(img, size=2000, margin_pct=6):
    """Composite transparency on pure white, pad to square, resize to size."""
    from PIL import Image
    img = img.convert("RGBA")
    white = Image.new("RGBA", img.size, (255, 255, 255, 255))
    img = Image.alpha_composite(white, img).convert("RGB")
    side = max(img.size)
    pad = int(side * margin_pct / 100)
    canvas = Image.new("RGB", (side + 2 * pad, side + 2 * pad), (255, 255, 255))
    canvas.paste(img, ((canvas.width - img.width) // 2, (canvas.height - img.height) // 2))
    if size and canvas.width != size:
        canvas = canvas.resize((size, size), Image.LANCZOS)
    return canvas


def whitebg_bytes(data, size=2000):
    from PIL import Image
    out = make_white_square(Image.open(io.BytesIO(data)), size=size)
    buf = io.BytesIO()
    out.save(buf, "JPEG", quality=92)
    return buf.getvalue()


def whitebg_path(src, dst, size=2000):
    """File -> file, or folder -> folder (batch). Returns list of outputs."""
    from PIL import Image
    exts = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
    if os.path.isdir(src):
        os.makedirs(dst, exist_ok=True)
        done = []
        for fn in sorted(os.listdir(src)):
            if os.path.splitext(fn)[1].lower() in exts:
                out = os.path.join(dst, os.path.splitext(fn)[0] + "_white.jpg")
                make_white_square(Image.open(os.path.join(src, fn)), size).save(out, quality=92)
                done.append(out)
        return done
    make_white_square(Image.open(src), size).save(dst, quality=92)
    return [dst]


HTML = """<!doctype html><html lang=en><meta charset=utf-8>
<meta name=viewport content='width=device-width,initial-scale=1'>
<title>PhotoLab Agent — white background maker + studio quotes</title>
<style>
body{font-family:system-ui;background:#0b1220;color:#e5e7eb;margin:0;padding:20px}
.wrap{max-width:860px;margin:auto}.card{background:#111827;padding:24px;border-radius:18px;margin:16px 0}
h1{margin:0}.sub{color:#9ca3af}select,input,button{width:100%;padding:12px;margin:8px 0;border-radius:10px;
border:1px solid #374151;background:#1f2937;color:#fff;box-sizing:border-box}
button{background:#a3e635;color:#111;font-weight:700;cursor:pointer}
pre{white-space:pre-wrap;background:#030712;padding:14px;border-radius:10px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}img{width:100%;border-radius:12px;background:#fff}
.drop{border:2px dashed #4b5563;border-radius:14px;padding:26px;text-align:center;cursor:pointer}
a{color:#a3e635}
</style><div class=wrap>
<h1>📸 PhotoLab Agent</h1>
<p class=sub>Self-hosted — your photos never leave this computer. সাদা ব্যাকগ্রাউন্ড + দাম হিসাব, একসাথে।</p>

<div class=card><h2>⬜ Marketplace White Background</h2>
<div class=drop id=drop>Drop a product photo here, or tap to choose<input type=file id=file accept=image/* hidden></div>
<label>Output size (px)<input id=size type=number value=2000 min=200 max=4000></label>
<div class=grid><div><p>Before</p><img id=before></div><div><p>After — pure white, square</p><img id=after></div></div>
<button id=dl disabled>Download white-background JPG</button>
<p class=sub>Transparent PNGs become pure white. Any photo is padded to a clean square for Daraz / Amazon / eBay / Facebook Shop.</p></div>

<div class=card><h2>💬 Instant Quote + Client Reply</h2>
<select id=s></select><input id=n type=number value=100 min=1><input id=name placeholder='Client name'>
<button onclick=go()>Get Quote + Reply</button><pre id=o></pre></div>
<p class=sub>By <a href='__SITE__'>PhotoLab Retouching</a> · from $0.29/image · free sample</p></div>
<script>
fetch('/api/services').then(r=>r.json()).then(d=>{s.innerHTML=Object.entries(d).map(([k,v])=>`<option value=${k}>${v[0]} — $${v[1]}</option>`).join('')});
async function go(){let r=await fetch(`/api/reply?service=${s.value}&count=${n.value}&name=${encodeURIComponent(name.value||'there')}`);o.textContent=(await r.json()).reply}
let outUrl=null;
async function process(f){before.src=URL.createObjectURL(f);
 const b64=await new Promise(res=>{let r=new FileReader();r.onload=()=>res(r.result.split(',')[1]);r.readAsDataURL(f)});
 let r=await fetch('/api/whitebg',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({image:b64,size:+size.value})});let d=await r.json();
 if(d.error){alert(d.error);return}
 after.src='data:image/jpeg;base64,'+d.image;outUrl=after.src;dl.disabled=false}
drop.onclick=()=>file.click();file.onchange=()=>file.files[0]&&process(file.files[0]);
drop.ondragover=e=>e.preventDefault();drop.ondrop=e=>{e.preventDefault();process(e.dataTransfer.files[0])};
dl.onclick=()=>{let a=document.createElement('a');a.href=outUrl;a.download='white-background.jpg';a.click()};
</script></html>""".replace("__SITE__", SITE)


class H(BaseHTTPRequestHandler):
    def _send(self, body, ct, code=200):
        self.send_response(code)
        self.send_header("Content-Type", ct)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path == "/":
                self._send(HTML.encode(), "text/html; charset=utf-8")
            elif u.path == "/api/services":
                self._send(json.dumps(SERVICES).encode(), "application/json")
            elif u.path == "/api/quote":
                self._send(json.dumps(quote(q.get("service", "clipping"), q.get("count", 10))).encode(), "application/json")
            elif u.path == "/api/reply":
                self._send(json.dumps({"reply": reply(q.get("name", "there"), q.get("service", "clipping"), q.get("count", 10))}).encode(), "application/json")
            elif u.path == "/health":
                self._send(json.dumps({"ok": True, "version": VERSION}).encode(), "application/json")
            else:
                self._send(b"not found", "text/plain", 404)
        except Exception as e:
            self._send(json.dumps({"error": str(e)}).encode(), "application/json", 400)

    def do_POST(self):
        if urlparse(self.path).path != "/api/whitebg":
            self._send(b"not found", "text/plain", 404)
            return
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 30 * 1024 * 1024:
                raise ValueError("image too large (max ~22MB)")
            d = json.loads(self.rfile.read(n))
            size = max(200, min(4000, int(d.get("size", 2000))))
            out = whitebg_bytes(base64.b64decode(d["image"]), size=size)
            self._send(json.dumps({"image": base64.b64encode(out).decode(),
                                   "size": size}).encode(), "application/json")
        except ImportError:
            self._send(json.dumps({"error": "Pillow not installed — run: pip install pillow"}).encode(), "application/json", 400)
        except Exception as e:
            self._send(json.dumps({"error": str(e)}).encode(), "application/json", 400)

    def log_message(self, *a):
        pass


def main():
    p = argparse.ArgumentParser(description="PhotoLab Agent v" + VERSION)
    sub = p.add_subparsers(dest="cmd")
    for c in ("quote", "reply"):
        s = sub.add_parser(c)
        s.add_argument("--service", default="clipping", choices=SERVICES)
        s.add_argument("--count", type=int, default=10)
        s.add_argument("--name", default="there")
    w = sub.add_parser("whitebg", help="white square marketplace image (file or folder)")
    w.add_argument("src"); w.add_argument("dst")
    w.add_argument("--size", type=int, default=2000)
    p.add_argument("--port", type=int, default=8765)
    a = p.parse_args()
    if a.cmd == "quote":
        print(json.dumps(quote(a.service, a.count), indent=2))
    elif a.cmd == "reply":
        print(reply(a.name, a.service, a.count))
    elif a.cmd == "whitebg":
        try:
            done = whitebg_path(a.src, a.dst, a.size)
        except ImportError:
            sys.exit("Pillow needed for whitebg: pip install pillow")
        print(f"done: {len(done)} image(s)")
        for d in done:
            print(" ", d)
    else:
        print(f"PhotoLab Agent v{VERSION}: http://localhost:{a.port}")
        HTTPServer(("0.0.0.0", a.port), H).serve_forever()


if __name__ == "__main__":
    main()
