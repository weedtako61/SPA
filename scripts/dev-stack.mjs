import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import path from "node:path";
import process from "node:process";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const viteBin = path.join(root, "node_modules", "vite", "bin", "vite.js");

const apps = [
  { name: "AQUASPA admin", cwd: path.join(root, "frontend-admin"), port: 5174 },
  { name: "AQUASPA client", cwd: path.join(root, "frontend-client"), port: 5173 }
];

const children = [];
let stopping = false;

function stop(signal = "SIGTERM") {
  if (stopping) return;
  stopping = true;
  for (const child of children) {
    if (!child.killed) child.kill(signal);
  }
}

for (const app of apps) {
  const child = spawn(process.execPath, [viteBin, "--host", "127.0.0.1"], {
    cwd: app.cwd,
    stdio: "inherit",
    env: process.env
  });
  children.push(child);
  child.on("error", (error) => {
    console.error(`[${app.name}] failed to start: ${error.message}`);
    stop();
    process.exitCode = 1;
  });
  child.on("exit", (code) => {
    if (!stopping && code !== 0) {
      console.error(`[${app.name}] exited with code ${code}`);
      stop();
      process.exitCode = code ?? 1;
    }
  });
  console.log(`Starting ${app.name} on port ${app.port}...`);
}

console.log("Open the admin at http://localhost:5173/admin/");

process.on("SIGINT", () => {
  stop();
  process.exit(0);
});
process.on("SIGTERM", () => {
  stop();
  process.exit(0);
});
