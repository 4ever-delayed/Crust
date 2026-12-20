"use strict";
const $ = (id) => document.getElementById(id);
const source = $("source");
const status = $("operation");

let snippets = {};
let templatesList = [];
let target = "solana.edgenet";
let artifacts = { ir: "", receipt: "", proof: "", compiled: null };
let computerSession = null;
let ghFiles = {};
let busy = false;
let edited = false;

async function api(path, body) {
  const options = body === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) {
    const error = Error(data.error || "Operation unavailable.");
    error.status = response.status;
    throw error;
  }
  return data;
}

function message(text, error = false, kind = "") {
  status.textContent = text;
  status.className = "message" + (error ? " error" : kind ? " " + kind : "");
  const pill = $("studio-status");
  pill.textContent = text.replace(/[.:].*$/, "");
  pill.className = "pill state" + (error ? " reject" : kind === "good" ? " good" : kind === "busy" ? " caution" : "");
}

function failure(error, fallback) {
  if (error instanceof TypeError) return "Backend unavailable. Start it with python3 -m studio.";
  return (fallback ? fallback + ": " : "") + error.message;
}

function setBadge(id, text, style = "") {
  const el = $(id);
  if (!el) return;
  el.textContent = text;
  el.className = "status" + (style ? " " + style : "");
}

function switchSection(name) {
  document.querySelectorAll(".nav-pill").forEach((btn) => {
    const active = btn.dataset.section === name;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", String(active));
  });
  ["ide", "computer", "playground", "github"].forEach((s) => {
    const el = $("section-" + s);
    if (el) el.hidden = s !== name;
  });
}

document.querySelectorAll(".nav-pill").forEach((btn) => {
  btn.addEventListener("click", () => switchSection(btn.dataset.section));
});

function tab(name) {
  document.querySelectorAll(".tab").forEach((button) => {
    const active = button.dataset.tab === name;
    button.classList.toggle("active", active);
    button.setAttribute("aria-pressed", String(active));
    $("view-" + button.dataset.tab).hidden = !active;
  });
}

function verdict(text, style = "") {
  setBadge("verdict", text, style);
}

function resetResults() {
  artifacts = { ir: "", receipt: "", proof: "", compiled: artifacts.compiled };
  $("ir-output").textContent = "Type check the source to inspect generated IR.";
  $("receipt-output").textContent = "Run a fixture first.";
  $("proof-output").textContent = "Kernel proof not attached.";
  $("proof-meta").textContent = "";
  $("steps").replaceChildren();
  $("trace-empty").hidden = false;
  ["download-ir", "download-receipt", "download-proof"].forEach((id) => ($(id).disabled = true));
}

function count() {
  $("source-count").textContent = source.value.length + " / 16384";
}

