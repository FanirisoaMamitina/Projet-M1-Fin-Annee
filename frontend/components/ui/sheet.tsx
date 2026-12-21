'use client'

import type { ComponentProps } from 'react'
import { cn } from '@/lib/utils'
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog'

const Sheet = Dialog
const SheetTrigger = DialogTrigger
const SheetClose = DialogClose

function SheetContent({ className, side = 'right', ...props }: ComponentProps<typeof DialogContent> & { side?: 'top' | 'right' | 'bottom' | 'left' }) {
  const sideClass = {
    right: 'inset-y-0 right-0 left-auto top-0 h-full w-[min(94vw,36rem)] max-w-none translate-x-0 translate-y-0 rounded-none border-y-0 border-r-0 sm:rounded-l-xl data-open:animate-in data-open:slide-in-from-right data-closed:animate-out data-closed:slide-out-to-right duration-500 ease-[cubic-bezier(0.34,1.56,0.64,1)] motion-reduce:duration-0 motion-reduce:data-open:animate-none motion-reduce:data-closed:animate-none',
    left: 'inset-y-0 left-0 right-auto top-0 h-full w-[min(94vw,36rem)] max-w-none translate-x-0 translate-y-0 rounded-none border-y-0 border-l-0 sm:rounded-r-xl data-open:animate-in data-open:slide-in-from-left data-closed:animate-out data-closed:slide-out-to-left duration-500 ease-[cubic-bezier(0.34,1.56,0.64,1)] motion-reduce:duration-0 motion-reduce:data-open:animate-none motion-reduce:data-closed:animate-none',
    top: 'inset-x-0 top-0 left-0 h-auto max-h-[85vh] w-full max-w-none translate-x-0 translate-y-0 rounded-b-xl rounded-t-none border-x-0 border-t-0 data-open:animate-in data-open:slide-in-from-top data-closed:animate-out data-closed:slide-out-to-top duration-500 ease-[cubic-bezier(0.34,1.56,0.64,1)] motion-reduce:duration-0 motion-reduce:data-open:animate-none motion-reduce:data-closed:animate-none',
    bottom: 'inset-x-0 bottom-0 top-auto left-0 h-auto max-h-[85vh] w-full max-w-none translate-x-0 translate-y-0 rounded-t-xl rounded-b-none border-x-0 border-b-0 data-open:animate-in data-open:slide-in-from-bottom data-closed:animate-out data-closed:slide-out-to-bottom duration-500 ease-[cubic-bezier(0.34,1.56,0.64,1)] motion-reduce:duration-0 motion-reduce:data-open:animate-none motion-reduce:data-closed:animate-none',
  }[side]
  return <DialogContent className={cn('flex flex-col gap-0 p-0', sideClass, className)} {...props} />
}

function SheetHeader({ className, ...props }: ComponentProps<typeof DialogHeader>) {
  return <DialogHeader className={cn('border-b px-6 py-5', className)} {...props} />
}

function SheetFooter({ className, ...props }: ComponentProps<'div'>) {
  return <div className={cn('mt-auto flex flex-col-reverse gap-2 border-t px-6 py-4 sm:flex-row sm:justify-end', className)} {...props} />
}

const SheetTitle = DialogTitle
const SheetDescription = DialogDescription

export { Sheet, SheetTrigger, SheetClose, SheetContent, SheetHeader, SheetFooter, SheetTitle, SheetDescription }
