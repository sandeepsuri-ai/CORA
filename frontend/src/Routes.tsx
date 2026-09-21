import { lazy } from 'react'

export const AppRoute = lazy(() => import('./App.tsx'))
export const CommercialHomeRoute = lazy(() => import('./CommercialHome.tsx'))
export const JudgeDemoRoute = lazy(() => import('./JudgeDemo.tsx'))

export function CurrentRoute() {
  if (window.location.pathname === '/demo') return <JudgeDemoRoute />
  if (window.location.pathname === '/') return <CommercialHomeRoute />
  return <AppRoute />
}
