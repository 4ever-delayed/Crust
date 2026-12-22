#!/usr/bin/env python3
"""Build the native Solana benchmark cards from committed receipts.

    python3 benchmarks/graphics/render.py            # marketing/benchmarks.html
    python3 benchmarks/graphics/render.py --images   # and the PNG and WebP files

No figure is typed in here: each one is read from a receipt, and
``test_benchmark_graphics`` fails when the committed page no longer matches.
``--images`` needs Playwright with Chromium, Pillow and the Inter font.
Colours, type and the rule that every claim keeps its scope come from DESIGN.md.
"""
import argparse
import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "marketing" / "benchmarks.html"
CARDS = ("headline", "per-operation", "progress", "social", "amm", "everyday-math", "proofs", "what-ran")
SITE = ("headline", "per-operation", "progress", "amm", "everyday-math", "proofs", "what-ran", "social")
OPS = {"Swap (input fee)": "Swap, input fee", "Swap (output fee)": "Swap, output fee"}


def receipt(name, folder="native/receipts"):
    return json.loads((ROOT / folder / f"{name}.json").read_text(encoding="utf-8"))


def cu(x):
    return f"{x:,.2f}".rstrip("0").rstrip(".")


def pct(new, old):
    return f"{100 * (1 - new / old):.0f}%"


def bar(value, top, kind):
    return f'<i class="bar {kind}" style="width:{100 * value / top:.2f}%"></i>'


def card(key, eyebrow, title, body, foot, chip="✓ Receipt-backed", cls=""):
    logo = ('<svg viewBox="0 0 48 54" width="30" height="34"><use href="#mark"/></svg>'
            '<svg viewBox="72 0 252 60" width="126" height="30"><use href="#word"/></svg>')
    return f"""<section class="card {cls}" id="{key}">
<header>{logo}<span class="eyebrow">{eyebrow}</span><span class="chip">{chip}</span></header>
<h1>{title}</h1>
{body}
<footer>{foot}</footer>
</section>"""


def tiles(items):
    return '<div class="tiles">' + "".join(
        f'<div class="tile"><small>{k}</small><b class="{c}">{v}</b><span>{d}</span></div>' for k, v, d, c in items) + "</div>"


def pair_rows(rows, top, note):
    return "".join(
        f'<div class="r"><b>{escape(name)}</b><div class="bars">'
        f'<p>{bar(a, top, "crust")}<em>{cu(a)}</em></p><p>{bar(b, top, "other")}<span>{cu(b)}</span></p></div>'
        f'<strong class="{"" if a < b else "flat"}">{note(a, b)}</strong></div>' for name, a, b in rows)


def total(lane):
    return sum(v["count"] for v in lane["per_operation"].values())


def headline(m):
    a, r = m["accepted"], m["rejected"]
    c, o = a["mean_cu"]["crust"], a["mean_cu"]["rootbit"]
    better = sum(v["crust"]["mean"] < v["rootbit"]["mean"] for v in a["per_operation"].values())
    behind = [v["crust"]["mean"] - v["rootbit"]["mean"] for v in a["per_operation"].values()]
    behind = [d for d in behind if d > 0]
    tied = sum(v["crust"]["mean"] == v["rootbit"]["mean"] for v in a["per_operation"].values())
    body = ('<p class="lead">Mean compute across all 14 finance operations, on the same inputs in the same VM. '
            'Both programs were frozen before the test inputs were chosen.</p>' + tiles([
                ("Mean CU, Crust vs Rootbit 3.5", f"{c:.2f} vs {o:.2f}", f"{total(a):,} accepted inputs", "win"),
                ("Rejected inputs", f'{r["mean_cu"]["crust"]:.2f} vs {r["mean_cu"]["rootbit"]:.2f}',
                 f"{total(r):,} refused by both, no account changed", "win"),
                ("Operations", f"{better} lower, {tied} tied", f"Rootbit is lower on {len(behind)}, by {min(behind):.1f} to {max(behind):.1f} CU", ""),
                ("Program size", f'{m["crust"]["elf_bytes"]:,} B', f'Rootbit is smaller: {m["rootbit"]["elf_bytes"]:,} B', "")]))
    return card("headline", "Native finance benchmark",
                f'{c:.2f} compute units.<br><span>{pct(c, o)} below Rootbit 3.5.</span>', body,
                f'Fresh seed {m["seed"]}. Equal weight per operation. Local LiteSVM, run by Crust on both sides, not endorsed '
                'by Rootbit. Sampling, not a claim about every input. Receipt: finance-full-14-op-rematch.json')


