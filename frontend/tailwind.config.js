/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // rldeck design tokens
        bg:      "#0b0f1a",
        surface: "#161b22",
        border:  "#30363d",
        muted:   "#8b949e",
        accent:  "#10b981",    // emerald-500
        danger:  "#da3633",
        warn:    "#d29922",
      },
      fontFamily: {
        mono: ["Fira Code", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};
