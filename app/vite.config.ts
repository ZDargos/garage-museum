import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'

export default defineConfig({
  // relative, so the build works under any GitHub Pages path
  base: './',
  build: { assetsInlineLimit: 0, chunkSizeWarningLimit: 1200 },
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      manifest: {
        name: 'The Garage',
        short_name: 'Garage',
        description: 'A personal automotive museum',
        display: 'standalone',
        orientation: 'any', // the app turns itself, and vertical photos need an upright screen
        background_color: '#0b0c0d',
        theme_color: '#0b0c0d',
        icons: [
          { src: 'icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: 'icon-512.png', sizes: '512x512', type: 'image/png' },
        ],
      },
      workbox: {
        // app shell and garages; vehicles go to their own cache (src/offline.ts)
        globPatterns: ['**/*.{js,css,html,woff2,png}', '{showroom,night,warehouse,track,sky,games}/*'],
        globIgnores: ['**/*-ext-*.woff2', '**/*cyrillic*', '**/*greek*', '**/*vietnamese*'],
        maximumFileSizeToCacheInBytes: 12 * 1024 * 1024,
        runtimeCaching: [
          {
            urlPattern: /\/assets\/[^/]+\.(?:glb|webp)$/,
            handler: 'CacheFirst',
            options: { cacheName: 'vehicles', matchOptions: { ignoreVary: true }, cacheableResponse: { statuses: [200] } },
          },
        ],
      },
    }),
  ],
})
