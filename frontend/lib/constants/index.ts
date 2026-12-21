export const APP_ROUTES = [
  { label: 'Tableau de bord', href: '/dashboard', group: 'workspace' },
  { label: 'CV', href: '/cvs', group: 'workspace' },
  { label: 'Offres', href: '/offers', group: 'workspace' },
  { label: 'Analyses', href: '/analyses', group: 'workspace' },
  { label: 'Vérification', href: '/review', group: 'quality' },
  { label: 'Évaluations', href: '/evaluations', group: 'quality' },
  { label: 'Paramètres', href: '/settings', group: 'settings' },
] as const

export const ANALYSIS_POLL_INTERVAL = 3_000
export const DEFAULT_PAGE_SIZE = 10
export const MAX_CV_FILE_SIZE = 10 * 1024 * 1024
