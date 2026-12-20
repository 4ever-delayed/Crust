import { PublicKey } from '@solana/web3.js';
import { TOKEN_PROGRAM_ID } from '@solana/spl-token';
import { CompressedTokenProgram, deriveTokenPoolInfo } from '@lightprotocol/compressed-token';
import { TreeType, bn } from '@lightprotocol/stateless.js';
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { plan } from './plan.mjs';

const pk = text => {
  const key = new PublicKey(text);
  if (key.equals(PublicKey.default)) throw new Error('Zero key is not allowed');
  return key;
};
const serialize = ix => ({ programId: ix.programId.toBase58(),
  dataBase64: Buffer.from(ix.data).toString('base64'),
  accounts: ix.keys.map(k => ({ publicKey: k.pubkey.toBase58(),
    signer: k.isSigner, writable: k.isWritable })) });

export async function buildInstructions(input) {
  const p = plan(input);
  const feePayer = pk(input.feePayer), mint = pk(input.mintAddress), authority = pk(input.authority);
  if (mint.equals(feePayer) || mint.equals(authority)) throw Error('Mint address must be distinct');
  if (!Number.isSafeInteger(input.rentExemptLamports) || input.rentExemptLamports <= 0)
    throw Error('Supply a positive, reviewed devnet mint rent quote in lamports');
  const tree = pk(input.stateTree), queue = pk(input.stateQueue);
  const outputStateTreeInfo = { tree, queue, treeType: TreeType.StateV2, nextTreeInfo: null };
  const tokenPoolInfo = deriveTokenPoolInfo(mint, TOKEN_PROGRAM_ID, 0);
  const creation = await CompressedTokenProgram.createMint({
    feePayer, mint, authority, freezeAuthority: null, decimals: p.mint.decimals,
    rentExemptBalance: input.rentExemptLamports, tokenProgramId: TOKEN_PROGRAM_ID,
  });
  const register = await CompressedTokenProgram.createTokenPool({feePayer, mint, tokenProgramId: TOKEN_PROGRAM_ID});
  const batches = [];
  for (const batch of p.batches) {
    const ix = await CompressedTokenProgram.mintTo({ feePayer, mint, authority,
      toPubkey: batch.recipients.map(x => pk(x.owner)),
      amount: batch.recipients.map(x => bn(x.amountBaseUnits, 10)),
      outputStateTreeInfo, tokenPoolInfo });
    batches.push({index: batch.index, totalBaseUnits: batch.totalBaseUnits,
      recipients: batch.recipients, instructions: [serialize(ix)]});
  }
  const {planSha256, ...planned} = p;
  return { ...planned, recipientPlanSha256: planSha256, schema: 'crust/light-instruction-preview/v1', status: 'unsigned-instructions',
    mintAddress: mint.toBase58(), stateTree: tree.toBase58(), stateQueue: queue.toBase58(),
    mintInstructions: [...creation, register].map(serialize), batches,
    networkVerified: false, transactionBuilt: false, signed: false, broadcast: false };
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  try {
    if (process.argv.length !== 3) throw Error('Usage: node instructions.mjs <devnet-plan.json>');
    console.log(JSON.stringify(await buildInstructions(JSON.parse(readFileSync(process.argv[2], 'utf8'))), null, 2));
  } catch (e) {
    console.error(e.message);
    process.exitCode = 2;
  }
}
