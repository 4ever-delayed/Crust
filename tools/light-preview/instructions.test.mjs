import test from 'node:test';
import assert from 'node:assert/strict';
import { buildInstructions } from './instructions.mjs';
const k=n=>'1'.repeat(31)+n;
const fixture={network:'devnet',decimals:6,authority:k(2),feePayer:k(3),
  mintAddress:k(4),stateTree:k(5),stateQueue:k(6),rentExemptLamports:1000,
  maxSupplyBaseUnits:'500',recipients:[{owner:k(7),amountBaseUnits:'123'}]};
test('official SDK encodes mint, pool and airdrop instructions without a signer', async () => {
  const e=await buildInstructions(fixture);
  assert.equal(e.mintInstructions.length, 4);
  assert.ok(e.mintInstructions.some(i=>i.accounts.some(a=>a.publicKey===k(4)&&a.signer)));
  assert.equal(e.batches.length, 1);
  assert.equal(e.batches[0].totalBaseUnits, '123');
  assert.ok(Buffer.from(e.batches[0].instructions[0].dataBase64,'base64').length > 0);
  assert.equal(e.signed,false);
  assert.equal(e.broadcast,false);
  assert.equal(e.networkVerified,false);
  assert.equal(e.transactionBuilt,false);
});
test('rejects a mismatched network label or missing parameters', async () => {
  await assert.rejects(buildInstructions({...fixture,network:'mainnet'}), /devnet/);
  await assert.rejects(buildInstructions({...fixture,rentExemptLamports:0}), /rent quote/);
  await assert.rejects(buildInstructions({...fixture,mintAddress:fixture.authority}), /distinct/);
});
