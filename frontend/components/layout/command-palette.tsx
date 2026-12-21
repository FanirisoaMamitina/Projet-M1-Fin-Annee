'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { FileText, LayoutDashboard, BriefcaseBusiness, BarChart3, ShieldCheck, Settings2, Search } from 'lucide-react'
import { useCVs } from '@/features/cvs/hooks/use-cvs'
import { Button } from '@/components/ui/button'
import { CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from '@/components/ui/command'

const pages = [
  { label: 'Tableau de bord', href: '/dashboard', icon: LayoutDashboard },
  { label: 'CV', href: '/cvs', icon: FileText },
  { label: 'Offres', href: '/offers', icon: BriefcaseBusiness },
  { label: 'Analyses', href: '/analyses', icon: BarChart3 },
  { label: 'Vérification', href: '/review', icon: ShieldCheck },
  { label: 'Paramètres', href: '/settings', icon: Settings2 },
]

export function CommandPalette() {
  const [open, setOpen] = useState(false)
  const router = useRouter()
  const cvs = useCVs()

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setOpen((value) => !value)
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [])

  const navigate = (href: string) => {
    setOpen(false)
    router.push(href)
  }

  return (
    <>
      <Button type="button" variant="outline" size="sm" className="h-9 w-9 px-0 sm:w-auto sm:justify-start sm:gap-2 sm:px-3" aria-label="Rechercher pages et CV" onClick={() => setOpen(true)}><Search /><span className="hidden text-muted-foreground sm:inline">Rechercher</span><kbd className="ml-4 hidden rounded border border-border px-1.5 py-0.5 text-[11px] text-muted-foreground lg:inline">⌘ K</kbd></Button>
      <CommandDialog open={open} onOpenChange={setOpen}>
        <CommandInput placeholder="Rechercher une page ou un CV…" />
        <CommandList>
          <CommandEmpty>{cvs.isError ? 'Connexion à l’API impossible.' : 'Aucun résultat.'}</CommandEmpty>
          <CommandGroup heading="Pages">
            {pages.map(({ label, href, icon: Icon }) => <CommandItem key={href} value={label} onSelect={() => navigate(href)}><Icon className="size-4 text-muted-foreground"/>{label}</CommandItem>)}
          </CommandGroup>
          {cvs.data?.length ? <CommandGroup heading="CV">
            {cvs.data.map((cv) => <CommandItem key={cv.id} value={`${cv.candidate_name} ${cv.filename}`} onSelect={() => navigate(`/cvs/${cv.id}`)}><FileText className="size-4 text-muted-foreground"/><span>{cv.candidate_name}</span><span className="ml-auto truncate text-xs text-muted-foreground">{cv.filename}</span></CommandItem>)}
          </CommandGroup> : null}
        </CommandList>
      </CommandDialog>
    </>
  )
}