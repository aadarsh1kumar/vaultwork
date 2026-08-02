import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#0C1220",
        surface: "#131B2E",
        "surface-raised": "#1A2338",
        border: "#253253",
        "text-primary": "#EDF1F9",
        "text-muted": "#8D96AC",
        verify: {
          DEFAULT: "#2BB673",
          dim: "#1D7A4E",
        },
        milestone: {
          DEFAULT: "#D9A441",
          dim: "#9C7530",
        },
        alert: {
          DEFAULT: "#E2664B",
          dim: "#A6472F",
        },
      },
      fontFamily: {
        display: ["Fraunces", "Georgia", "serif"],
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["IBM Plex Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      borderRadius: {
        sm: "6px",
        DEFAULT: "10px",
        lg: "14px",
      },
    },
  },
  plugins: [],
};

export default config;
