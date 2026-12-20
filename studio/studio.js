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
  if (!response.ok) {
    const error = Error(data.error || "Operation unavailable.");
    error.status = response.status; throw error;
  }
  return data;
}
let edited = false;
// Status vocabulary: one label shared by the console line and the top-bar pill.
function message(text, error = false, kind = "") {
  status.textContent = text; status.className = "message" + (error ? " error" : kind ? " " + kind : "");
  const pill = $("studio-status"); pill.textContent = text.replace(/[.:].*$/, "");
  pill.className = "pill state" + (error ? " reject" : kind === "good" ? " good" : kind === "busy" ? " caution" : "");
}
function failure(error, fallback) {
  // fetch() rejects with TypeError when the local backend is not reachable.
  if (error instanceof TypeError) return "Backend unavailable. Start it with python3 -m studio.";
  return (fallback ? fallback + ": " : "") + error.message;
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
  verdict("No receipt yet");
}
function count() {$("source-count").textContent = source.value.length + " / 4096";}
function download(text, filename, type) {
  const url = URL.createObjectURL(new Blob([text], {type}));
  const a = document.createElement("a"); a.href = url; a.download = filename;
  document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
}
const operations = ["payment","check","run","prove","shield","edge-connect","reset"];
async function action(fn) {
  if (busy) return;
  busy = true; operations.forEach(id => $(id).disabled = true);
  source.disabled = true; $("example").disabled = true; $("scenario").disabled = true;
  document.querySelectorAll(".target").forEach(b => b.disabled = true);
  try {await fn();} catch (error) {message(error.handled || failure(error), true);}
  finally {
    busy=false; operations.forEach(id => $(id).disabled = false);
    source.disabled=false; $("example").disabled=false; $("scenario").disabled=false;
    document.querySelectorAll(".target").forEach(b=>b.disabled=false);
  }
}
$("reset").addEventListener("click", () => {
  if (edited && !window.confirm("Replace your edited source with the example? Your edits will be lost.")) return;
  source.value = snippets[$("example").value] || ""; edited = false; count(); resetResults(); message("Ready. Example loaded.");
});
source.addEventListener("input", () => {edited=true;count();resetResults();message("Ready. Source changed; run a new check.");});
document.querySelectorAll(".vbtn").forEach(b => b.addEventListener("click", () => view(b.dataset.view)));
function view(name) {
  document.querySelector(".workspace").dataset.view = name;
  document.querySelectorAll(".vbtn").forEach(v => {const on=v.dataset.view===name;v.classList.toggle("active",on);v.setAttribute("aria-pressed",String(on));});
}
$("scenario").addEventListener("change", () => {resetResults();message("Ready. Scenario changed; run again.");});
document.querySelectorAll(".tab").forEach(b => b.addEventListener("click", () => tab(b.dataset.tab)));
document.querySelectorAll(".target").forEach(b => b.addEventListener("click", () => {
  target=b.dataset.target; document.querySelectorAll(".target").forEach(t => {
    const active=t===b; t.classList.toggle("active", active);t.setAttribute("aria-pressed",String(active));
  });resetResults();message("Ready. Target selected; run a fixture.");
}));
$("check").addEventListener("click", () => action(async () => {
  resetResults(); message("Checking source…", false, "busy"); tab("ir"); view("results");
  let data;
  try {data=await api("/api/check",{source:source.value});}
  catch (error) {if (error.status===422) {$("ir-output").textContent=error.message;verdict("Invalid source","reject");error.handled="Invalid source. See the diagnostic in Typed IR.";} throw error;}
  artifacts.ir=data.ir_text; $("ir-output").textContent=data.ir_text;
  $("download-ir").disabled=false; verdict("Type checked","good");
  message("Type checked. Kernel proof not attached.", false, "good");
}));
$("run").addEventListener("click", () => action(async () => {
  resetResults();tab("trace");view("results");message("Running fixture…", false, "busy");
  let data;
  try {data=await api("/api/run",{source:source.value,target,scenario:$("scenario").value});}
  catch (error) {if (error.status===422) {verdict("Invalid source","reject");error.handled="Invalid source: "+error.message;} throw error;}
  const accepted = data.verdict === "accepted", shapeOnly = data.verdict === "interface_only";
  verdict(accepted ? "Fixture accepted" : shapeOnly ? "Interface only" : "Fixture rejected · " + data.verdict,
          accepted ? "good" : shapeOnly ? "caution" : "reject");
  $("trace-empty").hidden=true;
  const summary=document.createElement("p");summary.textContent=data.target+" · "+data.amount_atoms+" "+data.asset.toUpperCase()+" base units · "+data.evidence_kind;
  $("steps").appendChild(summary);
  for (const step of data.steps) {
    const el=document.createElement("div");el.className="step "+(step.verdict==="accepted"?"good":step.verdict==="interface_only"?"":"reject");
    const heading=document.createElement("strong");heading.textContent="Step "+step.step+" · "+step.verdict;
    const detail=document.createElement("small");detail.textContent=(step.state_changed?"State changed":"State unchanged")+" · Receipt reconstructed";
    el.append(heading,detail);$("steps").appendChild(el);
  }
  artifacts.receipt=data.receipt_text; $("receipt-output").textContent=data.receipt_text;
  $("download-receipt").disabled=false; message(accepted ? "Fixture accepted. Simulated; no transaction or kernel proof." : shapeOnly ? "Interface fixture only. No native execution." : "Fixture rejected. Simulated; no transaction.", false, accepted ? "good" : "");
}));
$("prove").addEventListener("click", () => action(async () => {
  message("Generating obligations…", false, "busy");
  artifacts.proof="";$("proof-output").textContent="Generating obligations…";$("proof-meta").textContent="";$("download-proof").disabled=true;
  const data=await api("/api/prover",{source:source.value});
  artifacts.proof=data.lean_source; $("proof-output").textContent=data.lean_source;
  $("proof-meta").textContent="Generated, not checked · "+data.checker+" · SHA-256 "+data.artifact_sha256;
  $("download-proof").disabled=false; message("Generated, not checked. Run the pinned Lean checker separately.", false, "busy");
}));
$("shield").addEventListener("click", () => action(async () => {
  $("shield-state").textContent="Running local demo…";
  try {const data=await api("/api/shield",{});
    $("shield-state").textContent=JSON.stringify(data,null,2);
  } catch(error) {
    if (error.status===503) {error.handled="Dependency missing. Crust Shield is optional; see DEVELOPER-PREVIEW.md.";}
    $("shield-state").textContent=error.handled||failure(error);throw error;}
}));
$("edge-connect").addEventListener("click", () => action(async () => {
  $("edge-state").textContent="Checking…";$("edge-detail").textContent="Read-only genesis request";
  try {const data=await api("/api/edgenet",{});
    $("edge-state").textContent=data.genesis_matches?"Genesis matched":"Not verified";
    $("edge-detail").textContent="Read-only · no transaction";
    message(data.genesis_matches?"Ready. EdgeNet identity matched the pinned genesis (read-only).":"Read-only check failed: genesis did not match.", !data.genesis_matches);
  } catch(error){$("edge-state").textContent="Read-only check failed";$("edge-detail").textContent="No verified identity";
    error.handled="Read-only check failed. "+failure(error);throw error;}
}));
$("download-source").addEventListener("click", () => download(source.value,"playground.crust","text/plain"));
$("download-ir").addEventListener("click", () => download(artifacts.ir,"playground.ir.json","application/json"));
$("download-receipt").addEventListener("click", () => download(artifacts.receipt,"crust-fixture.json","application/json"));
$("download-proof").addEventListener("click", () => download(artifacts.proof,"Generated.lean","text/plain"));
(async () => {try {snippets=await api("/api/examples"); source.value=snippets.policy; count();message("Ready.");}
catch(error){message(failure(error,"Backend unavailable"),true);}})();

