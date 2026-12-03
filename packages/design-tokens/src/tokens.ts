/** Language-neutral AQUASPA design tokens for application styling. */
export const designTokens = {
  color: {
    base: "#0E1012",
    surface: "#16191D",
    elevated: "#1E2228",
    accent: "#C8A97E",
    text: "#F4EFE6",
    muted: "#9CA3AF",
    border: "rgba(200,169,126,0.18)"
  },
  font: {
    display: "Cormorant Garamond",
    interface: "Inter"
  },
  radius: {
    button: "3px",
    card: "8px"
  },
  motion: {
    duration: "350ms",
    easing: "cubic-bezier(0.22,1,0.36,1)"
  }
} as const;
