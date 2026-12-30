#!/usr/bin/env node
/**
 * Read a Terms Court view from Studionet or Studio Next.
 * Usage: node scripts/genlayer_read.mjs <studionet|studio-next> <address> <function> [json-args]
 */
import { createClient } from "../web/node_modules/genlayer-js/dist/index.js";
import { studionet } from "../web/node_modules/genlayer-js/dist/chains/index.js";

const [network, address, functionName, rawArgs] = process.argv.slice(2);
if (!network || !address || !functionName) {
  console.error("usage: genlayer_read.mjs <studionet|studio-next> <address> <function> [json-args]");
  process.exit(2);
}

const args = rawArgs ? JSON.parse(rawArgs) : [];
const chain =
  network === "studio-next"
    ? {
        ...studionet,
        id: 61997,
        name: "Studio Next",
        rpcUrls: { default: { http: ["https://studio-next.genlayer.com/api"] } },
      }
    : studionet;

const endpoint =
  network === "studio-next" ? "https://studio-next.genlayer.com/api" : "https://studio.genlayer.com/api";

const client = createClient({ chain, endpoint });
const result = await client.readContract({
  address,
  functionName,
  args,
});
process.stdout.write(JSON.stringify({ ok: true, network, address, functionName, result }));
