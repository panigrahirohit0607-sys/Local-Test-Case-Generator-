const chatStream = document.getElementById("chatStream");
const welcomeState = document.getElementById("welcomeState");
const chatForm = document.getElementById("chatForm");
const promptInput = document.getElementById("promptInput");
const sendBtn = document.getElementById("sendBtn");
const composerHint = document.getElementById("composerHint");
const modelSelect = document.getElementById("modelSelect");
const healthBadge = document.getElementById("healthBadge");
const healthText = document.getElementById("healthText");
const viewTemplateBtn = document.getElementById("viewTemplateBtn");
const clearChatBtn = document.getElementById("clearChatBtn");
const templateModal = document.getElementById("templateModal");
const closeTemplateBtn = document.getElementById("closeTemplateBtn");
const templateContent = document.getElementById("templateContent");
const toastEl = document.getElementById("toast");

const chatHistory = [];
let isGenerating = false;

function showToast(message) {
  toastEl.textContent = message;
  toastEl.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => {
    toastEl.classList.add("hidden");
  }, 2400);
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function typeBadgeClass(typeStr) {
  const normalized = (typeStr || "functional").toLowerCase();
  if (normalized.includes("negative")) return "badge-type-negative";
  if (normalized.includes("edge")) return "badge-type-edge";
  if (normalized.includes("boundary")) return "badge-type-boundary";
  if (normalized.includes("security")) return "badge-type-security";
  if (normalized === "ui") return "badge-type-ui";
  return "badge-type-functional";
}

function priorityBadgeClass(prioStr) {
  const normalized = (prioStr || "medium").toLowerCase();
  if (normalized === "high") return "badge-prio-high";
  if (normalized === "low") return "badge-prio-low";
  return "badge-prio-medium";
}

async function refreshHealth() {
  try {
    const res = await fetch("/api/health");
    const health = await res.json();
    healthBadge.classList.remove("status-checking", "status-online", "status-offline");

    if (health.reachable) {
      healthBadge.classList.add("status-online");
      healthText.textContent = "Ollama Online";
      populateModels(health.installed_models || [], health.default_model || "llama3.2");
    } else {
      healthBadge.classList.add("status-offline");
      healthText.textContent = "Ollama Offline";
    }
  } catch {
    healthBadge.classList.remove("status-checking", "status-online");
    healthBadge.classList.add("status-offline");
    healthText.textContent = "Server Unreachable";
  }
}

function populateModels(models, defaultModel) {
  const previous = modelSelect.value;
  modelSelect.innerHTML = "";
  const list = models.length ? models : [defaultModel];
  for (const name of list) {
    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = name;
    modelSelect.appendChild(opt);
  }

  const preferred = list.find((m) => m === previous)
    || list.find((m) => m === defaultModel || m.startsWith(`${defaultModel}:`))
    || list[0];
  modelSelect.value = preferred;
}

function appendUserMessage(text) {
  welcomeState.classList.add("hidden");
  const row = el("div", "msg-row user");
  row.appendChild(el("div", "msg-role", "You"));
  row.appendChild(el("div", "user-bubble", text));
  chatStream.appendChild(row);
  chatStream.scrollTop = chatStream.scrollHeight;
}

function appendLoadingIndicator(modelName) {
  const row = el("div", "msg-row assistant");
  row.appendChild(el("div", "msg-role", `Ollama (${modelName})`));
  const card = el("div", "loading-card");
  card.appendChild(el("div", "spinner"));
  card.appendChild(el("span", "", `Generating structured test cases with ${modelName}...`));
  row.appendChild(card);
  chatStream.appendChild(row);
  chatStream.scrollTop = chatStream.scrollHeight;
  return row;
}

