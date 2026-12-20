"""Launch a disposable offline Crust Token balance fixture. Never a mint."""
import json
from secrets import token_bytes
from dataclasses import replace

import crust_token as ct
import pq_shield


def demo():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA44PrivateKey
    realm, source_id, dest_id, mint = (token_bytes(32) for _ in range(4))
    ed, pq = Ed25519PrivateKey.generate(), MLDSA44PrivateKey.generate()
    authority = ed.public_key().public_bytes_raw()
    dest_authority = Ed25519PrivateKey.generate().public_key().public_bytes_raw()
    source = ct.Cell(mint, authority, 100, 0, 1, ct.HYBRID)
    dest = ct.Cell(mint, dest_authority, 30, 0, 1, ct.CLASSICAL)
    cells = {source_id:source, dest_id:dest}
    req = ct.Transfer(realm,source_id,dest_id,mint,30,0,1,ct.HYBRID)
    intent = ct.hybrid_intent(req,source)
    enrollment = pq_shield.Enrollment(intent.target,intent.network,intent.role,
        intent.subject,intent.epoch,intent.suite,pq.public_key().public_bytes_raw(),authority)
    msg = pq_shield.signing_bytes(intent)
    kwargs = dict(trusted_realm=realm, classical_signature=ed.sign(msg),
        pq_signature=pq.sign(msg), trusted_enrollment=enrollment)
    update = ct.evaluate(cells,req,**kwargs)
    if update is None:
        raise RuntimeError("hybrid fixture unexpectedly refused")
    after = {source_id:update.source_after, dest_id:update.destination_after}
    replay_rejected = ct.evaluate(after,req,**kwargs) is None
    missing_pq_rejected = ct.evaluate(cells,req,**{**kwargs,"pq_signature":None}) is None
    changed_amount_rejected = ct.evaluate(cells,replace(req,amount=31),**kwargs) is None
    total_before = source.balance + dest.balance
    total_after = update.source_after.balance + update.destination_after.balance
    if not (replay_rejected and missing_pq_rejected and changed_amount_rejected
            and total_before == total_after):
        raise RuntimeError("fixture invariant failed")
    return {
        "schema":"crust/token-disposable-fixture/v1",
        "cell_bytes":len(source.encode()), "mode":"ed25519+ml-dsa-44",
        "source_before":source.balance,"destination_before":dest.balance,
        "amount":req.amount,"source_after":update.source_after.balance,
        "destination_after":update.destination_after.balance,
        "total_before":total_before,"total_after":total_after,
        "replay_rejected":replay_rejected,"missing_pq_rejected":missing_pq_rejected,
        "changed_amount_rejected":changed_amount_rejected,
        "real_token":False,"persistent":False,"broadcast":False
    }


if __name__=="__main__":
    print(json.dumps(demo(),sort_keys=True,indent=2))
