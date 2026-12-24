const SAMPLE_SELENIUM_CODE = `import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC


@pytest.fixture
def driver():
    d = webdriver.Chrome()
    d.implicitly_wait(5)
    yield d
    d.quit()


def test_login_and_dashboard_actions(driver):
    driver.get("https://example.com/login")

    username = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.ID, "username"))
    )
    username.clear()
    username.send_keys("qa_user")

    driver.find_element(By.NAME, "password").send_keys("secret123")
    driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()

    welcome = WebDriverWait(driver, 10).until(
        EC.visibility_of_element_located((By.CLASS_NAME, "welcome-banner"))
    )
    assert "Welcome" in welcome.text

    menu = driver.find_element(By.ID, "profile-menu")
    ActionChains(driver).move_to_element(menu).perform()

    role_select = Select(driver.find_element(By.ID, "role-dropdown"))
    role_select.select_by_value("admin")
    assert "dashboard" in driver.current_url
`;

const els = {
  ollamaStatus: document.getElementById("ollama-status"),
  targetApi: document.getElementById("target-api"),
  targetFramework: document.getElementById("target-framework"),
  modelSelect: document.getElementById("model-select"),
  sourceFilename: document.getElementById("source-filename"),
  outputDir: document.getElementById("output-dir"),
  optComments: document.getElementById("opt-comments"),
  optWebFirst: document.getElementById("opt-webfirst"),
  optStrict: document.getElementById("opt-strict"),
  sourceCode: document.getElementById("source-code"),
  sourceStats: document.getElementById("source-stats"),
  convertedCode: document.getElementById("converted-code"),
  convertBtn: document.getElementById("convert-btn"),
  loadSampleBtn: document.getElementById("load-sample-btn"),
  uploadBtn: document.getElementById("upload-btn"),
  fileUpload: document.getElementById("file-upload"),
  clearBtn: document.getElementById("clear-btn"),
  copyBtn: document.getElementById("copy-btn"),
  downloadBtn: document.getElementById("download-btn"),
  loadingBanner: document.getElementById("loading-banner"),
  loadingText: document.getElementById("loading-text"),
  cancelBtn: document.getElementById("cancel-btn"),
  resultBadge: document.getElementById("result-badge"),
  reportPanel: document.getElementById("report-panel"),
  outputPaths: document.getElementById("output-paths"),
  validationBadges: document.getElementById("validation-badges"),
  conversionSummary: document.getElementById("conversion-summary"),
  warningsSection: document.getElementById("warnings-section"),
  warningsList: document.getElementById("warnings-list"),
  manualSection: document.getElementById("manual-section"),
  manualList: document.getElementById("manual-list"),
};

let lastOutputFilename = "converted_playwright.py";
let activeController = null;
let elapsedTimerId = null;

function updateSourceStats() {
  const val = els.sourceCode.value;
  const lines = val ? val.split("\n").length : 0;
  els.sourceStats.textContent = `${lines} lines`;
}

async function checkHealth() {
  try {
    const res = await fetch("/api/health");
    const data = await res.json();

    if (data.default_output_dir) {
      els.outputDir.value = data.default_output_dir;
    }

    if (data.available_models && data.available_models.length > 0) {
      els.modelSelect.innerHTML = "";
      data.available_models.forEach((m) => {
        const opt = document.createElement("option");
        opt.value = m;
        opt.textContent = m;
        if (m === data.default_model) opt.selected = true;
        els.modelSelect.appendChild(opt);
      });
    }

    if (data.ollama_connected && data.model_installed) {
      els.ollamaStatus.textContent = `Ollama Connected (${data.default_model})`;
      els.ollamaStatus.className = "status-pill status-ok";
    } else if (data.ollama_connected) {
      els.ollamaStatus.textContent = `Ollama Connected • Pull '${data.default_model}'`;
      els.ollamaStatus.className = "status-pill status-warn";
    } else {
      els.ollamaStatus.textContent = "Ollama Disconnected";
      els.ollamaStatus.className = "status-pill status-err";
    }
  } catch (err) {
    els.ollamaStatus.textContent = "Backend Unreachable";
    els.ollamaStatus.className = "status-pill status-err";
  }
}