function buildCardGrid(testCases) {
  const grid = el("div", "tc-grid");
  for (const tc of testCases) {
    const card = el("article", "tc-card");

    const top = el("div", "tc-card-top");
    top.appendChild(el("span", "tc-id", tc.id));

    const badges = el("div", "badges");
    badges.appendChild(el("span", `badge ${typeBadgeClass(tc.type)}`, tc.type));
    badges.appendChild(el("span", `badge ${priorityBadgeClass(tc.priority)}`, `${tc.priority} Priority`));
    top.appendChild(badges);
    card.appendChild(top);

    card.appendChild(el("h4", "tc-title", tc.title));

    if (tc.preconditions && tc.preconditions.length) {
      card.appendChild(el("div", "tc-section-label", "Preconditions"));
      const preList = el("ul", "tc-list");
      tc.preconditions.forEach((p) => preList.appendChild(el("li", "", p)));
      card.appendChild(preList);
    }

    card.appendChild(el("div", "tc-section-label", "Steps"));
    const stepList = el("ol", "tc-list");
    (tc.steps || []).forEach((s) => stepList.appendChild(el("li", "", s)));
    card.appendChild(stepList);

    if (tc.test_data) {
      card.appendChild(el("div", "tc-section-label", "Test Data"));
      card.appendChild(el("div", "tc-data", tc.test_data));
    }

    card.appendChild(el("div", "tc-section-label", "Expected Result"));
    card.appendChild(el("div", "tc-expected", tc.expected_result));

    grid.appendChild(card);
  }
  return grid;
}

function buildTableView(testCases) {
  const wrap = el("div", "tc-table-wrap");
  const table = el("table", "tc-table");
  const thead = document.createElement("thead");
  const headRow = document.createElement("tr");
  ["ID", "Title", "Type", "Priority", "Steps", "Expected Result"].forEach((col) => {
    headRow.appendChild(el("th", "", col));
  });
  thead.appendChild(headRow);
  table.appendChild(thead);

  const tbody = document.createElement("tbody");
  for (const tc of testCases) {
    const tr = document.createElement("tr");
    tr.appendChild(el("td", "tc-id", tc.id));
    tr.appendChild(el("td", "", tc.title));
    tr.appendChild(el("td", "", tc.type));
    tr.appendChild(el("td", "", tc.priority));
    tr.appendChild(
      el("td", "", (tc.steps || []).map((s, idx) => `${idx + 1}. ${s}`).join("\n"))
    );
    tr.appendChild(el("td", "", tc.expected_result));
    tbody.appendChild(tr);
  }
  table.appendChild(tbody);
  wrap.appendChild(table);
  return wrap;
}

async function downloadExport(format, suiteData, filename) {
  const res = await fetch("/api/export", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ format, data: suiteData }),
  });
  if (!res.ok) {
    showToast(`Export failed (${format})`);
    return;
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
  showToast(`Downloaded ${filename}`);
}

function appendAssistantResponse(payload) {
  const row = el("div", "msg-row assistant");
  row.appendChild(el("div", "msg-role", `Ollama (${payload.model_used || modelSelect.value})`));

  if (payload.status !== "ok" || !payload.data) {
    const errCard = el("div", "assistant-card error-card");
    errCard.appendChild(el("p", "error-title", "Generation Error"));
    errCard.appendChild(el("p", "", payload.error || "Unknown error occurred."));
    row.appendChild(errCard);
    chatStream.appendChild(row);
    chatStream.scrollTop = chatStream.scrollHeight;
    return;
  }

  const suite = payload.data;
  const card = el("div", "assistant-card");

  const header = el("div", "suite-header");
  const summary = el("div", "suite-summary");
  summary.appendChild(el("h3", "", `Generated ${suite.test_cases.length} Test Cases`));
  summary.appendChild(el("p", "", suite.feature_summary));
  header.appendChild(summary);

  const toolbar = el("div", "suite-toolbar");
  const tabs = el("div", "view-tabs");
  const cardsTab = el("button", "tab-btn active", "Cards");
  cardsTab.type = "button";
  const tableTab = el("button", "tab-btn", "Table");
  tableTab.type = "button";
  const jsonTab = el("button", "tab-btn", "JSON");
  jsonTab.type = "button";
  tabs.append(cardsTab, tableTab, jsonTab);
  toolbar.appendChild(tabs);

  const copyMdBtn = el("button", "btn btn-secondary btn-sm", "Copy Markdown");
  copyMdBtn.type = "button";
  copyMdBtn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(payload.markdown_view || "");
      showToast("Copied Markdown to clipboard");
    } catch {
      showToast("Clipboard permission unavailable");
    }
  });

  const csvBtn = el("button", "btn btn-secondary btn-sm", "CSV");
  csvBtn.type = "button";
  csvBtn.addEventListener("click", () => downloadExport("csv", suite, "test_cases.csv"));

  const jsonBtn = el("button", "btn btn-secondary btn-sm", "JSON");
  jsonBtn.type = "button";
  jsonBtn.addEventListener("click", () => downloadExport("json", suite, "test_cases.json"));

  toolbar.append(copyMdBtn, csvBtn, jsonBtn);
  header.appendChild(toolbar);
  card.appendChild(header);

  if (suite.assumptions && suite.assumptions.length) {
    const assumpBox = el("div", "assumptions-box");
    assumpBox.appendChild(el("strong", "", "Assumptions"));
    const ul = document.createElement("ul");
    suite.assumptions.forEach((a) => ul.appendChild(el("li", "", a)));
    assumpBox.appendChild(ul);
    card.appendChild(assumpBox);
  }

  const contentHost = el("div");
  const cardsView = buildCardGrid(suite.test_cases);
  const tableView = buildTableView(suite.test_cases);
  const jsonView = el("pre", "json-pre", JSON.stringify(suite, null, 2));
  contentHost.appendChild(cardsView);
  card.appendChild(contentHost);

  function setView(mode) {
    contentHost.innerHTML = "";
    [cardsTab, tableTab, jsonTab].forEach((b) => b.classList.remove("active"));
    if (mode === "cards") {
      cardsTab.classList.add("active");
      contentHost.appendChild(cardsView);
    } else if (mode === "table") {
      tableTab.classList.add("active");
      contentHost.appendChild(tableView);
    } else {
      jsonTab.classList.add("active");
      contentHost.appendChild(jsonView);
    }
  }

  cardsTab.addEventListener("click", () => setView("cards"));
  tableTab.addEventListener("click", () => setView("table"));
  jsonTab.addEventListener("click", () => setView("json"));

  const footer = el("div", "suite-footer");
  footer.appendChild(el("span", "", `Model: ${payload.model_used}`));
  footer.appendChild(el("span", "", `Validation attempts: ${payload.attempts}`));
  card.appendChild(footer);

  row.appendChild(card);
  chatStream.appendChild(row);
  chatStream.scrollTop = chatStream.scrollHeight;
}

