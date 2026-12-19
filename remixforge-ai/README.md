# RemixForge AI

**One idea. Infinite possibilities.**

RemixForge AI is an open-source creative transformation workspace. Give it one rough idea and generate multiple practical deliverables: website concepts, app concepts, business plans, social content, marketing campaigns, AI prompt packs, and developer specifications.

> This is an early MVP. The goal is to build a useful, modular tool in public—not to claim that every feature is unprecedented.

## Features

- One idea → multiple output types
- Seven selectable transformation modes
- Demo mode works without an API key
- Optional OpenAI-compatible generation through a server-side API
- API keys stay on the server in `.env`
- Copy individual results or all results
- Responsive dark interface
- Basic input validation and health endpoint

## Requirements

- Node.js 20+
- npm
- Optional: an OpenAI API key for AI-generated outputs

## Run locally

```bash
git clone https://github.com/YOUR_USERNAME/remixforge-ai.git
cd remixforge-ai
npm install
cp .env.example .env
npm start
```

Open <http://localhost:3000>.

On Windows PowerShell, use:

```powershell
Copy-Item .env.example .env
```

Without an API key the app runs in demo mode. To enable AI generation, add your key to `.env`:

```env
OPENAI_API_KEY=your_key_here
OPENAI_MODEL=gpt-4o-mini
PORT=3000
```

Never commit `.env` or expose an API key in frontend JavaScript.

## API

### `GET /api/health`

Returns a small health response.

### `POST /api/generate`

Request:

```json
{
  "idea": "A platform that helps local shops sell online",
  "modes": ["website", "app", "developer"]
}
```

The response contains a `results` array. If no API key is configured, the server returns demo outlines.

## Architecture

```text
Browser (HTML/CSS/JS)
        |
        | POST /api/generate
        v
Express server
        |
        +-- Demo generator (no key)
        |
        +-- AI provider API (server-side key)
```

## Roadmap

- [ ] Provider adapter interface (OpenAI-compatible, local models)
- [ ] Export results to Markdown, JSON and ZIP
- [ ] Save projects locally
- [ ] Custom transformation templates
- [ ] Shareable project links
- [ ] Plugin/extension API
- [ ] Add automated tests and CI
- [ ] Add screenshots and a hosted demo

## Contributing

Issues and pull requests are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md).

## Security

Please do not report security vulnerabilities in public issues. See [SECURITY.md](SECURITY.md).

## License

MIT. See [LICENSE](LICENSE).
