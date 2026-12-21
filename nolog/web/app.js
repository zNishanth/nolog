let currentIncidentId = null;

const logInput = document.getElementById("logInput");
const fileInput = document.getElementById("fileInput");
const analyzeBtn = document.getElementById("analyzeBtn");
const exportBtn = document.getElementById("exportBtn");
const refreshHistoryBtn = document.getElementById("refreshHistoryBtn");
const fbBtn = document.getElementById("fbBtn");

fileInput.addEventListener("change", async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  logInput.value = await file.text();
});

analyzeBtn.addEventListener("click", async () => {
  const logs = logInput.value.trim();
  if (!logs) return;
  analyzeBtn.disabled = true;
  try {
    const res = await fetch("/triage", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ logs }),
    });
    if (!res.ok) throw new Error("Request failed");
    const data = await res.json();
    renderResult(data);
    await loadHistory();
  } finally {
    analyzeBtn.disabled = false;
  }
});

exportBtn.addEventListener("click", () => {
  if (!currentIncidentId) return;
  window.open(`/incidents/${currentIncidentId}/report`, "_blank");
});

fbBtn.addEventListener("click", async () => {
  if (!currentIncidentId) return;
  const correct_root = document.getElementById("fbRoot").value.trim();
  const correct_fault = document.getElementById("fbFault").value.trim();
  if (!correct_root || !correct_fault) return;
  const res = await fetch(`/incidents/${currentIncidentId}/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ correct_root, correct_fault, note: "" }),
  });
  const fbStatus = document.getElementById("fbStatus");
  fbStatus.textContent = res.ok ? "Feedback saved." : "Failed to save feedback.";
});

refreshHistoryBtn.addEventListener("click", loadHistory);

function renderResult(data) {
  currentIncidentId = data.id || null;
  exportBtn.disabled = !currentIncidentId;
  document.getElementById("resultEmpty").hidden = true;
  document.getElementById("resultBody").hidden = false;

  document.getElementById("resRoot").textContent = data.root || "none";
  document.getElementById("resFault").textContent = data.fault || "NO_INCIDENT";
  document.getElementById("resSeverity").textContent = data.severity || "P4";
  document.getElementById("resConf").textContent = `${data.confidence} (heuristic)`;
  document.getElementById("resChain").textContent =
    data.chain && data.chain.length ? data.chain.join(" > ") : "none";
  document.getElementById("resSummary").textContent = data.summary || "";

  const fixEl = document.getElementById("resFix");
  fixEl.textContent = "";
  (data.fix || []).forEach((step) => {
    const li = document.createElement("li");
    li.textContent = step;
    fixEl.appendChild(li);
  });

  const warnBlock = document.getElementById("warningsBlock");
  const warnEl = document.getElementById("resWarnings");
  warnEl.textContent = "";
  if (data.warnings && data.warnings.length) {
    warnBlock.hidden = false;
    data.warnings.forEach((w) => {
      const li = document.createElement("li");
      li.textContent = w;
      warnEl.appendChild(li);
    });
  } else {
    warnBlock.hidden = true;
  }

  const simBlock = document.getElementById("similarBlock");
  const simEl = document.getElementById("resSimilar");
  simEl.textContent = "";
  if (data.similar_incidents && data.similar_incidents.length) {
    simBlock.hidden = false;
    data.similar_incidents.forEach((s) => {
      const li = document.createElement("li");
      li.textContent = `#${s.id} ${s.root}:${s.fault} (${s.shared_templates} shared templates)`;
      simEl.appendChild(li);
    });
  } else {
    simBlock.hidden = true;
  }

  const evSet = new Set(data.evidence || []);
  const linesList = document.getElementById("linesList");
  linesList.textContent = "";
  linesList.classList.remove("muted");
  (data.lines || []).forEach((line) => {
    const div = document.createElement("div");
    div.className = evSet.has(line.line_id) ? "log-line evidence" : "log-line";
    div.textContent = `${line.line_id} [${line.service}] ${line.level}: ${line.msg}`;
    linesList.appendChild(div);
  });
}

async function loadHistory() {
  const res = await fetch("/incidents");
  if (!res.ok) return;
  const data = await res.json();
  const list = document.getElementById("historyList");
  list.textContent = "";
  if (!data.items || !data.items.length) {
    list.classList.add("muted");
    list.textContent = "No incidents recorded yet.";
    return;
  }
  list.classList.remove("muted");
  data.items.forEach((item) => {
    const row = document.createElement("div");
    row.className = "history-item";
    const left = document.createElement("span");
    left.textContent = `#${item.id} ${item.root}:${item.fault}`;
    const right = document.createElement("span");
    right.textContent = `${item.severity} (${item.confidence})`;
    row.appendChild(left);
    row.appendChild(right);
    row.addEventListener("click", async () => {
      const detail = await fetch(`/incidents/${item.id}`);
      if (detail.ok) {
        renderResult(await detail.json());
      }
    });
    list.appendChild(row);
  });
}

loadHistory();
