import { BarChart3, BriefcaseBusiness, FileText, LayoutDashboard, Settings2, ShieldCheck } from 'lucide-react'

export const nav = [
  { href: '/dashboard', label: 'Tableau de bord', icon: LayoutDashboard },
  { href: '/cvs', label: 'CV', icon: FileText },
  { href: '/offers', label: 'Offres', icon: BriefcaseBusiness },
  { href: '/analyses', label: 'Analyses', icon: BarChart3 },
] as const

export const evalNav = [
  { href: '/review', label: 'Vérification', icon: ShieldCheck },
] as const

export const settingsNav = { href: '/settings', label: 'Paramètres', icon: Settings2 } as const