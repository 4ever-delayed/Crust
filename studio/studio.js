"use strict";
const $ = (id) => document.getElementById(id);
const source = $("source");
const status = $("operation");
let snippets = {}, target = "solana.edgenet";
let artifacts = {ir:"", receipt:"", proof:""};
let busy = false;

async function api(path, body) {
  const options = body === undefined ? {} : {
    method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify(body)
  };
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw Error(data.error || "Operation unavailable.");
  return data;
}
function message(text, error = false) {
  status.textContent = text; status.classList.toggle("error", error);
}
function tab(name) {
  document.querySelectorAll(".tab").forEach((button) => {
    const active = button.dataset.tab === name;
    button.classList.toggle("active", active); button.setAttribute("aria-pressed", String(active));
    $("view-" + button.dataset.tab).hidden = !active;
  });
}
function verdict(text, style="") {
  $("verdict").textContent = text;
  $("verdict").className = "status" + (style ? " " + style : "");
}
function resetResults() {
  artifacts = {ir:"", receipt:"", proof:""};
  $("ir-output").textContent = "Type check the source to inspect generated IR.";
  $("receipt-output").textContent = "Run a fixture first.";
  $("proof-output").textContent = "Kernel proof not attached.";
  $("proof-meta").textContent = "";
  $("steps").replaceChildren(); $("trace-empty").hidden = false;
  ["download-ir","download-receipt","download-proof"].forEach(id => $(id).disabled = true);
  verdict("No result");
}
function count() {$("source-count").textContent = source.value.length + " / 4096";}
function download(text, filename, type) {
  const url = URL.createObjectURL(new Blob([text], {type}));
  const a = document.createElement("a"); a.href = url; a.download = filename;
  document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
}
const operations = ["check","run","prove","shield","edge-connect","reset"];
async function action(fn) {
  if (busy) return;
  busy = true; operations.forEach(id => $(id).disabled = true);
  source.disabled = true; $("example").disabled = true; $("scenario").disabled = true;
  document.querySelectorAll(".target").forEach(b => b.disabled = true);
  try {await fn();} catch (error) {message(error.message, true);}
  finally {
    busy=false; operations.forEach(id => $(id).disabled = false);
    source.disabled=false; $("example").disabled=false; $("scenario").disabled=false;
    document.querySelectorAll(".target").forEach(b=>b.disabled=false);
  }
}
$("reset").addEventListener("click", () => {
  source.value = snippets[$("example").value] || ""; count(); resetResults(); message("Example loaded.");
});
source.addEventListener("input", () => {count();resetResults();message("Source changed; run a new check.");});
$("scenario").addEventListener("change", () => {resetResults();message("Scenario changed; run again.");});
document.querySelectorAll(".tab").forEach(b => b.addEventListener("click", () => tab(b.dataset.tab)));
document.querySelectorAll(".target").forEach(b => b.addEventListener("click", () => {
  target=b.dataset.target; document.querySelectorAll(".target").forEach(t => {
    const active=t===b; t.classList.toggle("active", active);t.setAttribute("aria-pressed",String(active));
  });resetResults();message("Target selected; run a fixture.");
}));
$("check").addEventListener("click", () => action(async () => {
  resetResults(); message("Checking source…"); tab("ir");
  const data=await api("/api/check",{source:source.value});
  artifacts.ir=data.ir_text; $("ir-output").textContent=data.ir_text;
  $("download-ir").disabled=false; verdict("Type checked","good");
  message("Type checked. Kernel proof not attached.");
}));
$("run").addEventListener("click", () => action(async () => {
  resetResults();tab("trace");message("Running synthetic fixture…");
  const data=await api("/api/run",{source:source.value,target,scenario:$("scenario").value});
  verdict(data.verdict, data.verdict === "accepted" ? "good" : data.verdict === "interface_only" ? "" : "reject");
  $("trace-empty").hidden=true;
  const summary=document.createElement("p");summary.textContent=data.target+" · "+data.amount_atoms+" "+data.asset.toUpperCase()+" base units · "+data.evidence_kind;
  $("steps").appendChild(summary);
  for (const step of data.steps) {
    const el=document.createElement("div");el.className="step";
    const heading=document.createElement("strong");heading.textContent="Step "+step.step+" · "+step.verdict;
    const detail=document.createElement("small");detail.textContent=(step.state_changed?"State changed":"State unchanged")+" · Receipt reconstructed";
    el.append(heading,detail);$("steps").appendChild(el);
  }
  artifacts.receipt=data.receipt_text; $("receipt-output").textContent=data.receipt_text;
  $("download-receipt").disabled=false; message("Fixture finished. No transaction or kernel proof.");
}));
$("prove").addEventListener("click", () => action(async () => {
  artifacts.proof="";$("proof-output").textContent="Generating…";$("proof-meta").textContent="";$("download-proof").disabled=true;
  const data=await api("/api/prover",{source:source.value});
  artifacts.proof=data.lean_source; $("proof-output").textContent=data.lean_source;
  $("proof-meta").textContent="Generated, not checked · "+data.checker+" · SHA-256 "+data.artifact_sha256;
  $("download-proof").disabled=false; message("Lean obligations generated. Run the pinned checker separately.");
}));
$("shield").addEventListener("click", () => action(async () => {
  $("shield-state").textContent="Running local demo…";
  try {const data=await api("/api/shield",{});
    $("shield-state").textContent=JSON.stringify(data,null,2);
  } catch(error) {$("shield-state").textContent=error.message;throw error;}
}));
$("edge-connect").addEventListener("click", () => action(async () => {
  $("edge-state").textContent="Checking…";$("edge-detail").textContent="Read-only genesis request";
  try {const data=await api("/api/edgenet",{});
    $("edge-state").textContent=data.genesis_matches?"Genesis matched":"Not verified";
    $("edge-detail").textContent="Read-only · no transaction";
    message("EdgeNet identity response matched the pinned genesis.");
  } catch(error){$("edge-state").textContent="Probe unavailable";$("edge-detail").textContent="No verified connection";throw error;}
}));
$("download-source").addEventListener("click", () => download(source.value,"playground.dio","text/plain"));
$("download-ir").addEventListener("click", () => download(artifacts.ir,"playground.ir.json","application/json"));
$("download-receipt").addEventListener("click", () => download(artifacts.receipt,"dionysus-fixture.json","application/json"));
$("download-proof").addEventListener("click", () => download(artifacts.proof,"Generated.lean","text/plain"));
(async () => {try {snippets=await api("/api/examples"); source.value=snippets.policy; count();message("Ready.");}
catch(error){message("Could not load local examples: "+error.message,true);}})();
