/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        ink: '#201d1b',
        maroon: '#762735',
        paper: '#fbfaf7',
        gold: '#d2b16d',
      },
      fontFamily: {
        display: ['"Playfair Display"', 'Georgia', 'serif'],
        sans: ['Lato', 'Arial', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
