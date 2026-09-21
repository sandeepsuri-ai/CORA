import { StrictMode, Suspense } from 'react'
import { createRoot } from 'react-dom/client'
import { CurrentRoute } from './Routes.tsx'
import './index.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Suspense fallback={<div role="status">Loading CORA</div>}>
      <CurrentRoute />
    </Suspense>
  </StrictMode>,
)
