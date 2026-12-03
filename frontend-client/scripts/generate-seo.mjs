import { readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const distUrl = new URL("../dist/", import.meta.url);
const publicUrl = (process.env.VITE_PUBLIC_WEB_URL ?? "http://localhost:5173").replace(/\/$/, "");

for (const filename of ["robots.txt", "sitemap.xml"]) {
  const path = fileURLToPath(new URL(filename, distUrl));
  const template = await readFile(path, "utf8");
  await writeFile(path, template.replaceAll("__PUBLIC_WEB_URL__", publicUrl), "utf8");
}

const indexPath = fileURLToPath(new URL("index.html", distUrl));
const index = await readFile(indexPath, "utf8");
const canonicalOrigin = index.replace(
  /(<link rel="canonical" href=")[^"]+(")/,
  `$1${publicUrl}/$2`
);
await writeFile(indexPath, canonicalOrigin, "utf8");
process.stdout.write(`SEO origins configured for ${publicUrl}.\n`);
