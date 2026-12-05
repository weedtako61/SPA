import { spawn } from "node:child_process";
import { setTimeout as delay } from "node:timers/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";
import process from "node:process";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const origin = "http://127.0.0.1:5173";
const launcher = spawn(process.execPath, ["scripts/dev-stack.mjs"], {
  cwd: root,
  stdio: "inherit",
  env: process.env
});

async function fetchOk(url) {
  const response = await fetch(url, { signal: AbortSignal.timeout(2500) });
  if (!response.ok) {
    throw new Error(`${url} returned HTTP ${response.status}`);
  }
  return response;
}

async function verifyRoutes() {
  const home = await fetchOk(`${origin}/`);
  const homeHtml = await home.text();
  if (!homeHtml.includes('id="root"')) {
    throw new Error("Public client HTML root was not served on port 5173");
  }

  const admin = await fetchOk(`${origin}/admin/`);
  const adminHtml = await admin.text();
  if (!adminHtml.includes('id="app"') || !adminHtml.includes("AQUASPA")) {
    throw new Error("Vue admin HTML was not proxied through /admin/");
  }

  const scriptMatches = [...adminHtml.matchAll(/<script[^>]+src="([^"]+)"[^>]*><\/script>/g)];
  const scriptMatch = scriptMatches.find((match) => /\/src\/main\.ts(?:[?"]|$)/.test(match[1]));
  if (!scriptMatch) {
    throw new Error("Admin HTML did not include the Vue src/main.ts entry module");
  }
  const scriptUrl = new URL(scriptMatch[1], origin);
  if (!scriptUrl.pathname.startsWith("/admin/")) {
    throw new Error(`Admin entry module escaped the /admin/ base path: ${scriptUrl.pathname}`);
  }

  const entry = await fetchOk(scriptUrl);
  const entryCode = await entry.text();
  if (!entryCode.includes("createApp")) {
    throw new Error(
      `Admin entry module did not contain the Vue mount call. URL=${scriptUrl.pathname}; ` +
      `Content-Type=${entry.headers.get("content-type")}; body=${entryCode.slice(0, 240).replace(/\\s+/g, " ")}`
    );
  }

  console.log("Local dev smoke test passed: / and /admin/ both work on port 5173.");
}

try {
  const deadline = Date.now() + 30_000;
  let lastError = null;
  while (Date.now() < deadline) {
    if (launcher.exitCode !== null) {
      throw new Error(`Local dev launcher exited with code ${launcher.exitCode}`);
    }
    try {
      await verifyRoutes();
      process.exitCode = 0;
      break;
    } catch (error) {
      lastError = error;
      await delay(350);
    }
  }
  if (process.exitCode !== 0) {
    throw new Error(`Local dev smoke test timed out: ${lastError?.message ?? "servers did not start"}`);
  }
} finally {
  if (launcher.exitCode === null) {
    launcher.kill("SIGTERM");
    await Promise.race([
      new Promise((resolve) => launcher.once("exit", resolve)),
      delay(2_000)
    ]);
  }
}