async function handleSubmit(event) {
  event.preventDefault();
  if (isGenerating) return;

  const userText = promptInput.value.trim();
  if (!userText) return;

  const selectedModel = modelSelect.value || "llama3.2";
  isGenerating = true;
  sendBtn.disabled = true;
  promptInput.value = "";
  composerHint.textContent = "Generating via local Ollama...";

  appendUserMessage(userText);
  const loadingRow = appendLoadingIndicator(selectedModel);

  try {
    const res = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        user_input: userText,
        model: selectedModel,
        history: chatHistory.slice(-4),
      }),
    });
    const payload = await res.json();
    loadingRow.remove();
    appendAssistantResponse(payload);

    if (payload.status === "ok") {
      chatHistory.push({ role: "user", content: userText });
      chatHistory.push({ role: "assistant", content: payload.data.feature_summary });
    }
  } catch (err) {
    loadingRow.remove();
    appendAssistantResponse({
      status: "error",
      model_used: selectedModel,
      error: `Request failed: ${err.message}`,
    });
  } finally {
    isGenerating = false;
    sendBtn.disabled = false;
    composerHint.textContent = "Press Enter to generate";
    promptInput.focus();
  }
}

chatForm.addEventListener("submit", handleSubmit);

promptInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    chatForm.requestSubmit();
  }
});

document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    promptInput.value = chip.dataset.prompt || "";
    promptInput.focus();
  });
});

clearChatBtn.addEventListener("click", () => {
  chatHistory.length = 0;
  chatStream.querySelectorAll(".msg-row").forEach((row) => row.remove());
  welcomeState.classList.remove("hidden");
  promptInput.focus();
});

viewTemplateBtn.addEventListener("click", async () => {
  templateModal.classList.remove("hidden");
  templateContent.textContent = "Loading template...";
  try {
    const res = await fetch("/api/template");
    const data = await res.json();
    templateContent.textContent = data.template || data.error || "Unable to load template.";
  } catch (err) {
    templateContent.textContent = `Failed to load template: ${err.message}`;
  }
});

closeTemplateBtn.addEventListener("click", () => {
  templateModal.classList.add("hidden");
});

templateModal.addEventListener("click", (event) => {
  if (event.target === templateModal) {
    templateModal.classList.add("hidden");
  }
});

refreshHealth();
