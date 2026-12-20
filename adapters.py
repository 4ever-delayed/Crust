"""Dionysus P0 capability vocabulary. Declarations are not receipts."""
from enum import Enum

class Chain(str, Enum):
    BITCOIN = "bitcoin"
    SOLANA = "solana"
    ETHEREUM = "ethereum"
    ZCASH = "zcash"

class Capability(str, Enum):
    PAYMENT_OBSERVATION = "payment_observation"
    PQ_INTENT_SIGNATURE = "pq_intent_signature"
    SHIELDED_PAYLOAD = "shielded_payload"

def negotiate(chain, capability, *, mode):
    """Only the local EdgeNet model can be selected. No live adapter exists."""
    if type(chain) is not Chain or type(capability) is not Capability:
        raise ValueError("Unknown chain or capability")
    if (chain, capability, mode) == (
        Chain.SOLANA, Capability.PAYMENT_OBSERVATION, "fixture"
    ):
        return "solana.edgenet.fixture"
    raise NotImplementedError("Capability unavailable; no fallback")
