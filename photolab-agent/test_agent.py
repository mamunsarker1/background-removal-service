from agent import quote, reply
assert quote("clipping", 100)["total_usd"] == 26.1
assert quote("clipping", 500)["bulk_discount_pct"] == 20
assert "free sample" in reply("Alex", "ghost", 50)
print("OK")
