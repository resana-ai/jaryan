// Puts the extension into dist/, ready to load or to zip. JARYAN_WEB_URL says which Jaryan it opens.
import { cp, mkdir, rm, writeFile } from "node:fs/promises";

const here = new URL("./", import.meta.url);
const web = new URL(process.env.JARYAN_WEB_URL ?? "https://jaryan.resana.ai");
if (web.protocol !== "https:" && web.hostname !== "localhost") throw new Error("JARYAN_WEB_URL must use https");
await rm(new URL("dist/", here), { recursive: true, force: true });
await mkdir(new URL("dist/", here));
await cp(new URL("src/", here), new URL("dist/", here), { recursive: true });
await cp(new URL("../../brand/jaryan-icon-512.png", here), new URL("dist/icon.png", here));
await writeFile(new URL("dist/config.js", here), `export const WEB = ${JSON.stringify(web.origin)};\n`);
console.log(`dist/ opens ${web.origin}`);
