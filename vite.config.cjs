// vite.config.js
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'
import fs from 'fs'
import { fileURLToPath } from 'url'

export default defineConfig({
  plugins: [
    react(),
    {
      name: 'copy-manifest',
      closeBundle() {
        const manifestPath = path.resolve(__dirname, 'dist/.vite/manifest.json')
        const targetPath = path.resolve(__dirname, 'dist/manifest.json')

        if (fs.existsSync(manifestPath)) {
          fs.copyFileSync(manifestPath, targetPath)
          console.log('✅ Copied manifest.json to dist/manifest.json')
        } else {
          console.warn('⚠️  No manifest found at', manifestPath)
        }
      },
    },
  ],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'static/flow/src'),
    },
  },
  base: '/static/flow/dist/',
  build: {
    outDir: 'static/flow/dist',
    manifest: true,
    rollupOptions: {
      input: path.resolve(__dirname, 'static/flow/src/main.jsx'),
    },
  },
})