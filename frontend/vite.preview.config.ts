import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'

function previewIndex(): Plugin {
  return {
    name: 'cora-preview-index',
    generateBundle: {
      order: 'post',
      handler(_options, bundle) {
        const html = bundle['launch.html']
        if (html?.type !== 'asset' || bundle['index.html']) {
          this.error('Expected launch.html to be the standalone preview entry.')
        }

        // Vite names the generated HTML after its source entry.
        this.emitFile({ type: 'asset', fileName: 'index.html', source: html.source })
        delete bundle['launch.html']
      },
    },
  }
}

export default defineConfig({
  appType: 'mpa',
  base: './',
  publicDir: false,
  plugins: [react(), previewIndex()],
  build: {
    outDir: 'dist-preview',
    rolldownOptions: {
      input: fileURLToPath(new URL('./launch.html', import.meta.url)),
    },
  },
})
