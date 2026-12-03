import { readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const distUrl = new URL("../dist/", import.meta.url);
const indexPath = fileURLToPath(new URL("index.html", distUrl));
const index = await readFile(indexPath, "utf8");
const canonicalMatch = index.match(/<link rel="canonical" href="([^"]+)"/i);
const canonicalOrigin = canonicalMatch
  ? new URL(canonicalMatch[1]).origin
  : "http://localhost:5173";
const publicUrl = (process.env.VITE_PUBLIC_WEB_URL ?? canonicalOrigin).replace(/\/$/, "");

for (const filename of ["robots.txt", "sitemap.xml"]) {
  const path = fileURLToPath(new URL(filename, distUrl));
  const template = await readFile(path, "utf8");
  await writeFile(path, template.replaceAll("__PUBLIC_WEB_URL__", publicUrl), "utf8");
}

const updatedIndex = index.replace(
  /(<link rel="canonical" href=")[^"]+(")/i,
  `$1${publicUrl}/$2`
);
await writeFile(indexPath, updatedIndex, "utf8");
process.stdout.write(`SEO origins configured for ${publicUrl}.\n`);
