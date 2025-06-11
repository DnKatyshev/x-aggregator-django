// vite.config.js
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

export default defineConfig({
  root: path.resolve(__dirname, 'static/flow'),
  base: '/static/flow/dist/',
  publicDir: path.resolve(__dirname, 'static/flow/public'),
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'static/flow/src'),
    }
  },
  build: {
    outDir: path.resolve(__dirname, 'staticfiles/flow/dist'),
    emptyOutDir: true,
    manifest: 'manifest.json', // явно указываем путь к манифесту
    rollupOptions: {
      input: path.resolve(__dirname, 'static/flow/src/main.jsx'),
      output: {
        entryFileNames: 'assets/[name]-[hash].js',
        chunkFileNames: 'assets/[name]-[hash].js',
        assetFileNames: 'assets/[name]-[hash][extname]',
      },
    },
  },
})