function renderReport(data) {
  els.reportPanel.classList.remove("hidden");

  const status = data.status || "error";
  els.resultBadge.className = `result-badge badge-${status}`;
  els.resultBadge.textContent = status.toUpperCase();
  els.resultBadge.classList.remove("hidden");

  const paths = [];
  if (data.output_file_path) {
    paths.push(`Saved: ${data.output_file_path}`);
    const parts = data.output_file_path.split(/[\\/]/);
    lastOutputFilename = parts[parts.length - 1] || lastOutputFilename;
  }
  if (data.report_file_path) paths.push(`Report: ${data.report_file_path}`);
  els.outputPaths.textContent = paths.join("  |  ");

  const v = data.validation || {};
  const chips = [
    {
      ok: Boolean(v.syntax_valid),
      text: v.syntax_valid ? "Syntax: Valid Python" : `Syntax Error: ${v.syntax_error || "Invalid"}`,
    },
    {
      ok: Boolean(v.locator_integrity_passed),
      text: v.locator_integrity_passed
        ? "Locators: 100% Preserved"
        : `Missing Locators: ${(v.missing_locators || []).length}`,
    },
    {
      ok: (v.assertion_count_converted || 0) >= (v.assertion_count_source || 0),
      text: `Assertions: ${v.assertion_count_converted ?? 0} / ${v.assertion_count_source ?? 0}`,
    },
    {
      ok: true,
      text: `Target: ${data.target_api || els.targetApi.value} • ${data.target_framework || els.targetFramework.value}`,
    },
  ];

  els.validationBadges.innerHTML = "";
  chips.forEach((c) => {
    const div = document.createElement("div");
    div.className = `val-chip ${c.ok ? "ok" : "fail"}`;
    div.textContent = c.text;
    els.validationBadges.appendChild(div);
  });

  els.conversionSummary.textContent = data.error
    ? `Error: ${data.error}`
    : data.conversion_summary || "";

  const warnings = [
    ...((v.lint_warnings || []).map(
      (w) => `[${w.code}]${w.line ? ` Line ${w.line}:` : ""} ${w.message}`
    )),
    ...((v.missing_locators || []).map((loc) => `[LOCATOR] Missing preserved locator: ${loc}`)),
  ];

  els.warningsList.innerHTML = "";
  if (warnings.length > 0) {
    els.warningsSection.classList.remove("hidden");
    warnings.forEach((msg) => {
      const li = document.createElement("li");
      li.textContent = msg;
      els.warningsList.appendChild(li);
    });
  } else {
    els.warningsSection.classList.add("hidden");
  }

  const manualItems = data.unsupported_or_manual_items || [];
  els.manualList.innerHTML = "";
  if (manualItems.length > 0) {
    els.manualSection.classList.remove("hidden");
    manualItems.forEach((item) => {
      const li = document.createElement("li");
      const linePrefix = item.line ? `Line ${item.line}: ` : "";
      li.textContent = `${linePrefix}[${item.pattern || "Review"}] ${item.reason || ""} — ${item.suggestion || ""}`;
      els.manualList.appendChild(li);
    });
  } else {
    els.manualSection.classList.add("hidden");
  }
}

async function runConversion() {
  const sourceCode = els.sourceCode.value;
  if (!sourceCode.trim()) {
    alert("Please enter or upload Selenium Python source code first.");
    return;
  }

  const chosenModel = els.modelSelect.value || "codellama:latest";
  const startedAt = Date.now();
  activeController = new AbortController();

  const updateTimer = () => {
    const secs = Math.floor((Date.now() - startedAt) / 1000);
    const mins = Math.floor(secs / 60);
    const rem = String(secs % 60).padStart(2, "0");
    els.loadingText.textContent = `Translating with ${chosenModel} & validating... Elapsed ${mins}:${rem} (local CPU/GPU inference typically takes 25-90s)`;
  };

  updateTimer();
  elapsedTimerId = setInterval(updateTimer, 1000);

  els.convertBtn.disabled = true;
  els.convertBtn.textContent = "Converting...";
  els.copyBtn.disabled = true;
  els.downloadBtn.disabled = true;
  els.loadingBanner.classList.remove("hidden");

  try {
    const payload = {
      source_code: sourceCode,
      source_filename: els.sourceFilename.value.trim() || "test_selenium.py",
      target_api: els.targetApi.value,
      target_framework: els.targetFramework.value,
      output_dir: els.outputDir.value.trim() || "./converted_tests",
      model: chosenModel,
      options: {
        preserve_comments: els.optComments.checked,
        use_web_first_assertions: els.optWebFirst.checked,
        strict_no_hallucination: els.optStrict.checked,
      },
    };

    const res = await fetch("/api/convert", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: activeController.signal,
    });
    const data = await res.json();
    els.convertedCode.value = data.converted_code || "";
    const hasOutput = Boolean(els.convertedCode.value);
    els.copyBtn.disabled = !hasOutput;
    els.downloadBtn.disabled = !hasOutput;
    renderReport(data);
  } catch (err) {
    const msg = err && err.name === "AbortError" ? "Conversion cancelled by user." : String(err);
    renderReport({
      status: "error",
      error: msg,
      validation: {},
      unsupported_or_manual_items: [],
    });
  } finally {
    if (elapsedTimerId) clearInterval(elapsedTimerId);
    elapsedTimerId = null;
    activeController = null;
    els.loadingBanner.classList.add("hidden");
    els.convertBtn.disabled = false;
    els.convertBtn.textContent = "Convert to Playwright";
  }
}

els.sourceCode.addEventListener("input", updateSourceStats);

els.loadSampleBtn.addEventListener("click", () => {
  els.sourceCode.value = SAMPLE_SELENIUM_CODE;
  els.sourceFilename.value = "test_login.py";
  updateSourceStats();
});

els.uploadBtn.addEventListener("click", () => els.fileUpload.click());

els.fileUpload.addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  els.sourceCode.value = await file.text();
  els.sourceFilename.value = file.name;
  updateSourceStats();
  els.fileUpload.value = "";
});

els.clearBtn.addEventListener("click", () => {
  els.sourceCode.value = "";
  els.convertedCode.value = "";
  els.copyBtn.disabled = true;
  els.downloadBtn.disabled = true;
  els.resultBadge.classList.add("hidden");
  els.reportPanel.classList.add("hidden");
  updateSourceStats();
});

els.convertBtn.addEventListener("click", runConversion);
els.cancelBtn.addEventListener("click", () => {
  if (activeController) activeController.abort();
});

els.copyBtn.addEventListener("click", async () => {
  if (!els.convertedCode.value) return;
  await navigator.clipboard.writeText(els.convertedCode.value);
  els.copyBtn.textContent = "Copied!";
  setTimeout(() => {
    els.copyBtn.textContent = "Copy";
  }, 1500);
});

els.downloadBtn.addEventListener("click", () => {
  if (!els.convertedCode.value) return;
  const blob = new Blob([els.convertedCode.value], { type: "text/x-python;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = lastOutputFilename;
  a.click();
  URL.revokeObjectURL(url);
});

updateSourceStats();
checkHealth();
