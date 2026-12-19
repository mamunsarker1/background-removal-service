const idea = document.querySelector("#idea");
const count = document.querySelector("#char-count");
const generate = document.querySelector("#generate");
const statusBox = document.querySelector("#status");
const resultsSection = document.querySelector("#results-section");
const resultsBox = document.querySelector("#results");
let latestResults = [];

idea.addEventListener("input", () => count.textContent = idea.value.length);

document.querySelector("#select-all").addEventListener("click", () => {
  document.querySelectorAll(".mode-card input").forEach(input => input.checked = true);
});

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"
  })[char]);
}

function renderResults(results) {
  latestResults = results;
  resultsBox.innerHTML = "";
  for (const item of results) {
    const card = document.createElement("article");
    card.className = "result-card";
    const title = escapeHtml(item.title || item.mode || "Result");
    const content = escapeHtml(item.content || "");
    card.innerHTML = `<h3>${title}</h3><div class="result-content">${content}</div><button class="copy-one">Copy this result</button>`;
    card.querySelector("button").addEventListener("click", async () => {
      await navigator.clipboard.writeText(`${item.title || item.mode}\n\n${item.content || ""}`);
      card.querySelector("button").textContent = "Copied ✓";
    });
    resultsBox.appendChild(card);
  }
  resultsSection.hidden = false;
}

generate.addEventListener("click", async () => {
  const text = idea.value.trim();
  const modes = [...document.querySelectorAll(".mode-card input:checked")].map(input => input.value);
  if (text.length < 8) { statusBox.textContent = "Add a little more detail to your idea (at least 8 characters)."; return; }
  if (!modes.length) { statusBox.textContent = "Choose at least one output type."; return; }

  generate.disabled = true;
  generate.textContent = "Forging your idea…";
  statusBox.textContent = "Working on your transformations.";
  try {
    const response = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ idea: text, modes })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Generation failed.");
    renderResults(data.results || []);
    statusBox.textContent = data.demo
      ? "Demo mode: add an AI key to .env for tailored AI results."
      : "Your transformations are ready.";
    resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    statusBox.textContent = error.message;
  } finally {
    generate.disabled = false;
    generate.innerHTML = '<span>✦</span> Forge my idea <span class="arrow">→</span>';
  }
});

document.querySelector("#copy-all").addEventListener("click", async () => {
  const text = latestResults.map(item => `# ${item.title || item.mode}\n\n${item.content || ""}`).join("\n\n---\n\n");
  await navigator.clipboard.writeText(text);
  document.querySelector("#copy-all").textContent = "Copied ✓";
});
