import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import PublicPreview from './PublicPreview.tsx'
import './index.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <PublicPreview />
  </StrictMode>,
)
