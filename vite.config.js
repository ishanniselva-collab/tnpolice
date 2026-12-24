import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Two ways to run the front end locally, both against uvicorn on port 8000:
//  * npm run dev - the client calls http://127.0.0.1:8000 directly, which the
//    backend's CORS list already allows. Nothing to configure.
//  * VITE_API_BASE= npm run dev - same-origin mode: calls go to /api on 5173
//    and the proxy below forwards them to the backend, the way production
//    behaves when FastAPI serves the build itself.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000' }
    }
  }
})
