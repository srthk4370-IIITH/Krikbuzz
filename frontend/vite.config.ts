import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'

// The browser only ever talks to Vite. Vite passes /api and /ws on to the backend, so in
// development everything has one address, as it will online behind Cloudflare
const backend = process.env.BACKEND_URL ?? 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    // Makes the website an app you can install, and writes its service worker, sw.js: a small
    // program that keeps our files on the phone, so the website opens without a network. PRD 19.12.
    // It isn't there with "npm run dev". Try it with:  npm run build && npm run preview
    VitePWA({
      registerType: 'autoUpdate', // after a deploy, the next visit gets the new files
      injectRegister: 'script-defer',
      manifest: {
        name: 'Krikbuzz Live',
        short_name: 'Krikbuzz',
        description: 'Live cricket from the gully league',
        start_url: '/match/demo',
        display: 'standalone',
        background_color: '#050706',
        theme_color: '#050706',
        icons: [
          { src: '/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: '/icon-512.png', sizes: '512x512', type: 'image/png' },
          { src: '/icon-mask.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
      workbox: {
        importScripts: ['/push.js'], // the wicket alerts
        globPatterns: ['**/*.{js,css,html,svg,png,woff2}'],
        navigateFallback: '/index.html',
        // Never an answer of the server: an old score must not look like a live one. The last
        // scorecard is kept by lib/lastScorecard.ts, together with its time
        navigateFallbackDenylist: [/^\/(api|ws|internal)/],
      },
    }),
  ],
  server: {
    proxy: {
      '/api': backend,
      '/ws': { target: backend.replace('http', 'ws'), ws: true },
    },
  },
})
