import hashlib
import json
import unittest
from scripts.bounty_prepare import prepare

GOOD = {"id": "CRUST-REPLAY-01", "status": "reviewed", "network": "mainnet-beta",
        "treasury": "CktRuQ2mttgRGkXJtyksdKHjUdc2C4TgDzyB98oEzy8",
        "recipient": "AT48RJadho32TXPKKanNAcUcDtgzqSokeikva1WgQLqp",
        "lamports": 1_000_000_000, "submission_sha256": "a" * 64, "review_commit": "b" * 40}


def run(data):
    raw = json.dumps(data).encode()
    return prepare(raw, hashlib.sha256(raw).hexdigest())


class ReviewTests(unittest.TestCase):
    def test_valid_record_cannot_claim_payment(self):
        r = run(GOOD)
        for key in ("signed", "broadcast", "funding_checked", "duplicate_payout_checked", "reviewer_approval_verified"):
            self.assertIs(r[key], False)

    def test_rejects_amount_type_or_cap(self):
        for amt in (True, 0, -1, 1_000_000_001, 1.0):
            with self.assertRaises(ValueError):
                run(dict(GOOD, lamports=amt))

    def test_rejects_unreviewed_and_wrong_network(self):
        for fields in ({"status": "draft"}, {"network": "devnet"}):
            with self.assertRaises(ValueError):
                run(dict(GOOD, **fields))

    def test_rejects_bad_addresses(self):
        for recipient in ("not-an-address", GOOD["treasury"], "1" * 32):
            with self.assertRaises(ValueError):
                run(dict(GOOD, recipient=recipient))

    def test_digest_and_duplicate_fields(self):
        with self.assertRaises(ValueError):
            prepare(json.dumps(GOOD).encode(), "0" * 64)
        raw = b'{"id":1,"id":2}'
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            prepare(raw, hashlib.sha256(raw).hexdigest())
