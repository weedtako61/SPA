import type { Config } from "tailwindcss";
// @ts-ignore CommonJS preset is shared with the React client.
import sharedPreset from "../../packages/design-tokens/tailwind-preset.cjs";
export default {
  content: ["./index.html", "./src/**/*.{vue,ts}"],
  presets: [sharedPreset],
  theme: { extend: {} },
  plugins: []
} satisfies Config;
