import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App'
import { reloadOnce } from './lib/reloadOnce'

// A page file from an older build is gone after a deploy: load the new build instead of failing
window.addEventListener('vite:preloadError', event => {
  if (reloadOnce()) event.preventDefault()
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
