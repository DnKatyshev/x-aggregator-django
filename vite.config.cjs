// vite.config.js
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'
import fs from 'fs'

export default defineConfig({
  plugins: [
    react(),
    {
      name: 'copy-manifest',
      closeBundle() {
        // Базовая папка сборки
        const buildDir    = path.resolve(__dirname, 'static/flow/dist')
        const manifestSrc = path.join(buildDir, '.vite/manifest.json')
        const manifestDst = path.join(buildDir, 'manifest.json')

        if (fs.existsSync(manifestSrc)) {
          fs.copyFileSync(manifestSrc, manifestDst)
          console.log('✅ Copied manifest.json to static/flow/dist/manifest.json')
        } else {
          console.warn('⚠️  No manifest found at', manifestSrc)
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
    emptyOutDir: true,
    manifest: true,
    rollupOptions: {
      input: path.resolve(__dirname, 'static/flow/src/main.jsx'),
      output: {
        entryFileNames: 'assets/[name]-[hash].js',
        chunkFileNames: 'assets/[name]-[hash].js',
        assetFileNames: 'assets/[name]-[hash][extname]',
      }
    },
  },
})
