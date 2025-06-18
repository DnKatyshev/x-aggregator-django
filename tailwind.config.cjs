// tailwind.config.cjs
module.exports = {
  experimental: {
    // disable the new optimizer that removes default
    // property-support layers when they seem “unused”
    optimizeUniversalDefaults: false,
  },
  darkMode: 'class',
  content: [
    './templates/**/*.html', // Django templates
    './static/flow/src/**/*.{js,ts,jsx,tsx}', // Frontend source files
    './static/flow/public/**/*.html',   
    './static/flow/dist/**/*.html',  
  ],
  theme: {
    extend: {},
  },
  plugins: [],
};