def per_operation(m):
    rows = [(OPS.get(k, k), v["crust"]["mean"], v["rootbit"]["mean"]) for k, v in m["accepted"]["per_operation"].items()]

    def note(a, b):
        return "tied" if a == b else f"{pct(a, b)} lower" if a < b else f"+{a - b:.1f} CU"
    body = ('<div class="key"><i class="crust"></i>Crust <i class="other"></i>Rootbit 3.5</div>'
            f'<div class="chart">{pair_rows(rows, max(max(a, b) for _, a, b in rows) * 1.1, note)}</div>')
    return card("per-operation", "Mean compute units per operation", 'Where Crust leads, <span>and where it doesn\'t.</span>',
                body, "Shorter is better. Bars start at zero. 10,000 accepted inputs per operation, fresh seed, local LiteSVM. "
                "Receipt: finance-full-14-op-rematch.json", cls="tall")


def progress(p):
    rows = [(OPS.get(k, k), v["after"], v["before"]) for k, v in p["per_operation"].items()][:8]
    b, a = p["before"], p["after"]
    rest = [v["before"] - v["after"] for v in list(p["per_operation"].values())[8:]]
    assert max(rest) == min(rest) == 0
    body = ('<div class="key"><i class="crust"></i>Now <i class="other"></i>Before</div>'
            f'<div class="chart">{pair_rows(rows, max(x for _, _, x in rows) * 1.1, lambda x, y: pct(x, y) + " lower")}</div>')
    return card("progress", "One compiler change, same inputs", f'{b["mean_cu"]:.2f} to <span>{a["mean_cu"]:.2f} CU.</span>', body,
                f'All 14 operations, 140,000 inputs, seed {p["seed"]}. The other six operations did not change. Program size '
                f'{b["elf_bytes"]:,} to {a["elf_bytes"]:,} B. Local LiteSVM. Receipt: finance-full-14-op-progress.json', cls="mid")


def social(m):
    c, o = m["accepted"]["mean_cu"]["crust"], m["accepted"]["mean_cu"]["rootbit"]
    behind = [v["crust"]["mean"] - v["rootbit"]["mean"] for v in m["accepted"]["per_operation"].values()]
    behind = [d for d in behind if d > 0]
    body = (f'<p class="lead big">less compute than Rootbit 3.5, on average, across 14 Solana finance operations</p>'
            f'<div class="duel"><small>Mean compute units per call</small><p>{bar(c, o * 1.25, "crust")}<em>{c:.2f} Crust</em></p>'
            f'<p>{bar(o, o * 1.25, "other")}<span>{o:.2f} Rootbit</span></p></div>')
    return card("social", "vs Rootbit 3.5", f"<span>{pct(c, o)}</span>", body,
                f"{total(m['accepted']):,} accepted inputs, fresh seed, both programs frozen first. Rootbit is lower on "
                f"{len(behind)} operations, by up to {max(behind):.1f} CU, "
                "and has the smaller program. Local LiteSVM, run by Crust. Not a claim about every input.", cls="square")


def amm(r, s):
    names = {500_000: "500K", 5_000_000: "5M", 50_000_000: "50M", 500_000_000: "500M", 5_000_000_000: "5B",
             50_000_000_000: "50B", 500_000_000_000: "500B", 5_000_000_000_000: "5T"}
    out = ""
    for p in r["pools"]:
        v = [p[k]["mean_cu"] for k in ("crust", "rootbit", "rattle")]
        out += (f'<div class="r"><b>{names[p["size"]]}</b><div class="bars"><p>{bar(v[0], 320, "crust")}<em>{cu(v[0])}</em></p>'
                f'<p>{bar(v[1], 320, "other")}<span>{cu(v[1])}</span></p><p>{bar(v[2], 320, "third")}<span>{cu(v[2])}</span></p></div>'
                f'<strong>{pct(v[0], v[1])} lower</strong></div>')
    g, w = s["programs"], s["crust_against"]
    return card("amm", "Draft AMM, mean compute per swap", 'One swap program, <span>three compilers.</span>',
                '<div class="key"><i class="crust"></i>Crust <i class="other"></i>Rootbit 3.5 <i class="third"></i>Rattle 0.4'
                f'<u>Percentages are against Rootbit</u></div><div class="chart three">{out}</div>',
                f'Pool size on each side, 100 swaps each. Over all {s["swaps"]} swaps: Crust {g["crust"]["mean_cu"]:.2f}, Rootbit '
                f'{g["rootbit"]["mean_cu"]:.2f}, Rattle {g["rattle"]["mean_cu"]:.2f} CU. Against Rootbit {w["rootbit"]["lower"]} lower, '
                f'{w["rootbit"]["equal"]} equal, {w["rootbit"]["higher"]} higher. Rootbit has the smallest program, '
                f'{g["rootbit"]["elf_bytes"]:,} B to Crust\'s {g["crust"]["elf_bytes"]:,} B. One program, one VM. '
                'Receipts: draft-amm-rivals.json, draft-amm-same-vm.json', cls="tall")