function download(text, filename, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function downloadBase64(b64, filename) {
  const bin = atob(b64);
  const arr = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
  const url = URL.createObjectURL(new Blob([arr], { type: "application/octet-stream" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function runAction(fn) {
  if (busy) return;
  busy = true;
  try {
    await fn();
  } catch (error) {
    message(error.handled || failure(error), true);
  } finally {
    busy = false;
  }
}

// --- Code Generator ---
function renderGenParams() {
  const tplId = $("template-select").value;
  const tpl = templatesList.find((t) => t.id === tplId);
  const bar = $("gen-params");
  bar.replaceChildren();
  if (!tpl || !tpl.params || tpl.params.length === 0) {
    bar.hidden = true;
    return;
  }
  bar.hidden = false;
  for (const p of tpl.params) {
    const lbl = document.createElement("label");
    lbl.textContent = p.label;
    const inp = document.createElement("input");
    inp.type = "text";
    inp.className = "text-input mono";
    inp.dataset.param = p.name;
    inp.value = p.default || "";
    bar.append(lbl, inp);
  }
}

$("template-select").addEventListener("change", renderGenParams);

$("generate-btn").addEventListener("click", () => runAction(async () => {
  const tplId = $("template-select").value;
  const params = {};
  $("gen-params").querySelectorAll("input[data-param]").forEach((inp) => {
    if (inp.value.trim()) params[inp.dataset.param] = inp.value.trim();
  });
  message("Generating Crust code…", false, "busy");
  const data = await api("/api/generate", { template_id: tplId, params });
  source.value = data.source;
  edited = false;
  count();
  $("editor-filename").textContent = data.filename || "playground.crust";
  if (data.target && Array.from($("compile-target").options).some((o) => o.value === data.target)) {
    $("compile-target").value = data.target;
  }
  message(`Generated ${data.title} (${data.target}). Ready to compile.`, false, "good");
}));

$("reset").addEventListener("click", () => {
  if (edited && !window.confirm("Replace your edited source with the example?")) return;
  source.value = snippets[$("example").value] || "";
  edited = false;
  count();
  resetResults();
  message("Ready. Example loaded.");
});

source.addEventListener("input", () => {
  edited = true;
  count();
});

document.querySelectorAll(".vbtn").forEach((b) => b.addEventListener("click", () => {
  document.querySelector(".workspace").dataset.view = b.dataset.view;
  document.querySelectorAll(".vbtn").forEach((v) => {
    const on = v.dataset.view === b.dataset.view;
    v.classList.toggle("active", on);
    v.setAttribute("aria-pressed", String(on));
  });
}));

document.querySelectorAll(".tab").forEach((b) => b.addEventListener("click", () => tab(b.dataset.tab)));

document.querySelectorAll(".target").forEach((b) => b.addEventListener("click", () => {
  target = b.dataset.target;
  document.querySelectorAll(".target").forEach((t) => {
    const active = t === b;
    t.classList.toggle("active", active);
    t.setAttribute("aria-pressed", String(active));
  });
  const mapTarget = {
    "solana.edgenet": "sbpf-token",
    "bitcoin.fixture": "chain:bitcoin",
    "ethereum.fixture": "chain:ethereum",
    "zcash.fixture": "chain:zcash",
  };
  if (mapTarget[target]) $("compile-target").value = mapTarget[target];
  message("Target switched to " + target + ".");
}));

// --- Native & Multi-Chain Compiler ---
function updatePlaygroundArtifactSummary() {
  const c = artifacts.compiled;
  if (c && c.status === "compiled_sbpf") {
    $("pg-artifact-summary").textContent = `Ready ELF: ${c.filename} · ${c.size_bytes} bytes · SHA-256 ${c.sha256.slice(0, 16)}…`;
  } else {
    $("pg-artifact-summary").textContent = "No compiled .so yet — deploy will compile current editor source using selected sBPF target.";
  }
}

$("compile-native").addEventListener("click", () => runAction(async () => {
  const compileTarget = $("compile-target").value;
  tab("artifact");
  message(`Compiling for ${compileTarget}…`, false, "busy");
  const data = await api("/api/compile-native", { source: source.value, target: compileTarget });
  artifacts.compiled = data;
  $("download-so").disabled = false;
  $("send-to-playground").disabled = data.status !== "compiled_sbpf";
  updatePlaygroundArtifactSummary();

  if (data.status === "compiled_sbpf") {
    verdict(`sBPF ELF · ${data.size_bytes} B`, "good");
    $("artifact-output").textContent = JSON.stringify({
      status: data.status,
      target: data.target,
      filename: data.filename,
      size_bytes: data.size_bytes,
      sha256: data.sha256,
      elf: data.elf,
      warning: data.warning,
    }, null, 2);
    message(`Compiled ${data.filename} (${data.size_bytes} bytes, valid sBPF ELF).`, false, "good");
  } else if (data.status === "compiled_chain_package" || data.status === "compiled_omni") {
    verdict(`Compiled · ${data.chain}`, "good");
    const preview = Object.entries(data.files).map(([k, v]) => `=== ${k} ===\n${v}`).join("\n\n");
    $("artifact-output").textContent = preview;
    message(`Compiled ${data.chain} package (${Object.keys(data.files).length} files).`, false, "good");
  } else {
    verdict(`Compiled · ${data.target}`, "good");
    $("artifact-output").textContent = data.output_text || JSON.stringify(data, null, 2);
    message(`Compiled ${data.filename} (${data.size_bytes} bytes).`, false, "good");
  }
}));

$("download-so").addEventListener("click", () => {
  const c = artifacts.compiled;
  if (!c) return;
  if (c.binary_b64) {
    downloadBase64(c.binary_b64, c.filename || "program.so");
  } else if (c.output_text) {
    download(c.output_text, c.filename || "artifact.txt", "text/plain");
  } else if (c.files) {
    download(JSON.stringify(c.files, null, 2), `crust-${c.chain}-package.json`, "application/json");
  }
});

$("send-to-playground").addEventListener("click", () => {
  updatePlaygroundArtifactSummary();
  switchSection("playground");
});

// --- Existing Type Check / Policy Fixture / Prover / Shield / EdgeNet / Vault ---
$("check").addEventListener("click", () => runAction(async () => {
  resetResults();
  message("Checking source…", false, "busy");
  tab("ir");
  const data = await api("/api/check", { source: source.value });
  artifacts.ir = data.ir_text;
  $("ir-output").textContent = data.ir_text;
  $("download-ir").disabled = false;
  verdict("Type checked", "good");
  message("Type checked. Kernel proof not attached.", false, "good");
}));

$("run").addEventListener("click", () => runAction(async () => {
  resetResults();
  tab("trace");
  message("Running fixture…", false, "busy");
  const data = await api("/api/run", { source: source.value, target, scenario: $("scenario").value });
  const accepted = data.verdict === "accepted", shapeOnly = data.verdict === "interface_only";
  verdict(accepted ? "Fixture accepted" : shapeOnly ? "Interface only" : "Fixture rejected · " + data.verdict,
    accepted ? "good" : shapeOnly ? "caution" : "reject");
  $("trace-empty").hidden = true;
  const summary = document.createElement("p");
  summary.textContent = `${data.target} · ${data.amount_atoms} ${data.asset.toUpperCase()} base units · ${data.evidence_kind}`;
  $("steps").appendChild(summary);
  for (const step of data.steps) {
    const el = document.createElement("div");
    el.className = "step " + (step.verdict === "accepted" ? "good" : step.verdict === "interface_only" ? "" : "reject");
    const heading = document.createElement("strong");
    heading.textContent = "Step " + step.step + " · " + step.verdict;
    const detail = document.createElement("small");
    detail.textContent = (step.state_changed ? "State changed" : "State unchanged") + " · Receipt reconstructed";
    el.append(heading, detail);
    $("steps").appendChild(el);
  }
  artifacts.receipt = data.receipt_text;
  $("receipt-output").textContent = data.receipt_text;
  $("download-receipt").disabled = false;
  message(accepted ? "Fixture accepted." : shapeOnly ? "Interface fixture only." : "Fixture rejected.", false, accepted ? "good" : "");
}));

$("prove").addEventListener("click", () => runAction(async () => {
  message("Generating Lean obligations…", false, "busy");
  const data = await api("/api/prover", { source: source.value });
  artifacts.proof = data.lean_source;
  $("proof-output").textContent = data.lean_source;
  $("proof-meta").textContent = `Generated, not checked · ${data.checker} · SHA-256 ${data.artifact_sha256}`;
  $("download-proof").disabled = false;
  message("Generated Lean obligations.", false, "busy");
}));

$("shield").addEventListener("click", () => runAction(async () => {
  $("shield-state").textContent = "Running ML-DSA-44 demo…";
  const data = await api("/api/shield", {});
  $("shield-state").textContent = JSON.stringify(data, null, 2);
  message("Crust Shield ML-DSA-44 detached demo verified.", false, "good");
}));

$("edge-connect").addEventListener("click", () => runAction(async () => {
  $("edge-state").textContent = "Checking…";
  $("edge-detail").textContent = "Read-only genesis request";
  const data = await api("/api/edgenet", {});
  $("edge-state").textContent = data.genesis_matches ? "Genesis matched" : "Not verified";
  $("edge-detail").textContent = `Pinned: ${data.genesis || "wnK3YuJP..."}`;
  message(data.genesis_matches ? "EdgeNet genesis matched." : "EdgeNet genesis mismatch.", !data.genesis_matches, "good");
}));

$("download-source").addEventListener("click", () => download(source.value, $("editor-filename").textContent || "playground.crust", "text/plain"));
$("download-ir").addEventListener("click", () => download(artifacts.ir, "playground.ir.json", "application/json"));
$("download-receipt").addEventListener("click", () => download(artifacts.receipt, "crust-fixture.json", "application/json"));
$("download-proof").addEventListener("click", () => download(artifacts.proof, "Generated.lean", "text/plain"));

// --- LiteSVM Payment Vault ---
let paymentReceipt;
const picker = $("payment-case");
function showPayment() {
  if (!paymentReceipt) return;
  const row = paymentReceipt.cases[picker.selectedIndex];
  $("payment-ix").textContent = JSON.stringify({ ...paymentReceipt.instruction, keys: row.keys, data: row.data_hex }, null, 2);
  const change = (key) => row.before[key] + " → " + row.after[key];
  $("payment-state").textContent = [
    (row.accepted ? "Accepted" : "Rejected") + " · " + row.cu + " CU",
    row.cpi ? "Token CPI invoked" : "Stopped before CPI",
    "Vault balance     " + change("source"),
    "Recipient         " + change("destination"),
    "Remaining limit   " + change("remaining"),
    "Vault nonce       " + change("vault_nonce"),
    "Source nonce      " + change("source_nonce"),
    row.accounts_unchanged ? "All three accounts unchanged" : "Payout committed locally",
  ].join("\n");
  $("payment-log").textContent = ["Case data (hex) " + row.data_hex, "Controller " + row.controller, "Signer " + row.signed, ...row.logs].join("\n");
}
picker.addEventListener("change", showPayment);
$("payment").addEventListener("click", () => runAction(async () => {
  $("payment-status").textContent = "Replaying locally…";
  paymentReceipt = await api("/api/payment", {});
  picker.replaceChildren();
  for (const row of paymentReceipt.cases) picker.add(new Option(row.case, row.case));
  picker.value = "payout";
  showPayment();
  $("payment-status").textContent = paymentReceipt.cases.length + " cases matched";
  picker.disabled = $("payment-save").disabled = false;
}));
$("payment-save").addEventListener("click", () => {
  if (paymentReceipt) download(JSON.stringify(paymentReceipt, null, 2) + "\n", "crust-payment.json", "application/json");
});

// --- E2B Crust Computer & Verified Sandbox Jobs ---
function setComputerControls(active) {
  $("computer-stop").disabled = !active;
  $("computer-push").disabled = !active;
  $("computer-browse").disabled = !active;
  $("computer-exec").disabled = !active;
  $("computer-start").disabled = active;
  $("vnc-placeholder").hidden = active;
  $("vnc-frame").hidden = !active;
  $("computer-open-tab").hidden = !active;
}

$("computer-start").addEventListener("click", () => runAction(async () => {
  setBadge("computer-badge", "Booting E2B Desktop…", "caution");
  $("computer-log").textContent = "Starting E2B XFCE Linux Desktop sandbox with VNC stream…";
  message("Booting E2B Crust Computer…", false, "busy");
  const data = await api("/api/e2b/computer/start", {
    resolution: [1280, 720],
    timeout: 600,
    initial_url: $("computer-url").value.trim() || "https://edgenet.solana.com/info.json",
  });
  computerSession = data;
  $("vnc-frame").src = data.stream_url;
  $("computer-open-tab").href = data.stream_url;
  setComputerControls(true);
  setBadge("computer-badge", "Live · " + data.sandbox_id.slice(0, 10), "good");
  $("computer-log").textContent = JSON.stringify(data, null, 2);
  message("Crust Computer online with live VNC desktop.", false, "good");
}));

$("computer-stop").addEventListener("click", () => runAction(async () => {
  if (!computerSession) return;
  const sid = computerSession.sandbox_id;
  await api("/api/e2b/computer/stop", { sandbox_id: sid });
  computerSession = null;
  $("vnc-frame").src = "about:blank";
  setComputerControls(false);
  setBadge("computer-badge", "Offline");
  $("computer-log").textContent = "Crust Computer sandbox stopped: " + sid;
  message("Crust Computer stopped.");
}));

$("computer-browse").addEventListener("click", () => runAction(async () => {
  if (!computerSession) return;
  const url = $("computer-url").value.trim();
  const data = await api("/api/e2b/computer/open", { sandbox_id: computerSession.sandbox_id, url });
  $("computer-log").textContent = "Opened in Computer Browser: " + data.opened_url;
}));

$("computer-push").addEventListener("click", () => runAction(async () => {
  if (!computerSession) return;
  const filename = $("editor-filename").textContent || "program.crust";
  const data = await api("/api/e2b/computer/push", {
    sandbox_id: computerSession.sandbox_id,
    filename,
    source: source.value,
  });
  $("computer-log").textContent = JSON.stringify(data, null, 2);
  message("Pushed " + filename + " into Crust Computer workspace.", false, "good");
}));

$("computer-exec").addEventListener("click", () => runAction(async () => {
  if (!computerSession) return;
  const command = $("computer-cmd").value.trim();
  $("computer-log").textContent = "$ " + command + "\nRunning…";
  const data = await api("/api/e2b/computer/exec", { sandbox_id: computerSession.sandbox_id, command });
  $("computer-log").textContent = `$ ${command}\n[exit ${data.exit_code}]\n${data.stdout || ""}${data.stderr ? "\nSTDERR:\n" + data.stderr : ""}`;
}));

async function runE2BJob(op, extra = {}) {
  setBadge("e2b-job-badge", `Running ${op} in E2B…`, "caution");
  $("e2b-job-output").textContent = `Spinning up isolated E2B sandbox for '${op}'…`;
  message(`Running E2B sandbox job '${op}'…`, false, "busy");
  const data = await api("/api/e2b/run", { operation: op, ...extra });
  setBadge("e2b-job-badge", `Verified · ${data.sandbox_id.slice(0, 10)}`, "good");
  $("e2b-job-output").textContent = JSON.stringify(data, null, 2);
  if (op === "lean-model" && data.artifacts && data.artifacts["lean.log"]) {
    $("proof-output").textContent = data.artifacts["lean.log"].text;
    $("proof-meta").textContent = `Kernel-checked in E2B sandbox ${data.sandbox_id} · SHA-256 ${data.artifacts["lean.log"].sha256}`;
  }
  if (op === "compile-source" && data.artifacts && data.artifacts["program.so"]) {
    const so = data.artifacts["program.so"];
    artifacts.compiled = {
      status: "compiled_sbpf",
      target: extra.target,
      filename: `${(extra.target || "program").replace(/-/g, "_")}.so`,
      size_bytes: so.size_bytes,
      sha256: so.sha256,
      binary_b64: so.base64,
    };
    $("download-so").disabled = false;
    $("send-to-playground").disabled = false;
    updatePlaygroundArtifactSummary();
  }
  message(`E2B job '${op}' verified in sandbox ${data.sandbox_id}.`, false, "good");
}

document.querySelectorAll(".e2b-job-btn").forEach((btn) => {
  btn.addEventListener("click", () => runAction(() => runE2BJob(btn.dataset.op)));
});
$("e2b-custom-compile").addEventListener("click", () => runAction(() => runE2BJob("compile-source", {
  source: source.value,
  target: $("compile-target").value,
})));
$("e2b-compile-btn").addEventListener("click", () => runAction(async () => {
  switchSection("computer");
  await runE2BJob("compile-source", { source: source.value, target: $("compile-target").value });
}));
$("e2b-lean-btn").addEventListener("click", () => runAction(() => runE2BJob("lean-model")));

// --- Custom Solana Playground ---
$("pg-cluster").addEventListener("change", () => {
  const c = $("pg-cluster").value;
  $("pg-mainnet-guard").hidden = c !== "mainnet-beta";
  $("pg-airdrop").disabled = c === "mainnet-beta";
  if (c !== "mainnet-beta") $("pg-confirm-mainnet").checked = false;
});

async function refreshClusterInfo() {
  const cluster = $("pg-cluster").value;
  const rpc_url = $("pg-rpc-override").value.trim() || undefined;
  setBadge("pg-cluster-badge", "Querying…", "caution");
  const data = await api("/api/solana/info", { cluster, rpc_url });
  setBadge("pg-cluster-badge", data.online ? `${data.provider} · slot ${data.slot}` : "RPC error", data.online ? "good" : "reject");
  $("pg-cluster-output").textContent = JSON.stringify(data, null, 2);
}

$("pg-refresh-cluster").addEventListener("click", () => runAction(refreshClusterInfo));

$("pg-keygen").addEventListener("click", () => runAction(async () => {
  const data = await api("/api/solana/keygen", {});
  $("pg-pubkey").value = data.pubkey;
  $("pg-keypair").value = JSON.stringify(data.secret_key_array);
  $("pg-wallet-log").textContent = `Generated fresh Ed25519 keypair: ${data.pubkey}`;
  message("Generated playground Solana keypair.", false, "good");
}));

$("pg-balance").addEventListener("click", () => runAction(async () => {
  const cluster = $("pg-cluster").value;
  const pubkey = $("pg-pubkey").value.trim();
  const rpc_url = $("pg-rpc-override").value.trim() || undefined;
  const data = await api("/api/solana/balance", { cluster, pubkey, rpc_url });
  setBadge("pg-balance-badge", `${data.sol} SOL`, data.sol > 0 ? "good" : "");
  $("pg-wallet-log").textContent = JSON.stringify(data, null, 2);
}));

$("pg-airdrop").addEventListener("click", () => runAction(async () => {
  const cluster = $("pg-cluster").value;
  const pubkey = $("pg-pubkey").value.trim();
  const sol = parseFloat($("pg-airdrop-sol").value || "2");
  const rpc_url = $("pg-rpc-override").value.trim() || undefined;
  $("pg-wallet-log").textContent = `Requesting ${sol} SOL airdrop on ${cluster}…`;
  const data = await api("/api/solana/airdrop", { cluster, pubkey, sol, rpc_url });
  $("pg-wallet-log").textContent = JSON.stringify(data, null, 2);
  message(`Airdropped ${sol} SOL on ${cluster}.`, false, "good");
}));

$("pg-deploy-btn").addEventListener("click", () => runAction(async () => {
  const cluster = $("pg-cluster").value;
  const confirm_mainnet = $("pg-confirm-mainnet").checked;
  if (cluster === "mainnet-beta" && !confirm_mainnet) {
    throw Error("Check the Mainnet confirmation box before deploying to mainnet-beta.");
  }
  setBadge("pg-deploy-badge", `Deploying to ${cluster}…`, "caution");
  $("pg-deploy-output").textContent = `Deploying native sBPF program to Solana ${cluster}…`;
  const payload = {
    cluster,
    confirm_mainnet,
    rpc_url: $("pg-rpc-override").value.trim() || undefined,
  };
  const kpText = $("pg-keypair").value.trim();
  if (kpText) payload.keypair = kpText;
  if (artifacts.compiled && artifacts.compiled.status === "compiled_sbpf" && artifacts.compiled.binary_b64) {
    payload.binary_b64 = artifacts.compiled.binary_b64;
  } else {
    payload.source = source.value;
    payload.target = $("compile-target").value;
  }
  const data = await api("/api/solana/deploy", payload);
  setBadge("pg-deploy-badge", data.status === "deployed" ? `Deployed · ${(data.program_id || "").slice(0, 10)}` : data.status, data.status === "deployed" ? "good" : "caution");
  $("pg-deploy-output").textContent = JSON.stringify(data, null, 2);
  message(data.status === "deployed" ? `Deployed to Solana ${cluster}: ${data.program_id}` : `Deploy status: ${data.status}`, false, "good");
}));

// --- GitHub & Actions CI/CD ---
function renderGhFiles(files) {
  ghFiles = files;
  const bar = $("gh-file-tabs");
  bar.replaceChildren();
  const names = Object.keys(files);
  names.forEach((fname, idx) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "outline";
    b.textContent = fname;
    b.addEventListener("click", () => {
      $("gh-output").textContent = `// ${fname}\n\n${ghFiles[fname]}`;
    });
    bar.appendChild(b);
    if (idx === 0) $("gh-output").textContent = `// ${fname}\n\n${ghFiles[fname]}`;
  });
}

$("gh-preview-btn").addEventListener("click", () => runAction(async () => {
  const data = await api("/api/github/scaffold", {
    name: $("gh-project").value.trim() || "crust-solana-app",
    source: source.value,
    target: $("compile-target").value,
    chain: target.split(".")[0],
    cluster: $("gh-cluster").value,
  });
  setBadge("gh-badge", `${data.file_count} files ready`, "good");
  renderGhFiles(data.files);
  message("Scaffolded GitHub repository + E2B/Solana Actions workflows.", false, "good");
}));

$("gh-push-btn").addEventListener("click", () => runAction(async () => {
  const repo = $("gh-repo").value.trim();
  if (!repo) throw Error("Enter target GitHub repo (owner/repo).");
  setBadge("gh-badge", "Pushing to GitHub…", "caution");
  const data = await api("/api/github/push", {
    repo,
    name: $("gh-project").value.trim() || "crust-solana-app",
    source: source.value,
    target: $("compile-target").value,
    chain: target.split(".")[0],
    cluster: $("gh-cluster").value,
    github_token: $("gh-token").value.trim() || undefined,
    private: $("gh-private").checked,
    trigger_workflow: $("gh-trigger").checked ? "crust-e2b-ci.yml" : undefined,
  });
  setBadge("gh-badge", "Pushed · " + repo, "good");
  $("gh-output").textContent = JSON.stringify(data, null, 2);
  message(`Pushed Crust project + Actions to ${data.html_url}`, false, "good");
}));

async function loadGitHubAppStatus() {
  $("gh-webhook-url").value = window.location.origin + "/api/github/webhook";
  try {
    const app = await api("/api/github/app");
    if (app.configured) {
      setBadge("gh-app-badge", `Connected · App #${app.app_id}`, "good");
      $("gh-app-summary").textContent = `${app.name} (slug: ${app.slug}) · ${app.installations_count} installation(s)`;
      if (app.install_url) $("gh-app-install-link").href = app.install_url;
      const inst = await api("/api/github/installations");
      const sel = $("gh-installed-select");
      sel.replaceChildren();
      if (inst.repositories && inst.repositories.length > 0) {
        sel.add(new Option("Select installed repository…", ""));
        for (const r of inst.repositories) sel.add(new Option(r.full_name, r.full_name));
      } else {
        sel.add(new Option("No installed repos yet — click Install GitHub App", ""));
      }
    } else {
      setBadge("gh-app-badge", "Not configured");
      $("gh-app-summary").textContent = "Set GITHUB_APP_ID and GITHUB_APP_PRIVATE_KEY on the server.";
    }
  } catch (err) {
    setBadge("gh-app-badge", "Error", "reject");
    $("gh-app-summary").textContent = err.message;
  }
}

$("gh-app-refresh").addEventListener("click", () => runAction(loadGitHubAppStatus));
$("gh-installed-select").addEventListener("change", () => {
  const v = $("gh-installed-select").value;
  if (v) $("gh-repo").value = v;
});

// --- Bootstrap ---
(async () => {
  try {
    const [ex, tpls, health] = await Promise.all([
      api("/api/examples"),
      api("/api/templates"),
      api("/api/health"),
    ]);
    snippets = ex;
    templatesList = tpls.templates || [];
    const sel = $("template-select");
    sel.replaceChildren();
    for (const t of templatesList) {
      sel.add(new Option(`[${t.chain}] ${t.title}`, t.id));
    }
    renderGenParams();
    source.value = snippets.policy;
    count();
    const e2bOk = health.e2b && health.e2b.e2b_configured;
    const modePill = $("runtime-mode");
    modePill.innerHTML = `<span class="dot" aria-hidden="true"></span>${e2bOk ? "E2B Live · " + health.e2b.default_template : "Local Compiler Mode"}`;
    loadGitHubAppStatus();
    message("Ready.");
  } catch (error) {
    message(failure(error, "Backend unavailable"), true);
  }
})();
