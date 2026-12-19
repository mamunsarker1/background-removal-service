from agent import quote, reply, whitebg_bytes
assert quote("clipping", 100)["total_usd"] == 26.1
assert quote("clipping", 500)["bulk_discount_pct"] == 20
assert "free sample" in reply("Alex", "ghost", 50)
try:
    import io
    from PIL import Image
    src = Image.new("RGBA", (400, 200), (0, 0, 0, 0))
    buf = io.BytesIO(); src.save(buf, "PNG")
    out = Image.open(io.BytesIO(whitebg_bytes(buf.getvalue(), size=500)))
    assert out.size == (500, 500)
    assert all(c > 250 for c in out.getpixel((2, 2)))
except ImportError:
    print("Pillow missing, image test skipped")
print("OK")
