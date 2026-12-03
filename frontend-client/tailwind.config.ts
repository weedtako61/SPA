import type { Config } from "tailwindcss";
import designPreset from "@aquaspa/design-tokens/tailwind-preset.cjs";

export default {
  presets: [designPreset],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {}
  },
  plugins: []
} satisfies Config;
