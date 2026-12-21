'use client'

import { useEffect, useState } from 'react'
import { useTheme } from 'next-themes'
import Link from 'next/link'
import { Menu, Moon, Sun, ChevronRight } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { CommandPalette } from '@/components/layout/command-palette'

type AppHeaderProps = { title: string; onOpenMenu: () => void }

export function AppHeader({ title, onOpenMenu }: AppHeaderProps) {
  const { theme, setTheme } = useTheme()
  const [mounted, setMounted] = useState(false)
  useEffect(() => setMounted(true), [])

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-border/80 bg-background/85 px-4 backdrop-blur-xl sm:px-6 lg:px-8">
      <Button type="button" variant="ghost" size="icon" className="md:hidden" aria-label="Ouvrir la navigation" onClick={onOpenMenu}><Menu /></Button>
      <nav aria-label="Fil d’Ariane" className="flex min-w-0 flex-1 items-center gap-2 text-sm">
        <Link href="/dashboard" className="hidden shrink-0 text-muted-foreground transition-colors hover:text-foreground sm:inline">Espace de travail</Link><ChevronRight aria-hidden="true" className="hidden size-4 shrink-0 text-muted-foreground sm:inline"/><h1 aria-current="page" className="truncate font-medium text-foreground">{title}</h1>
      </nav>
      <div className="flex items-center gap-2 sm:gap-3">
        <CommandPalette />
        <Button type="button" variant="ghost" size="icon" aria-label="Changer le thème" title="Changer le thème" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}>
          {mounted && theme === 'dark' ? <Sun /> : <Moon />}
        </Button>
      </div>
    </header>
  )
}