"""Stateful order-admission replay on synthetic inputs. No credentials, RPC, wallet or keys.

The Crust interpreter and the generated Python run admission.crust through a thin adapter
that only reads state and writes the values the model returns. After every step both must
equal an independent integer reference (written from the documented rules, not from the
model) on the verdict, the refusal code and the full modeled state. A refused step must
leave the full state unchanged. Negative controls edit the model to drop nonce consumption,
margin reservation or round-up, and the replay must reject each edit.

Usage, from the repository root:  PYTHONPATH=. python3 examples/private-perps/admission_replay.py
"""
import copy
import hashlib
import json
import random
import sys
from pathlib import Path

from compiler import interp
from compiler.codegen_py import generate_python
from compiler.parser import parse_source
from compiler.typecheck import check_module

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "admission.crust"
U64_MAX = 2**64 - 1
CODES = {0: "accepted", 1: "bad_params", 2: "invalid_pre_state", 3: "envelope_unauthenticated",
         4: "wrong_market", 5: "out_of_scope", 6: "key_epoch", 7: "expired", 8: "stale_price",
         9: "collateral_evidence", 10: "nonce_used", 11: "notional_overflow", 12: "insufficient_margin"}


# ---- independent reference ---------------------------------------------------------------

def reference_step(cfg, state, it):
    """Return (code, post_state). Plain integers; every rule restated from the README."""
    coll, res = state["accounts"].get(it["authority"], (0, 0))
    key = (it["authority"], it["market"], it["nonce"])
    if it["size"] == 0 or it["price"] == 0 or not 1 <= cfg["imr_bps"] <= 10_000:
        return 1, state
    if res > coll:
        return 2, state
    if not it["envelope_ok"]:
        return 3, state
    if it["market"] != cfg["market"]:
        return 4, state
    if it["scope"] != (it["authority"], it["market"]):
        return 5, state
    if it["epoch"] != cfg["epoch"]:
        return 6, state
    if it["slot"] > it["expires"]:
        return 7, state
    age = it["slot"] - it["price_slot"]
    if age < 0 or age > cfg["max_age"]:
        return 8, state
    if not it["collateral_evidence"]:
        return 9, state
    if key in state["used"]:
        return 10, state
    notional = it["size"] * it["price"]
    if notional > U64_MAX:
        return 11, state
    need = -(-notional * cfg["imr_bps"] // 10_000)
    if need > coll - res:
        return 12, state
    post = copy.deepcopy(state)
    post["accounts"][it["authority"]] = (coll, res + need)
    post["used"].add(key)
    return 0, post


# ---- the Crust model through the adapter -----------------------------------------------

def load(source):
    parsed = parse_source(source)
    namespace = {}
    exec(generate_python(parsed, check_module(parsed)), namespace)
    module = interp.load_module(source)
    return [lambda name, *a: interp.call(module, name, *a), lambda name, *a: namespace[name](*a)]


def model_step(call, cfg, state, it):
    coll, res = state["accounts"].get(it["authority"], (0, 0))
    key = (it["authority"], it["market"], it["nonce"])
    seen = key in state["used"]
    code = call("admit", it["size"], it["price"], cfg["imr_bps"], coll, res, it["envelope_ok"], cfg["market"],
                it["market"], it["authority"], it["scope"][0], it["scope"][1], it["epoch"], cfg["epoch"],
                it["slot"], it["expires"], it["price_slot"], cfg["max_age"], it["collateral_evidence"], seen)
    post = copy.deepcopy(state)
    new_res = call("post_reserved", code, res, it["size"], it["price"], cfg["imr_bps"])
    new_coll = call("post_collateral", code, coll)
    if (new_coll, new_res) != (coll, res) or it["authority"] in state["accounts"]:
        post["accounts"][it["authority"]] = (new_coll, new_res)
    if call("post_nonce_used", code, seen):
        post["used"].add(key)
    else:
        post["used"].discard(key)
    return code, post


def run_sequence(calls, cfg, state, intents, tally):
    ref = copy.deepcopy(state)
    models = [copy.deepcopy(state) for _ in calls]
    codes = []
    for step, it in enumerate(intents):
        want, ref_post = reference_step(cfg, ref, it)
        codes.append(want)
        for i, call in enumerate(calls):
            got, post = model_step(call, cfg, models[i], it)
            if got != want or post != ref_post:
                raise AssertionError(f"step {step}: backend {i} code {got} vs {want}; "
                                     f"state {post} vs {ref_post}")
            if got and post != models[i]:
                raise AssertionError(f"step {step}: refusal {got} changed the modeled state")
            models[i] = post
        if want and ref_post != ref:
            raise AssertionError("reference refusal changed state")
        ref = ref_post
        tally[CODES[want]] = tally.get(CODES[want], 0) + 1
    return codes


# ---- fixtures ------------------------------------------------------------------------------

CFG = {"market": 7, "imr_bps": 1000, "max_age": 25, "epoch": 3}
A, B = 101, 202


def intent(**kw):
    base = {"authority": A, "market": 7, "nonce": 1, "size": 10, "price": 1001, "slot": 100,
            "expires": 120, "price_slot": 90, "epoch": 3, "envelope_ok": True,
            "collateral_evidence": True}
    base.update(kw)
    base.setdefault("scope", (base["authority"], base["market"]))
    return base


def start(accounts=None):
    return {"accounts": {A: (5000, 0), B: (2_000_000, 0), **(accounts or {})}, "used": set()}


def named_sequences():
    # 10 lots at 1001 = 10,010 notional; 10% rounded up = 1,001 margin.
    return {
        "accept then duplicate": (start(), [intent(), intent(), intent(nonce=2)]),
        "duplicate after a refusal does not consume": (start(), [intent(envelope_ok=False), intent()]),
        "same nonce, other authority": (start(), [intent(), intent(authority=B)]),
        "same nonce, other market is refused": (start(), [intent(), intent(market=8)]),
        "exact margin accepted": (start({A: (1001, 0)}), [intent(), intent(nonce=2)]),
        "one short of margin": (start({A: (1000, 0)}), [intent(), intent(nonce=1, size=9)]),
        "margin fills free collateral": (start({A: (3003, 0)}), [intent(nonce=n) for n in range(1, 5)]),
        "rounding up": (start({A: (1, 0)}), [intent(size=1, price=1), intent(nonce=2, size=1, price=10),
                                                intent(nonce=3, size=1, price=11)]),
        "stale price": (start(), [intent(price_slot=74), intent(price_slot=75), intent(nonce=2, price_slot=101)]),
        "expiry boundary": (start(), [intent(slot=121, price_slot=100), intent(slot=120, price_slot=100)]),
        "wrong market or authority": (start(), [intent(market=8), intent(scope=(B, 7)), intent(scope=(A, 8)),
                                                intent(authority=B, scope=(A, 7)), intent()]),
        "invalid key epoch": (start(), [intent(epoch=2), intent(epoch=4), intent()]),
        "notional overflow": (start({A: (U64_MAX, 0)}), [intent(size=2**32, price=2**32),
                                                           intent(size=2**32, price=2**32 - 1)]),
        "full u64 notional": (start({A: (U64_MAX, 0)}), [intent(size=1, price=U64_MAX),
                                                           intent(nonce=2, size=1, price=U64_MAX)]),
        "missing evidence": (start(), [intent(collateral_evidence=False), intent(envelope_ok=False), intent()]),
        "bad params": (start(), [intent(size=0), intent(price=0), intent()]),
        "invalid pre-state": (start({A: (10, 11)}), [intent()]),
        "unknown authority has no collateral": (start(), [intent(authority=999, scope=(999, 7))]),
    }


# The codes each named sequence must produce, worked out by hand from the rules above.
EXPECTED = {
    "accept then duplicate": [0, 10, 0], "duplicate after a refusal does not consume": [3, 0],
    "same nonce, other authority": [0, 0], "same nonce, other market is refused": [0, 4],
    "exact margin accepted": [0, 12], "one short of margin": [12, 0], "margin fills free collateral": [0, 0, 0, 12],
    "rounding up": [0, 12, 12], "stale price": [8, 0, 8], "expiry boundary": [7, 0],
    "wrong market or authority": [4, 5, 5, 5, 0], "invalid key epoch": [6, 6, 0], "notional overflow": [11, 0],
    "full u64 notional": [0, 0], "missing evidence": [9, 3, 0], "bad params": [1, 1, 0],
    "invalid pre-state": [2], "unknown authority has no collateral": [12],
}


def random_sequences(n_seq, n_steps, seed):
    rng = random.Random(seed)
    for _ in range(n_seq):
        state = start({A: (rng.choice([0, 1000, 1001, 5000, 10**6]), 0),
                         B: (rng.choice([0, 1, 10**9, U64_MAX]), 0)})
        intents = []
        for _ in range(n_steps):
            auth = rng.choice([A, B, 999])
            mkt = rng.choice([7, 7, 7, 8])
            slot = rng.randrange(80, 140)
            it = intent(authority=auth, market=mkt, nonce=rng.randrange(1, 6),
                        size=rng.choice([0, 1, 9, 10, 2**32, rng.randrange(1, 10**6)]),
                        price=rng.choice([0, 1, 1001, 2**32, U64_MAX, rng.randrange(1, 10**6)]),
                        slot=slot, expires=slot + rng.choice([-1, 0, 0, 5]),
                        price_slot=slot - rng.choice([-1, 0, 25, 26, 3]), epoch=rng.choice([3, 3, 3, 2]),
                        envelope_ok=rng.random() > 0.1, collateral_evidence=rng.random() > 0.1)
            if rng.random() < 0.1:
                it["scope"] = (rng.choice([A, B]), rng.choice([7, 8]))
            intents.append(it)
        yield state, intents


def replay(source):
    calls = load(source)
    tally, steps, seqs = {}, 0, 0
    for name, (state, intents) in named_sequences().items():
        codes = run_sequence(calls, CFG, state, intents, tally)
        if codes != EXPECTED[name]:
            raise AssertionError(f"{name}: codes {codes}, written rules say {EXPECTED[name]}")
        steps += len(intents)
        seqs += 1
    named_steps = steps
    for state, intents in random_sequences(300, 25, seed=0x5EED):
        run_sequence(calls, CFG, state, intents, tally)
        steps += len(intents)
        seqs += 1
    for cfg_bps in (1, 10_000, 0, 10_001):
        cfg = dict(CFG, imr_bps=cfg_bps)
        for state, intents in random_sequences(20, 10, seed=cfg_bps):
            run_sequence(calls, cfg, state, intents, tally)
            steps += len(intents)
            seqs += 1
    return {"sequences": seqs, "steps": steps, "named_steps": named_steps, "outcomes": dict(sorted(tally.items()))}


NEGATIVE_CONTROLS = [
    ("nonce consumption removed", "    code == 0 || nonce_used\n", "    nonce_used\n"),
    ("margin reservation removed",
     "    if code == 0 { reserved + margin(size, price, imr_bps) } else { reserved }\n", "    reserved\n"),
    ("margin rounded down", "    ceildiv(size * price, imr_bps, 10000)\n", "    muldiv(size * price, imr_bps, 10000)\n"),
    ("refusal consumes the nonce", "    code == 0 || nonce_used\n", "    true\n"),
    ("nonce check dropped", "    else if nonce_used { 10 }\n", ""),
    ("expiry slot refused", "    else if slot > expires { 7 }\n", "    else if slot >= expires { 7 }\n"),
]


def main():
    source = SOURCE.read_text()
    result = replay(source)
    controls = {}
    for name, old, new in NEGATIVE_CONTROLS:
        if source.count(old) != 1:
            raise AssertionError("negative-control site not unique: " + name)
        try:
            replay(source.replace(old, new))
            controls[name] = "accepted"
        except Exception as e:  # mismatch or trap: the edit was detected
            controls[name] = "rejected: " + str(e).splitlines()[0][:100]
    if any(not v.startswith("rejected") for v in controls.values()):
        print(json.dumps(controls, indent=2))
        sys.exit("a negative control was not rejected")
    print(json.dumps({"scope": "synthetic stateful admission only", "source_sha256":
                      hashlib.sha256(source.encode()).hexdigest(), **result,
                      "negative_controls": controls, "live_execution": False}, indent=2))


if __name__ == "__main__":
    main()
