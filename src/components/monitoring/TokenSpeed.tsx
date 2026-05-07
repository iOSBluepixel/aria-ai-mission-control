'use client'

import { useMissionStore } from '@/stores/mission-store'
import { GlowingCard } from '@/components/shared/GlowingCard'
import { motion } from 'framer-motion'
import { LineChart, Line, ResponsiveContainer, XAxis, YAxis } from 'recharts'
import { useMemo } from 'react'

export function TokenSpeed() {
  const metrics = useMissionStore((s) => s.metrics)

  const currentSpeed = useMemo(() => {
    const points = metrics.tokenSpeed
    if (points.length === 0) return 0
    return points[points.length - 1].value
  }, [metrics.tokenSpeed])

  const chartData = useMemo(() => {
    return metrics.tokenSpeed.map((p) => ({
      time: p.time,
      value: p.value,
    }))
  }, [metrics.tokenSpeed])

  return (
    <GlowingCard color="emerald" className="flex flex-col gap-3">
      {/* Header */}
      <div className="flex items-center justify-between">
        <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-emerald-glow/70">
          Token Throughput
        </span>
        <div className="flex items-center gap-1.5">
          <div className="h-1.5 w-1.5 rounded-full bg-emerald-glow animate-glow-pulse" />
          <span className="font-mono text-[10px] text-muted-foreground">LIVE</span>
        </div>
      </div>

      {/* Large Value */}
      <motion.div
        className="flex items-baseline gap-1"
        key={Math.round(currentSpeed)}
        initial={{ opacity: 0.6, scale: 0.97 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.3 }}
      >
        <span className="font-mono text-3xl font-bold text-emerald-glow">
          {currentSpeed.toFixed(1)}
        </span>
        <span className="font-mono text-sm text-emerald-glow/60">tok/s</span>
      </motion.div>

      {/* Sparkline Chart */}
      <div className="h-20 w-full">
        {chartData.length > 1 ? (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData} margin={{ top: 0, right: 0, bottom: 0, left: 0 }}>
              <XAxis dataKey="time" hide />
              <YAxis hide />
              <Line
                type="monotone"
                dataKey="value"
                stroke="oklch(0.7 0.18 155)"
                strokeWidth={1.5}
                dot={false}
                animationDuration={300}
              />
            </LineChart>
          </ResponsiveContainer>
        ) : (
          <div className="flex h-full items-center justify-center">
            <span className="font-mono text-xs text-muted-foreground/50">Collecting data...</span>
          </div>
        )}
      </div>
    </GlowingCard>
  )
}
