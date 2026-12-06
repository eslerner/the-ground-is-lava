/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'

function rawTarGzPlugin(): Plugin {
  return {
    name: 'raw-tar-gz',
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const urlPath = req.url?.split('?')[0] ?? ''
        if (urlPath.endsWith('.tar.gz')) {
          res.setHeader('Content-Encoding', 'identity')
          if (!res.getHeader('Content-Type')) {
            res.setHeader('Content-Type', 'application/gzip')
          }
          const origWriteHead = res.writeHead.bind(res)
          res.writeHead = ((statusCode: number, ...args: unknown[]) => {
            if (res.getHeader('Content-Encoding') === 'gzip') {
              res.setHeader('Content-Encoding', 'identity')
            }
            if (!res.getHeader('Content-Type')) {
              res.setHeader('Content-Type', 'application/gzip')
            }
            return (origWriteHead as (...a: unknown[]) => typeof res)(statusCode, ...args)
          }) as typeof res.writeHead
        }
        next()
      })
    },
  }
}

export default defineConfig({
  plugins: [react(), rawTarGzPlugin()],
  base: '/',
  server: {
    host: true, // Exposes the server to your local network
  },
  test: {
    // Component and hook tests; plain .test.ts files run under node --test.
    environment: 'jsdom',
    include: ['src/**/*.test.tsx'],
  },
})