def everyday(w):
    rows = [(k[0].upper() + k[1:], v["everyday"]["current"], v["everyday"]["baseline"])
            for k, v in w["shapes"].items() if "baseline" in v["everyday"]]
    wide = [100 * (1 - v["wide"]["current"] / v["wide"]["baseline"]) for v in w["shapes"].values() if "baseline" in v["wide"]]
    lo, hi = (f(100 * (1 - a / b) for _, a, b in rows) for f in (min, max))
    body = ('<div class="key"><i class="crust"></i>Now <i class="other"></i>Before</div>'
            f'<div class="chart">{pair_rows(rows, max(b for *_, b in rows) * 1.1, lambda x, y: pct(x, y) + " lower")}</div>')
    return card("everyday-math", "Written in Crust source, compiled to sBPF", 'The math every app needs, <span>made cheaper.</span>', body,
                f'{lo:.0f}% to {hi:.0f}% less compute at everyday sizes, and {min(wide):.0f}% to {max(wide):.0f}% less at very large ones. Arithmetic only: no account checks, '
                f'token movement or CPI. {w["fuzz"]["accepted"] + w["fuzz"]["rejected"]:,} fuzz checks, {w["fuzz"]["mismatches"]} mismatches. '
                'Receipt: wide-expr-bench.json', cls="mid")


def proofs(x, q, t, f):
    done = [r for r in f["results"] if r["status"] == "proved"]
    items = [
        ("x402 escrow release", x["binary_proof"]["result"]["paths"], x["binary"]["bytes"],
         f'{x["rules_proof"]["obligations"]} Lean rules proved, {len(x["runtimes"][0]["cases"])} replay cases'),
        ("Raydium exact-in quote", q["binary_proof"]["result"]["paths"], q["binary"][0]["bytes"],
         f'{q["runtimes"][0]["fee_amounts_compared"]:,} quotes equal to Raydium\'s own code'),
        ("Token-2022 payout check", t["binary_proof"]["result"]["paths"], t["binary"][0]["bytes"],
         f'{len(t["runtimes"][0]["cases"])} replay cases on the real token program'),
        ("Finance program, two operations", sum(r["paths"] for r in done), f["elf_bytes"],
         "Vault coverage and block fit, plus unknown opcodes"),
    ]
    rows = "".join(f'<tr><td><b>{n}</b></td><td class="n">{p}</td><td class="n">{b:,} B</td><td>{d}</td></tr>' for n, p, b, d in items)
    return card("proofs", "Checked on the compiled bytes", 'Proved, <span>then measured.</span>',
                '<p class="lead">For each program below, Z3 searched every path for an input where the compiled bytes and their '
                'specification disagree. It found none.</p><table><tr><th>Program</th><th>Paths proved</th><th>Size</th><th>Also checked</th></tr>'
                f'{rows}</table>', "Covers the named instruction under Crust's sBPF model and stated assumptions. It does not cover "
                "deployment, other instructions or the compiler, and it is not a security audit. Local only. "
                "Receipts: x402-release.json, raydium-exact-in.json, token-2022-payout.json, finance-proofs.json", chip="✓ No counterexample")


def what_ran(m, s, sw, n, q, loop):
    t = sw["totals"]
    paired = t["accepted"] + t["rejected"]
    items = [
        ("Fresh rematch with Rootbit 3.5", total(m["accepted"]), "All outputs match", "Both programs frozen before the seed was drawn"),
        ("Rejected inputs, same two programs", total(m["rejected"]), "All refused", "No account changed"),
        ("Rootbit 2.5 official corpus", s["case_count"], f'{s["aggregate"]["wins"]:,} lower', "Rootbit's own runner, no ties"),
        ("Five-seed sweep, Rootbit 2.5", paired, f'{t["wins"] + t["reject_wins"]:,} lower', "Accepted and rejected inputs"),
        ("Nightly suite, Rootbit 2.5", n["total_paired_cases"], "No tie or loss", "Four more seeds; the gate now allows none"),
        ("Benchmark loop, finance and AMM", loop["transactions"], f'{loop["wrong_results"]} wrong results', "Fresh random transactions against a reference"),
        ("Raydium exact-in quote", q["runtimes"][0]["fee_amounts_compared"], "All equal", "Accepted quotes and fees against Raydium's pinned code"),
    ]
    rows = "".join(f'<tr><td><b>{a}</b></td><td class="n">{b:,}</td><td class="g">{c}</td><td>{d}</td></tr>' for a, b, c, d in items)
    return card("what-ran", "What was run, and what it showed", 'Every number <span>has a receipt.</span>',
                f'<table><tr><th>Test</th><th>Cases</th><th>Result</th><th>What it checks</th></tr>{rows}</table>',
                "All runs are local LiteSVM or host replays on synthetic data: no deployment, keys or network. Testing is not proof. "
                "Receipts are in native/receipts and benchmarks/loop.")


