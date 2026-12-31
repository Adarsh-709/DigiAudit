/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#fafbfd",
        surface: "#ffffff",
        "sand-mist": "#f5f2ec",
        "sky-soft": "#eef4fa",
        obsidian: "#111315",
        "obsidian-hover": "#22262b",
        "ink-primary": "#111315",
        "ink-secondary": "#3f4650",
        "ink-muted": "#525b66",
        hot: "#047857",
        "hot-bg": "#ecfdf5",
        warm: "#b45309",
        "warm-bg": "#fffbeb",
        info: "#0369a1",
        "info-bg": "#f0f9ff",
        error: "#b91c1c",
        "error-bg": "#fef2f2",
      },
      fontFamily: {
        display: ['"Plus Jakarta Sans"', '"Inter"', "system-ui", "sans-serif"],
        "serif-accent": ['"Instrument Serif"', "Georgia", "serif"],
        sans: ['"Inter"', "system-ui", "-apple-system", "sans-serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
    },
  },
  plugins: [],
};
