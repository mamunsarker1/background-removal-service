# 📸 PhotoLab Agent

Self-hosted, zero-dependency Python agent for photo-retouching studios:
instant price quotes (with bulk discount) + ready-to-send client replies
with a free-sample offer. Trending-style: one file, runs anywhere.

## Run (web UI + API)
```bash
python3 agent.py
# open http://localhost:8765
```

## CLI
```bash
python3 agent.py quote --service clipping --count 100
python3 agent.py reply --name Alex --service ghost --count 50
```

## API
- `GET /api/services`
- `GET /api/quote?service=clipping&count=100`
- `GET /api/reply?service=ghost&count=50&name=Alex`

Services from $0.29/image · 10% off 100+ · 20% off 500+ · 24h delivery · free sample.

By PhotoLab Retouching — https://mamunsarker1.github.io/background-removal-service/photolabretouching/