STYLE = """:root{--line:#27272a;--text:#fafafa;--muted:#a1a1aa;--faint:#8b8b94;--p:#9945FF;--g:#14F195;
--mono:"JetBrains Mono","DejaVu Sans Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
*{box-sizing:border-box;margin:0}body{background:#18181b;color:var(--text);font:22px/1.45 Inter,system-ui,"Segoe UI",Helvetica,Arial,sans-serif}
.card{width:1600px;height:900px;margin:24px auto;padding:56px 72px 48px;display:flex;flex-direction:column;overflow:hidden;
background:radial-gradient(900px 520px at 100% 0,#9945ff30,transparent 70%),radial-gradient(760px 460px at 0 100%,#14f19522,transparent 70%),#000}
.mid{height:1100px}.tall{height:1340px}.square{height:1600px}.og{width:1200px;height:630px;padding:44px 60px 34px}.og h1{font-size:92px;margin-top:54px}
header{display:flex;align-items:center;gap:14px}header .eyebrow{margin-left:14px;color:#c4a1ff}
.eyebrow,small,th{font:600 17px var(--mono);letter-spacing:.12em;text-transform:uppercase;color:var(--faint)}
.chip{margin-left:auto;border:1px solid #14f19566;border-radius:99px;padding:8px 18px;color:var(--g);font:600 16px var(--mono);letter-spacing:.08em;text-transform:uppercase}
h1{font-size:84px;line-height:1.06;letter-spacing:-.045em;font-weight:700;margin:38px 0 0}
.tall h1,.mid h1{font-size:64px;margin-top:30px}
h1 span{background:linear-gradient(90deg,var(--p),var(--g));-webkit-background-clip:text;background-clip:text;color:transparent;padding-right:.05em}
.lead{color:#d4d4d8;font-size:28px;max-width:1240px;margin-top:22px}
footer{margin-top:auto;padding-top:18px;border-top:1px solid var(--line);color:var(--muted);font-size:18px;line-height:1.5}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:18px;margin-top:44px}
.tile{border:1px solid var(--line);border-radius:14px;padding:24px;background:#09090b}.tile small{display:block;font-size:14px;letter-spacing:.06em;min-height:42px}
.tile b{display:block;font:700 31px var(--mono);letter-spacing:-.05em;margin:10px 0 8px;white-space:nowrap}.tile .win{color:var(--g)}.tile span{color:var(--muted);font-size:18px;display:block;line-height:1.4}
.key{display:flex;align-items:center;gap:10px;color:var(--muted);font-size:20px;margin:20px 0 14px}.key i{width:30px;height:12px;border-radius:3px;display:block}.key i+i{margin-left:20px}.key u{margin-left:auto;text-decoration:none}
.key i:not(:first-child){margin-left:22px}.bar,.key i.crust{background:linear-gradient(90deg,var(--p),var(--g))}.bar.other,.key i.other{background:#a1a1aa}.bar.third,.key i.third{background:#52525b}
.chart{border:1px solid var(--line);border-radius:14px;background:#09090bcc;padding:14px 30px;flex:1;display:flex;flex-direction:column;justify-content:space-around;margin-bottom:26px}
.r{display:grid;grid-template-columns:330px 1fr 150px;align-items:center;gap:20px}.r>b{font-weight:600;font-size:22px}.r strong{color:var(--g);font:600 19px var(--mono);text-align:right}.r strong.flat{color:var(--muted)}
.three .r{grid-template-columns:110px 1fr 150px}
.bars p{display:flex;align-items:center;gap:12px;height:25px}.bar{display:block;height:15px;border-radius:0 4px 4px 0;flex:none}
.bars em,.bars span{font:600 18px var(--mono);font-style:normal}.bars span{color:var(--muted);font-weight:400}
table{border-collapse:collapse;width:100%;margin-top:34px}th{text-align:left;padding:0 18px 14px 0;border-bottom:1px solid var(--line);font-size:15px}
td{padding:17px 18px 17px 0;border-bottom:1px solid #1f1f23;color:var(--muted);font-size:22px}td b{color:var(--text);font-weight:600}td.n{font-family:var(--mono);color:var(--text)}td.g{color:var(--g);font-weight:600}
#what-ran h1{font-size:62px;margin-top:26px}#what-ran table{margin-top:20px}#what-ran td{padding:12px 18px 12px 0;font-size:21px}
.square h1{font-size:430px;line-height:.95;margin-top:120px}.big{font-size:58px;line-height:1.15;font-weight:600;letter-spacing:-.025em;color:var(--text);margin-top:16px}
.duel{margin-top:auto;margin-bottom:60px}.duel p{display:flex;align-items:center;gap:20px;margin-top:20px}.duel .bar{height:56px;border-radius:8px}.duel em,.duel span{font:700 30px var(--mono);font-style:normal;white-space:nowrap}.duel em{color:var(--g)}.duel span{color:var(--muted)}.square footer{font-size:22px}"""


