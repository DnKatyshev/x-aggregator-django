// tailwind.config.cjs
module.exports = {
  darkMode: 'class',
  content: [
    './templates/**/*.html', // Django templates
    './static/flow/src/**/*.{js,ts,jsx,tsx}', // Frontend source files
  ],
  theme: {
    extend: {},
  },
  plugins: [],
};
