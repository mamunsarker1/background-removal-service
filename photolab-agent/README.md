# 📸 PhotoLab Agent

**Self-hosted, one-file Python agent for product sellers and retouching studios.**
Your photos never leave your computer — no cloud upload, no account, no fees.

![python](https://img.shields.io/badge/python-3.9%2B-blue) ![license](https://img.shields.io/badge/license-MIT-green) ![self-hosted](https://img.shields.io/badge/self--hosted-yes-a3e635)

## What it does

- ⬜ **Marketplace white background** — drop a product photo, get a pure-white,
  square, 2000×2000 JPG ready for Daraz / Amazon / eBay / Facebook Shop.
  Transparent PNGs are composited on white; any photo is padded to a clean square.
- 📦 **Batch mode** — convert a whole folder of product photos at once.
- 💬 **Instant studio quotes** — service + image count → total with bulk discount
  (10% off 100+, 20% off 500+).
- ✉️ **Ready-to-send client replies** — with free-sample offer, generated in one click.
- 🌐 **Web UI + JSON API + CLI** — all in a single `agent.py`.

## Run

```bash
python3 agent.py
# open http://localhost:8765
```

Quote / reply / API need **zero dependencies**. The image tool needs Pillow:

```bash
pip install pillow
```

## CLI

```bash
python3 agent.py quote --service clipping --count 100
python3 agent.py reply --name Alex --service ghost --count 50
python3 agent.py whitebg photo.png out.jpg --size 2000
python3 agent.py whitebg ./photos ./done --size 2000   # whole folder
```

## API

| Endpoint | What |
|---|---|
| `GET /api/services` | service list + prices |
| `GET /api/quote?service=clipping&count=100` | price quote JSON |
| `GET /api/reply?service=ghost&count=50&name=Alex` | client reply text |
| `POST /api/whitebg` `{"image": "<base64>", "size": 2000}` | white square JPG (base64) |
| `GET /health` | version check |

## Why self-hosted?

Online background tools upload your product photos to someone else's server and
charge per image. PhotoLab Agent runs on your own PC — private, free, unlimited.

Services from $0.29/image · 24h delivery · free sample first.

By **PhotoLab Retouching** — https://mamunsarker1.github.io/background-removal-service/photolabretouching/

MIT License — use it, fork it, star it ⭐