let paymentReceipt;
const picker = $("payment-case");
function showPayment() {
  if (!paymentReceipt) return;
  const row = paymentReceipt.cases[picker.selectedIndex];
  $("payment-ix").textContent = JSON.stringify({...paymentReceipt.instruction, keys:row.keys, data:row.data_hex}, null, 2);
  const change = key => row.before[key] + " → " + row.after[key];
  $("payment-state").textContent = [
    (row.accepted ? "Accepted" : "Rejected") + " · " + row.cu + " CU",
    row.cpi ? "Token CPI invoked" : "Stopped before CPI",
    "Vault balance     " + change("source"),
    "Recipient         " + change("destination"),
    "Remaining limit   " + change("remaining"),
    "Vault nonce       " + change("vault_nonce"),
    "Source nonce      " + change("source_nonce"),
    row.accounts_unchanged ? "All three accounts unchanged" : "Payout committed locally"
  ].join("\n");
  $("payment-log").textContent = ["Case data (hex) " + row.data_hex,
    "Controller " + row.controller, "Signer " + row.signed, ...row.logs].join("\n");
}
picker.addEventListener("change", showPayment);
$("payment").addEventListener("click", () => action(async () => {
  paymentReceipt = null;
  picker.disabled = $("payment-save").disabled = true;
  picker.replaceChildren();
  for (const id of ["payment-state","payment-log","payment-ix"]) $(id).textContent = "";
  $("payment-status").textContent = "Replaying locally…";
  try {
    paymentReceipt = await api("/api/payment", {});
    for (const row of paymentReceipt.cases) picker.add(new Option(row.case, row.case));
    picker.value = "payout";
    showPayment();
    $("payment-status").textContent = paymentReceipt.cases.length +
      " cases matched · Local runtime only · Lean unchecked";
    picker.disabled = $("payment-save").disabled = false;
  } catch (error) {
    $("payment-status").textContent = error.message;
    throw error;
  }
}));
$("payment-save").addEventListener("click", () => {
  if (paymentReceipt) download(JSON.stringify(paymentReceipt, null, 2) + "\n",
    "crust-payment.json", "application/json");
});
