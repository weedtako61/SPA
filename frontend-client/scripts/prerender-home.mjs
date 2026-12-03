import { createServer } from "vite";
import { readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const configFile = fileURLToPath(new URL("../vite.config.ts", import.meta.url));
const vite = await createServer({
  configFile,
  appType: "custom",
  server: {
    middlewareMode: true
  },
  logLevel: "error"
});

try {
  const serverModule = await vite.ssrLoadModule("/src/entry-server.tsx");
  if (typeof serverModule.renderHome !== "function") {
    throw new Error("SSR-модуль не экспортирует renderHome()");
  }

  const rendered = serverModule.renderHome();
  if (
    typeof rendered.html !== "string" ||
    typeof rendered.head !== "string" ||
    rendered.html.length === 0
  ) {
    throw new Error("SSR-модуль вернул пустую разметку главной страницы");
  }

  const indexPath = fileURLToPath(new URL("../dist/index.html", import.meta.url));
  const indexHtml = await readFile(indexPath, "utf8");
  const rootMarker = '<div id="root"></div>';
  if (!indexHtml.includes(rootMarker)) {
    throw new Error("Не найден пустой корневой элемент для prerender");
  }

  const cleanHtml = indexHtml
    .replace(/<title>[\\s\\S]*?<\\/title>/i, "")
    .replace(/<link rel="canonical" href="[^"]*"\\s*\\/?>/i, "");
  const prerendered = cleanHtml
    .replace("</head>", `${rendered.head}\n  </head>`)
    .replace(
      rootMarker,
      `<div id="root" data-prerendered="true">${rendered.html}</div>`
    );

  await writeFile(indexPath, prerendered, "utf8");
  process.stdout.write("AQUASPA homepage prerendered successfully.\n");
} finally {
  await vite.close();
}
