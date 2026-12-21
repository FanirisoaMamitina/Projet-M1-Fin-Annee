'use client'

import { useEffect } from 'react'
import { motion, useMotionValue, useSpring, useTransform } from 'motion/react'

export function AnimatedCount({ value }: { value: number | undefined }) {
  const count = useMotionValue(value ?? 0)
  const spring = useSpring(count, { stiffness: 100, damping: 24, mass: 0.7 })
  const label = useTransform(spring, (current) => Math.round(current).toLocaleString('fr-FR'))

  useEffect(() => {
    count.set(value ?? 0)
  }, [count, value])

  if (value === undefined) return <span>—</span>
  return <motion.span>{label}</motion.span>
}