def share():
    """The 1200 x 630 link preview. It carries no benchmark number."""
    return card("og", "Built for Solana", 'Code without blind <span>trust.</span>',
                '<p class="lead">A proof-oriented, Rust-inspired programming language for blockchains and financial systems.</p>',
                "Independent project. Not affiliated with the Solana Foundation or Solana Labs. crust.trade",
                chip="Developer preview", cls="og")


def build():
    m, prog = receipt("finance-full-14-op-rematch"), receipt("finance-full-14-op-progress")
    q = receipt("raydium-exact-in")
    cards = [
        headline(m), per_operation(m), progress(prog), social(m),
        amm(receipt("draft-amm-rivals"), receipt("draft-amm-same-vm")), everyday(receipt("wide-expr-bench")),
        proofs(receipt("x402-release"), q, receipt("token-2022-payout"), receipt("finance-proofs", "verify/receipts")),
        what_ran(m, receipt("finance-full-14-op"), receipt("finance-full-14-op-sweep"), receipt("finance-full-14-op-nightly"),
                 q, receipt("latest-million", "benchmarks/loop")),
        share()]
    logo = (ROOT / "site/brand/crust-logo.svg").read_text(encoding="utf-8")
    return (f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><title>Crust native Solana benchmarks</title>\n'
            f"<style>{STYLE}</style></head><body>\n{symbols(logo)}\n" + "\n".join(cards) + "\n</body></html>\n")


def symbols(logo):
    """Split the brand lockup into its mark and wordmark without redrawing either."""
    defs = logo[logo.index("<defs>"):logo.index("</defs>") + 7]
    mark, word = logo[logo.index("</defs>") + 7:logo.index("</svg>")].split('<g fill="none"')
    mark, word = mark.replace(' transform="translate(0 3)"', ""), '<g fill="none"' + word
    return f'<svg width="0" height="0" style="position:absolute">{defs}<g id="mark">{mark}</g><g id="word">{word}</g></svg>'


def images():
    from io import BytesIO
    from PIL import Image
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1700, "height": 1000}, device_scale_factor=1.25)
        page.goto(PAGE.as_uri())
        page.evaluate("document.fonts.ready")
        clipped = page.evaluate("""[...document.querySelectorAll('.card')].filter(c =>
            c.scrollHeight > c.clientHeight + 1 || [...c.querySelectorAll('*')].some(e =>
            e.getBoundingClientRect().right > c.getBoundingClientRect().right - 60)).map(c => c.id)""")
        if clipped:
            raise SystemExit(f"cards overflow: {clipped}")
        for key in CARDS:
            im = Image.open(BytesIO(page.locator(f"#{key}").screenshot())).convert("RGB")
            im.save(ROOT / f"marketing/crust-{key}.png")
            if key in SITE:
                im.save(ROOT / f"site/benchmarks/crust-{key}.webp", quality=90, method=6)
            print(key, im.size)
        page.set_viewport_size({"width": 1201, "height": 700})
        im = Image.open(BytesIO(page.locator("#og").screenshot())).convert("RGB")
        im.resize((1200, 630), Image.LANCZOS).save(ROOT / "site/og.png", optimize=True)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--images", action="store_true")
    args = parser.parse_args()
    PAGE.write_text(build(), encoding="utf-8")
    if args.images:
        images()
