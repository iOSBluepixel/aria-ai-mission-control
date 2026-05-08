'use client'

import { cn } from '@/lib/utils'
import { motion } from 'framer-motion'
import type { ReactNode } from 'react'

interface GlowingCardProps {
  children: ReactNode
  color?: 'cyan' | 'emerald' | 'amber' | 'rose' | 'violet'
  className?: string
  glow?: boolean
  pulse?: boolean
  onClick?: () => void
}

const colorMap = {
  cyan: {
    border: 'border-cyan-glow/30',
    glow: 'glow-border-cyan',
    bg: 'bg-cyan-glow/5',
    text: 'text-cyan-glow',
  },
  emerald: {
    border: 'border-emerald-glow/30',
    glow: 'glow-border-emerald',
    bg: 'bg-emerald-glow/5',
    text: 'text-emerald-glow',
  },
  amber: {
    border: 'border-amber-glow/30',
    glow: 'glow-border-amber',
    bg: 'bg-amber-glow/5',
    text: 'text-amber-glow',
  },
  rose: {
    border: 'border-rose-glow/30',
    glow: 'glow-border-rose',
    bg: 'bg-rose-glow/5',
    text: 'text-rose-glow',
  },
  violet: {
    border: 'border-violet-glow/30',
    glow: 'glow-border-violet',
    bg: 'bg-violet-glow/5',
    text: 'text-violet-glow',
  },
}

export function GlowingCard({
  children,
  color = 'cyan',
  className,
  glow = true,
  pulse = false,
  onClick,
}: GlowingCardProps) {
  const colors = colorMap[color]

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: 'easeOut' }}
      className={cn(
        'relative rounded-lg border bg-panel p-4 backdrop-blur-sm transition-all duration-300',
        colors.border,
        glow && colors.glow,
        pulse && 'animate-glow-pulse',
        onClick && 'cursor-pointer hover:bg-panel-hover',
        className
      )}
      onClick={onClick}
    >
      {children}
    </motion.div>
  )
}

interface PulseIndicatorProps {
  color?: 'cyan' | 'emerald' | 'amber' | 'rose' | 'violet'
  size?: 'sm' | 'md' | 'lg'
  active?: boolean
}

export function PulseIndicator({ color = 'cyan', size = 'sm', active = true }: PulseIndicatorProps) {
  const sizeClasses = { sm: 'w-2 h-2', md: 'w-3 h-3', lg: 'w-4 h-4' }
  const bgClasses = {
    cyan: 'bg-cyan-glow',
    emerald: 'bg-emerald-glow',
    amber: 'bg-amber-glow',
    rose: 'bg-rose-glow',
    violet: 'bg-violet-glow',
  }

  if (!active) {
    return <div className={cn(sizeClasses[size], 'rounded-full bg-muted-foreground/30')} />
  }

  return (
    <div className="relative">
      <div className={cn(sizeClasses[size], 'rounded-full', bgClasses[color])} />
      <div
        className={cn(
          sizeClasses[size],
          'absolute inset-0 rounded-full animate-ripple',
          bgClasses[color]
        )}
      />
    </div>
  )
}

interface TypingTextProps {
  text: string
  speed?: number
  className?: string
  onComplete?: () => void
}

export function TypingText({ text, speed = 30, className, onComplete }: TypingTextProps) {
  return (
    <span className={cn('font-mono', className)}>
      {text}
      <span className="animate-typing-cursor text-cyan-glow">▌</span>
    </span>
  )
}

interface CyberBadgeProps {
  label: string
  color?: 'cyan' | 'emerald' | 'amber' | 'rose' | 'violet'
  variant?: 'solid' | 'outline'
  className?: string
}

export function CyberBadge({ label, color = 'cyan', variant = 'outline', className }: CyberBadgeProps) {
  const colorClasses = {
    cyan: { solid: 'bg-cyan-glow/20 text-cyan-glow', outline: 'border-cyan-glow/50 text-cyan-glow' },
    emerald: { solid: 'bg-emerald-glow/20 text-emerald-glow', outline: 'border-emerald-glow/50 text-emerald-glow' },
    amber: { solid: 'bg-amber-glow/20 text-amber-glow', outline: 'border-amber-glow/50 text-amber-glow' },
    rose: { solid: 'bg-rose-glow/20 text-rose-glow', outline: 'border-rose-glow/50 text-rose-glow' },
    violet: { solid: 'bg-violet-glow/20 text-violet-glow', outline: 'border-violet-glow/50 text-violet-glow' },
  }

  return (
    <span
      className={cn(
        'inline-flex items-center rounded px-2 py-0.5 text-[10px] font-mono font-bold uppercase tracking-wider',
        variant === 'outline' && 'border',
        colorClasses[color][variant],
        className
      )}
    >
      {label}
    </span>
  )
}

interface StatusDotProps {
  status: 'online' | 'offline' | 'busy' | 'idle'
}

export function StatusDot({ status }: StatusDotProps) {
  const colorClasses = {
    online: 'bg-emerald-glow',
    offline: 'bg-muted-foreground/50',
    busy: 'bg-amber-glow',
    idle: 'bg-cyan-glow/50',
  }

  return (
    <div className="relative flex items-center justify-center">
      <div className={cn('w-2 h-2 rounded-full', colorClasses[status])} />
      {status === 'online' && (
        <div className={cn('absolute w-2 h-2 rounded-full animate-ripple bg-emerald-glow')} />
      )}
    </div>
  )
}
