export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        utility: {
          navy: "#0B2D52",
          royal: "#1E40AF",
          cerulean: "#0284C7",
          teal: "#0D9488",
          amber: "#D97706",
          crimson: "#DC2626",
          surface: "#F1F5F9",
          border: "#CBD5E1",
        },
      },
      fontFamily: {
        sans: ["Inter", "Segoe UI", "Roboto", "Helvetica Neue", "Arial", "sans-serif"],
      },
    },
  },
  plugins: [],
};
