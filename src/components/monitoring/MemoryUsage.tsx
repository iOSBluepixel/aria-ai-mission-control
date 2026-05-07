'use client'

import { useMissionStore } from '@/stores/mission-store'
import { GlowingCard } from '@/components/shared/GlowingCard'
import { motion } from 'framer-motion'
import { useMemo } from 'react'

const TOTAL_RAM_GB = 16
const RADIUS = 54
const STROKE_WIDTH = 8
const CIRCUMFERENCE = 2 * Math.PI * RADIUS

export function MemoryUsage() {
  const metrics = useMissionStore((s) => s.metrics)

  const ramPercent = metrics.ramUsage
  const usedGB = (ramPercent / 100) * TOTAL_RAM_GB

  const strokeDashoffset = useMemo(() => {
    return CIRCUMFERENCE - (ramPercent / 100) * CIRCUMFERENCE
  }, [ramPercent])

  return (
    <GlowingCard color="amber" className="flex flex-col gap-3">
      {/* Header */}
      <div className="flex items-center justify-between">
        <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-amber-glow/70">
          Memory
        </span>
        <div className="flex items-center gap-1.5">
          <div className="h-1.5 w-1.5 rounded-full bg-amber-glow animate-glow-pulse" />
          <span className="font-mono text-[10px] text-muted-foreground">LIVE</span>
        </div>
      </div>

      {/* Circular Gauge */}
      <div className="flex items-center justify-center py-2">
        <div className="relative">
          <svg
            width={(RADIUS + STROKE_WIDTH) * 2}
            height={(RADIUS + STROKE_WIDTH) * 2}
            className="-rotate-90"
          >
            {/* Background track */}
            <circle
              cx={RADIUS + STROKE_WIDTH}
              cy={RADIUS + STROKE_WIDTH}
              r={RADIUS}
              fill="none"
              stroke="oklch(0.2 0.03 260)"
              strokeWidth={STROKE_WIDTH}
            />
            {/* Progress arc */}
            <motion.circle
              cx={RADIUS + STROKE_WIDTH}
              cy={RADIUS + STROKE_WIDTH}
              r={RADIUS}
              fill="none"
              stroke="oklch(0.78 0.15 80)"
              strokeWidth={STROKE_WIDTH}
              strokeLinecap="round"
              strokeDasharray={CIRCUMFERENCE}
              initial={{ strokeDashoffset: CIRCUMFERENCE }}
              animate={{ strokeDashoffset }}
              transition={{ duration: 0.8, ease: 'easeOut' }}
              style={{
                filter: 'drop-shadow(0 0 6px oklch(0.78 0.15 80 / 40%))',
              }}
            />
          </svg>
          {/* Center text */}
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <motion.span
              className="font-mono text-2xl font-bold text-amber-glow"
              key={Math.round(ramPercent)}
              initial={{ opacity: 0.6, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.3 }}
            >
              {ramPercent.toFixed(0)}%
            </motion.span>
            <span className="font-mono text-[10px] text-amber-glow/50">
              {usedGB.toFixed(1)} / {TOTAL_RAM_GB} GB
            </span>
          </div>
        </div>
      </div>
    </GlowingCard>
  )
}
