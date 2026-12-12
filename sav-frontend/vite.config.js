import { copyFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { build } from 'esbuild'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const raiz = dirname(fileURLToPath(import.meta.url))

async function gerarBookmarklet() {
  await build({
    entryPoints: [resolve(raiz, 'bookmarklet/preencher-sdp.js')],
    bundle: true,
    minify: true,
    format: 'iife',
    globalName: 'SaguSdp',
    outfile: resolve(raiz, 'public/preencher-sdp.min.js'),
    target: ['es2018'],
    legalComments: 'none',
  })
  copyFileSync(
    resolve(raiz, 'bookmarklet/fixtures/nova-sv-ficticia.html'),
    resolve(raiz, 'public/nova-sv-ficticia.html'),
  )
  copyFileSync(
    resolve(raiz, 'bookmarklet/fixtures/sv-gerada-ficticia.html'),
    resolve(raiz, 'public/sv-gerada-ficticia.html'),
  )
}

function pluginBookmarklet() {
  return {
    name: 'sdp-bookmarklet',
    buildStart: gerarBookmarklet,
    configureServer() {
      gerarBookmarklet()
    },
  }
}

export default defineConfig({
  plugins: [react(), pluginBookmarklet()],
  server: {
    proxy: {
      '/api': { target: 'http://localhost:8000', changeOrigin: true },
    },
  },
})
