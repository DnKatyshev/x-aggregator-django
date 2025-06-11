// tailwind.config.cjs
module.exports = {
  darkMode: 'class',
  content: [
    './index.html',
    './static/flow/src/**/*.{js,ts,jsx,tsx}',  
    './components/**/*.{js,ts,jsx,tsx}',        
    './components/ui/**/*.{js,ts,jsx,tsx}',     
  ],
  theme: {
    extend: {},
  },
  plugins: [],
};
