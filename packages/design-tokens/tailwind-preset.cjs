/** Shared AQUASPA visual system consumed by both Tailwind applications. */
module.exports = {
  theme: {
    extend: {
      colors: {
        aqua: {
          base: "#0E1012",
          surface: "#16191D",
          elevated: "#1E2228",
          gold: "#C8A97E",
          ivory: "#F4EFE6",
          muted: "#9CA3AF",
          border: "rgba(200,169,126,0.18)"
        }
      },
      fontFamily: {
        display: ["Cormorant Garamond", "Georgia", "serif"],
        sans: ["Inter", "Arial", "sans-serif"]
      },
      borderRadius: {
        card: "8px",
        control: "3px"
      },
      transitionTimingFunction: {
        luxury: "cubic-bezier(0.22,1,0.36,1)"
      },
      transitionDuration: {
        luxury: "350ms"
      },
      boxShadow: {
        "gold-focus": "0 0 0 3px rgba(200,169,126,0.32)"
      },
      letterSpacing: {
        editorial: "0.12em"
      }
    }
  }
};
