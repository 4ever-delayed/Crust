import { readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { vaultInstruction, decodeCustomError } from "../../clients/ts/client.ts";

if (process.argv.length !== 3) throw Error("Usage: node --experimental-strip-types peer-replay.ts peer-inputs.json");
const inputBytes=readFileSync(process.argv[2]);
const manifestBytes=readFileSync(new URL("../../manifest.rootbit-abi-1.json", import.meta.url));
const hash=(bytes:Uint8Array)=>createHash("sha256").update(bytes).digest("hex");
const input=JSON.parse(inputBytes.toString("utf8"));
const manifest=JSON.parse(manifestBytes.toString("utf8"));
if (hash(manifestBytes)!==input.manifest || input.cases.length!==32) throw Error("unexpected fixture");
const accounts=Object.fromEntries(input.accounts.map((a:{name:string;key:string})=>[a.name,a.key]));
const results=input.cases.map((c:{amount:string;bump:number;owner:string},index:number)=>{
  const built=vaultInstruction("00".repeat(32),accounts as any,{amount:BigInt(c.amount),bump:c.bump,owner:Buffer.from(c.owner,"hex")});
  const expected=Buffer.alloc(41);
  expected.writeBigUInt64LE(BigInt(c.amount),0);
  expected.writeUInt8(c.bump,8);
  Buffer.from(c.owner,"hex").copy(expected,9);
  const data=Buffer.from(built.data);
  if (!data.equals(expected)) throw Error("wire mismatch "+index);
  const metas=built.accounts.map((m,i)=>({name:manifest.accounts[i].name,key:m.address,signer:m.isSigner,writable:m.isWritable}));
  if(metas.length!==manifest.accounts.length || metas.some((m,i)=>m.name!==input.accounts[i].name||m.key!==input.accounts[i].key||m.signer!==manifest.accounts[i].signer||m.writable!==manifest.accounts[i].writable))throw Error("meta mismatch "+index);
  return {index,wireHex:data.toString("hex"),accounts:metas};
});
const errors=Object.entries(manifest.errors).map(([name,code])=>{if(decodeCustomError(Number(code))!==name)throw Error("error mismatch");return {name,code};});
console.log(JSON.stringify({profile:"rootbit-abi-1",schema:"crust/peer-encoding-receipt/v1",crustRevision:"59d7e23ff6a6531e5564eb65a6ed68963682684c",peerRevision:"689eaa5754409e560cdfce53517d835b8b3c326a",manifest:hash(manifestBytes),inputDigest:hash(inputBytes),clientDigest:hash(readFileSync(new URL("../../clients/ts/client.ts", import.meta.url))),clientLanguage:"TypeScript",nodeVersion:process.version,scope:"encoding only; synthetic inputs; no signing, RPC or runtime execution",count:results.length,mismatches:0,errors,results},null,2));
