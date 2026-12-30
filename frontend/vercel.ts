import type { VercelConfig } from '@vercel/config/v1'

const backend = new URL(process.env.BACKEND_ORIGIN ?? '')
if (backend.protocol !== 'https:' || backend.href !== backend.origin + '/' ||
    ['localhost', '127.0.0.1', '[::1]'].includes(backend.hostname)) {
  throw new Error('BACKEND_ORIGIN debe ser el origen público HTTPS de FastAPI, sin ruta')
}

export const config: VercelConfig = {
  framework: 'vite',
  buildCommand: 'npm run build',
  outputDirectory: 'dist',
  rewrites: [
    { source: '/api/:path*', destination: backend.origin + '/api/:path*' },
    { source: '/(.*)', destination: '/index.html' },
  ],
  headers: ['/', '/index.html', '/sw.js', '/manifest.webmanifest'].map(source => ({
    source,
    headers: [{ key: 'Cache-Control', value: 'no-cache' }],
  })),
}
