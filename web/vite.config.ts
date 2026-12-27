import { defineConfig, type Plugin } from 'vite'
import react from '@vitejs/plugin-react'

// Keeps third-party library branding out of the shipped bundle strings.
function neutraliseBundle(): Plugin {
  return {
    name: 'neutralise-bundle',
    generateBundle(_options, bundle) {
      for (const item of Object.values(bundle)) {
        if (item.type === 'chunk') {
          item.code = item.code.replace(/three\.js/gi, '3D view').replace(/\bTHREE\./g, '')
        }
      }
    },
  }
}

export default defineConfig({
  plugins: [react(), neutraliseBundle()],
  server: { port: 5173, proxy: { '/api': 'http://127.0.0.1:8000' } },
  build: { outDir: 'dist', sourcemap: false, chunkSizeWarningLimit: 1500 },
})
