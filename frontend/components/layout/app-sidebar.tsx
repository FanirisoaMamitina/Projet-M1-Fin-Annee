'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { motion, useReducedMotion } from 'motion/react'
import { ChevronLeft } from 'lucide-react'
import { nav, evalNav, settingsNav } from '@/components/layout/navigation'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { useUIStore } from '@/stores/ui-store'

type AppSidebarProps = { page: string; collapsed: boolean; mobileOpen: boolean; onNavigate: () => void }

export function AppSidebar({ page, collapsed, mobileOpen, onNavigate }: AppSidebarProps) {
  const pathname = usePathname()
  const reduceMotion = useReducedMotion()
  const toggleSidebar = useUIStore((state) => state.toggleSidebar)
  const linkClass = (active: boolean) => cn('relative isolate flex min-h-10 items-center gap-3 rounded-lg px-3 text-sm text-sidebar-foreground transition-colors hover:bg-sidebar-accent hover:text-sidebar-accent-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sidebar-ring', active && 'font-medium text-sidebar-accent-foreground', collapsed && 'justify-center px-2')
  const activeIndicator = <motion.span layoutId="app-sidebar-active-indicator" aria-hidden="true" transition={reduceMotion ? { duration: 0 } : { type: 'spring', stiffness: 420, damping: 34 }} className="absolute inset-0 z-0 rounded-lg bg-sidebar-accent"/>

  return (
    <aside className={cn('fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-sidebar-border bg-sidebar px-3 py-4 transition-transform duration-200 md:translate-x-0', collapsed && 'md:w-[76px]', mobileOpen ? 'translate-x-0' : '-translate-x-full')}>
      <div className="mb-7 flex h-10 items-center gap-3 px-2">
        <Link href="/dashboard" onClick={onNavigate} className="flex min-w-0 flex-1 items-center gap-2.5" aria-label="CvScan, tableau de bord">
          <span className="grid size-8 shrink-0 grid-cols-2 place-content-center gap-1 rounded-lg bg-primary p-2"><i className="size-1.5 rounded-sm bg-primary-foreground"/><i className="size-1.5 rounded-sm bg-primary-foreground/70"/><i className="size-1.5 rounded-sm bg-primary-foreground/80"/><i className="size-1.5 rounded-sm bg-primary-foreground"/></span>
          {!collapsed && <span className="truncate text-base font-semibold tracking-tight">Cv<span className="text-primary">Scan</span></span>}
        </Link>
        <Button type="button" variant="ghost" size="icon-sm" className="hidden shrink-0 text-muted-foreground md:inline-flex" aria-label={collapsed ? 'Développer la barre latérale' : 'Réduire la barre latérale'} onClick={toggleSidebar}><ChevronLeft className={cn('transition-transform', collapsed && 'rotate-180')} /></Button>
      </div>

      <nav aria-label="Navigation principale" className="flex flex-1 flex-col gap-6 overflow-y-auto">
        <div className="flex flex-col gap-1">
          {!collapsed && <p className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Espace de travail</p>}
          {nav.map(({ href, label, icon: Icon }) => <Link key={href} href={href} aria-current={page === href.slice(1) ? 'page' : undefined} title={collapsed ? label : undefined} className={linkClass(page === href.slice(1))} onClick={onNavigate}>{page === href.slice(1) && activeIndicator}<Icon className="relative z-10 size-4 shrink-0"/><span className={cn('relative z-10 truncate', collapsed && 'sr-only')}>{label}</span></Link>)}
        </div>
        <div className="flex flex-col gap-1">
          {!collapsed && <p className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Qualité</p>}
          {evalNav.map(({ href, label, icon: Icon }) => <Link key={href} href={href} aria-current={pathname === href ? 'page' : undefined} title={collapsed ? label : undefined} className={linkClass(pathname === href)} onClick={onNavigate}>{pathname === href && activeIndicator}<Icon className="relative z-10 size-4 shrink-0"/><span className={cn('relative z-10 truncate', collapsed && 'sr-only')}>{label}</span></Link>)}
        </div>
        <div className="flex flex-col gap-1">
          {!collapsed && <p className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">Configuration</p>}
          {[settingsNav].map(({ href, label, icon: Icon }) => <Link key={href} href={href} aria-current={pathname === href ? 'page' : undefined} title={collapsed ? label : undefined} className={linkClass(pathname === href)} onClick={onNavigate}>{pathname === href && activeIndicator}<Icon className="relative z-10 size-4 shrink-0"/><span className={cn('relative z-10 truncate', collapsed && 'sr-only')}>{label}</span></Link>)}
        </div>
      </nav>
    </aside>
  )
}