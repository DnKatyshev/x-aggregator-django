import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'
import tailwind from '@tailwindcss/vite'

export default defineConfig({
  root: path.resolve(__dirname, 'static/flow'),

  base: '/static/flow/dist/',

  publicDir: path.resolve(__dirname, 'static/flow/public'),

  plugins: [react(), tailwind(),],

  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'static/flow/src'),
    }
  },
  css: {
    postcss: path.resolve(__dirname, 'postcss.config.cjs'),
  },
  build: {
    manifest: 'manifest.json',
    outDir: path.resolve(__dirname, 'static/flow/dist'),
    emptyOutDir: true,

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
