"""Local fixture transport, not an authenticated network adapter."""
from dataclasses import dataclass
from pathlib import Path
import struct

from compiler import ast_nodes as A
from compiler.interp import call
from compiler.spec import check_spec, parse_spec_source

# Fixture-local identifiers, not Wormhole chain IDs or on-chain addresses.
ETHEREUM, SOLANA = 1, 2
PARTICIPANTS = {SOLANA: b"S" * 32, ETHEREUM: b"\0" * 12 + b"E" * 20}
FORMAT = struct.Struct(">4sBB32s32sQQ")


@dataclass(frozen=True)
class Message:
    source: int
    destination: int
    emitter: bytes
    receiver: bytes
    sequence: int
    value: int

    def encode(self):
        return FORMAT.pack(b"CR01", self.source, self.destination, self.emitter,
                           self.receiver, self.sequence, self.value)

    @classmethod
    def decode(cls, data):
        if type(data) is not bytes or len(data) != FORMAT.size:
            raise ValueError("invalid fixture frame length")
        magic, source, destination, emitter, receiver, sequence, value = FORMAT.unpack(data)
        if (magic != b"CR01" or {source, destination} != set(PARTICIPANTS)
                or sequence == 0):
            raise ValueError("invalid fixture frame header")
        return cls(source, destination, emitter, receiver, sequence, value)


class OfflineInbox:
    def __init__(self, chain, spec_path):
        spec = check_spec(parse_spec_source(Path(spec_path).read_text(encoding="utf-8")))
        if spec.chain != ({SOLANA: "solana", ETHEREUM: "ethereum"}[chain]):
            raise ValueError("wrong compiled model for inbox")
        self.rules = A.Module(items=spec.helpers)
        self.chain = chain
        self.consumed = set()
        self.inbox = []

    def receive(self, raw, *, fixture_verdict):
        if type(fixture_verdict) is not bool:
            raise ValueError("fixture verdict must be Boolean")
        msg = Message.decode(raw)
        replay_key = (msg.source, msg.emitter, msg.sequence)
        allowed = call(self.rules, "admit", fixture_verdict,
                       msg.emitter == PARTICIPANTS[msg.source],
                       msg.destination == self.chain and msg.receiver == PARTICIPANTS[self.chain],
                       replay_key in self.consumed)
        if allowed is True:
            self.consumed.add(replay_key)
            self.inbox.append(msg.value)
        return allowed


def run_demo(bundle):
    root = Path(bundle)
    sol = OfflineInbox(SOLANA, root/"solana/message.crust")
    eth = OfflineInbox(ETHEREUM, root/"ethereum/message.crust")
    outbound = Message(SOLANA, ETHEREUM, PARTICIPANTS[SOLANA],
                       PARTICIPANTS[ETHEREUM], 1, 42).encode()
    ack = Message(ETHEREUM, SOLANA, PARTICIPANTS[ETHEREUM],
                  PARTICIPANTS[SOLANA], 1, 42).encode()
    if eth.receive(outbound, fixture_verdict=False):
        raise RuntimeError("unverified message accepted")
    if not eth.receive(outbound, fixture_verdict=True):
        raise RuntimeError("valid outbound fixture rejected")
    if eth.receive(outbound, fixture_verdict=True):
        raise RuntimeError("replay accepted")
    if not sol.receive(ack, fixture_verdict=True):
        raise RuntimeError("valid acknowledgement rejected")
    return {"mode":"offline-fixture", "wire_bytes":len(outbound),
            "solana_to_ethereum":eth.inbox, "ethereum_to_solana":sol.inbox,
            "replay_rejected":True, "on_chain":False}


if __name__ == "__main__":
    import argparse
    import json
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bundle", type=Path)
    print(json.dumps(run_demo(p.parse_args().bundle), sort_keys=True))
