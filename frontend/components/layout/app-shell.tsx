'use client'

import { MotionConfig, motion } from 'motion/react'
import { usePathname } from 'next/navigation'
import { AppHeader } from '@/components/layout/app-header'
import { AppSidebar } from '@/components/layout/app-sidebar'
import { useUIStore } from '@/stores/ui-store'
import { cn } from '@/lib/utils'
import { ApiOfflineBanner } from '@/components/shared/api-offline-banner'

const pageTitles: Record<string, string> = {
  dashboard: 'Tableau de bord', cvs: 'CV', offers: 'Offres', analyses: 'Analyses',
  review: 'Vérification humaine', evaluations: 'Évaluations', settings: 'Paramètres',
}

export default function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname()
  const collapsed = useUIStore((state) => state.sidebarCollapsed)
  const mobileOpen = useUIStore((state) => state.mobileSidebarOpen)
  const setMobileOpen = useUIStore((state) => state.setMobileSidebarOpen)
  const pathParts = pathname.split('/').filter(Boolean)
  const page = pathParts[0] ?? 'dashboard'
  const routeId = pathParts[1]
  const hasNumericId = Boolean(routeId && [...routeId].every((character) => character >= '0' && character <= '9'))
  const isDetailRoute = pathParts.length === 2 && hasNumericId
  const title = pathname === '/cvs/new' ? 'Importer des CV'
    : page === 'cvs' && isDetailRoute ? 'Fiche CV'
    : pathname === '/offers/new' ? 'Nouvelle offre'
    : page === 'offers' && isDetailRoute ? 'Modifier l’offre'
    : pathname === '/analyses/new' ? 'Nouvelle analyse'
    : page === 'analyses' && isDetailRoute ? 'Détail du lot'
    : pageTitles[page] ?? 'Espace de travail'

  return (
    <MotionConfig reducedMotion="user">
      <div className="min-h-screen bg-background">
        {mobileOpen && <button aria-label="Fermer le menu" className="fixed inset-0 z-30 bg-foreground/30 md:hidden" onClick={() => setMobileOpen(false)} />}
        <AppSidebar page={page} collapsed={collapsed} mobileOpen={mobileOpen} onNavigate={() => setMobileOpen(false)} />
        <div className={cn('min-h-screen transition-[padding] duration-200', collapsed ? 'md:pl-[76px]' : 'md:pl-64')}>
          <AppHeader title={title} onOpenMenu={() => setMobileOpen(true)} />
          <ApiOfflineBanner />
          <motion.main key={pathname} className="mx-auto flex w-full max-w-[1600px] flex-col gap-6 px-4 py-6 sm:px-6 lg:px-8" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.18 }}>
            {children}
            <footer className="border-t border-border pt-4 text-xs text-muted-foreground">Les résultats assistent l’analyse et ne constituent pas une décision.</footer>
          </motion.main>
        </div>
      </div>
    </MotionConfig>
  )
}
