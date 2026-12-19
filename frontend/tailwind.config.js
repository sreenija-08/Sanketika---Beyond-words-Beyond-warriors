const ROYAL = {
  50: '#F8F2FF',
  100: '#F0E4FF',
  200: '#E4CCFF',
  300: '#E0AAFF',
  400: '#C77DFF',
  500: '#9D4EDD',
  600: '#7B2CBF',
  700: '#5A189A',
  800: '#3C096C',
  900: '#240046',
  950: '#17002E'
};

/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        // 2026-12-17 dashboard redesign: the authenticated app follows the landing page's royal-purple identity
        // (landing/auth palette in src/index.css: #17002e #240046 #3C096C #9D4EDD #C77DFF #E0AAFF #D8B4E2).
        // teal/sky/cyan were only used inside the authenticated modules (never on the landing/login/register/reset pages),
        // so they are remapped here to this purple scale; emerald/green/amber/rose stay as status colours.
        royal: ROYAL,
        teal: ROYAL,
        sky: ROYAL,
        cyan: ROYAL,
        sanketika: {
          50: '#F0FDFA',
          100: '#CCFBF1',
          200: '#99F6E4',
          300: '#5EEAD4',
          400: '#2DD4BF',
          500: '#0D9488', // Brand Teal
          600: '#0F766E',
          700: '#115E59',
          800: '#134E4A',
          900: '#042F2E',
        },
        sanketikaBlue: {
          50: '#F0F9FF',
          100: '#E0F2FE',
          200: '#BAE6FD',
          300: '#7DD3FC',
          400: '#38BDF8',
          500: '#0284C7', // Brand Sky Blue
          600: '#0369A1',
          700: '#075985',
          800: '#0C4A6E',
          900: '#082F49',
        },
        highContrast: {
          bg: '#000000',
          card: '#121212',
          border: '#FACC15',
          text: '#FFFFFF',
          yellow: '#FACC15',
          cyan: '#00FFFF',
          green: '#39FF14'
        }
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      }
    },
  },
  plugins: [],
}
