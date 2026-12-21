'use client'

import { create } from 'zustand'

type UIStore = {
  sidebarCollapsed: boolean
  mobileSidebarOpen: boolean
  setSidebarCollapsed: (value: boolean) => void
  toggleSidebar: () => void
  setMobileSidebarOpen: (value: boolean) => void
}

export const useUIStore = create<UIStore>((set) => ({
  sidebarCollapsed: false,
  mobileSidebarOpen: false,
  setSidebarCollapsed: (sidebarCollapsed) => set({ sidebarCollapsed }),
  toggleSidebar: () => set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),
  setMobileSidebarOpen: (mobileSidebarOpen) => set({ mobileSidebarOpen }),
}))
