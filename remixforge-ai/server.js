import express from "express";
import dotenv from "dotenv";
import path from "node:path";
import { fileURLToPath } from "node:url";

dotenv.config();
const app = express();
const port = Number(process.env.PORT || 3000);
const __dirname = path.dirname(fileURLToPath(import.meta.url));

app.use(express.json({ limit: "1mb" }));
app.use(express.static(path.join(__dirname, "public")));

const MODES = {
  website: "A concise website brief with target audience, page structure, visual direction, key sections, and a clear call to action.",
  app: "A mobile or web app product brief with user problem, core user flow, 5 key screens, MVP features, and accessibility notes.",
  business: "A practical business concept with customer, problem, value proposition, revenue model, launch steps, risks, and validation experiment.",
  social: "A 7-day social content pack with hooks, post concepts, captions, and platform suggestions. Avoid fake claims.",
  marketing: "A lean marketing campaign with positioning, audience segments, message pillars, 3 campaign ideas, and measurable KPIs.",
  prompts: "A set of 5 reusable, detailed AI prompts. Include role, context, task, constraints, and output format.",
  developer: "A developer-ready technical specification with user stories, functional requirements, data model, API outline, architecture, and acceptance criteria."
};

function demoGenerate(idea, selectedModes) {
  return selectedModes.map((mode) => {
    const label = MODES[mode] ? mode : "developer";
    return {
      mode: label,
      title: `${idea.trim().slice(0, 58)} — ${label} direction`,
      content: [
        `## Goal\nTurn “${idea.trim()}” into a useful, testable ${label} deliverable.`,
        `## Recommended approach\n${MODES[label]}`,
        "## First steps\n1. Identify the primary user and the problem.\n2. Define the smallest useful version.\n3. Build a clickable or usable prototype.\n4. Test with 5 real users and record friction.\n5. Improve based on evidence.",
        "## Validation\nMeasure whether users understand the value, complete the main task, and would use or recommend the result.",
        "## Important\nThis is a demo-mode outline. Add an AI provider key on the server to generate tailored results."
      ].join("\n\n")
    };
  });
}

app.post("/api/generate", async (req, res) => {
  try {
    const idea = String(req.body?.idea || "").trim();
    const modes = Array.isArray(req.body?.modes) ? req.body.modes.slice(0, 7) : [];
    if (idea.length < 8) return res.status(400).json({ error: "Please enter an idea with at least 8 characters." });
    if (idea.length > 2000) return res.status(400).json({ error: "Idea is too long (maximum 2,000 characters)." });
    if (!modes.length) return res.status(400).json({ error: "Choose at least one output." });

    if (!process.env.OPENAI_API_KEY) {
      return res.json({ demo: true, results: demoGenerate(idea, modes) });
    }

    const prompt = `You are RemixForge, a practical creative transformation engine.
Transform the user's idea into each requested deliverable.
Be specific, realistic, and concise. Do not invent market research, statistics, or facts.
Return valid JSON only, in this exact shape:
{"results":[{"mode":"mode-key","title":"short title","content":"Markdown content"}]}
User idea:
${idea}
Requested deliverables:
${modes.map(m => `${m}: ${MODES[m] || "A useful structured deliverable."}`).join("\n")}`;

    const response = await fetch("https://api.openai.com/v1/chat/completions", {
      method: "POST",
      headers: {
        "Authorization": `Bearer ${process.env.OPENAI_API_KEY}`,
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        model: process.env.OPENAI_MODEL || "gpt-4o-mini",
        temperature: 0.7,
        response_format: { type: "json_object" },
        messages: [
          { role: "system", content: "Return only valid JSON. Never include markdown fences." },
          { role: "user", content: prompt }
        ]
      })
    });

    if (!response.ok) {
      const detail = await response.text();
      return res.status(502).json({ error: "AI provider request failed.", detail: detail.slice(0, 500) });
    }
    const data = await response.json();
    const raw = data.choices?.[0]?.message?.content || "{}";
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed.results)) throw new Error("AI response did not contain a results array.");
    res.json({ demo: false, results: parsed.results });
  } catch (error) {
    res.status(500).json({ error: error.message || "Unexpected server error." });
  }
});

app.get("/api/health", (_req, res) => res.json({ ok: true, app: "RemixForge AI" }));

app.get("*", (_req, res) => res.sendFile(path.join(__dirname, "public", "index.html")));

app.listen(port, () => console.log(`RemixForge AI running at http://localhost:${port}`));
