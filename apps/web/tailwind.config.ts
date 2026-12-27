import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          // Exact official DineOS logo palette (orange-forward bright mode)
          navy: "#0C1118",          // Deep ink from "Dine"
          muted: "#52525B",         // Neutral secondary text
          blue: "#F05400",          // Primary action: Exact logo orange
          "blue-hover": "#D14800",  // Primary hover: Deeper logo orange
          teal: "#F05400",          // Secondary accent: Exact logo orange
          gold: "#F57C00",          // Highlight: Logo steam orange-amber
          surface: "#FFF8F3",       // Warm subtle logo-orange tinted surface
          "surface-tint": "#FFEEE3",// Active highlight surface
          border: "#F1E3D8",        // Warm refined border
          success: "#16A34A",
          warning: "#D97706",
          error: "#DC2626",
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "system-ui", "-apple-system", "sans-serif"],
      },
      borderRadius: {
        none: "0px",
        sm: "0px",
        DEFAULT: "0px",
        md: "0px",
        lg: "0px",
        xl: "0px",
        "2xl": "0px",
        "3xl": "0px",
      },
    },
  },
  plugins: [],
};

export default config;
