'use client'

import { useMissionStore } from '@/stores/mission-store'
import { GlowingCard } from '@/components/shared/GlowingCard'
import { motion } from 'framer-motion'
import { AreaChart, Area, ResponsiveContainer, XAxis, YAxis } from 'recharts'
import { useMemo } from 'react'

export function GpuMonitor() {
  const metrics = useMissionStore((s) => s.metrics)

  const currentGpu = useMemo(() => {
    const points = metrics.gpuUsage
    if (points.length === 0) return 0
    return points[points.length - 1].value
  }, [metrics.gpuUsage])

  const chartData = useMemo(() => {
    return metrics.gpuUsage.map((p) => ({
      time: p.time,
      value: p.value,
    }))
  }, [metrics.gpuUsage])

  return (
    <GlowingCard color="cyan" className="flex flex-col gap-3">
      {/* Header */}
      <div className="flex items-center justify-between">
        <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-cyan-glow/70">
          GPU Utilization
        </span>
        <div className="flex items-center gap-1.5">
          <div className="h-1.5 w-1.5 rounded-full bg-cyan-glow animate-glow-pulse" />
          <span className="font-mono text-[10px] text-muted-foreground">LIVE</span>
        </div>
      </div>

      {/* Large Value */}
      <motion.div
        className="flex items-baseline gap-1"
        key={Math.round(currentGpu)}
        initial={{ opacity: 0.6, scale: 0.97 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.3 }}
      >
        <span className="font-mono text-3xl font-bold text-cyan-glow">
          {currentGpu.toFixed(1)}
        </span>
        <span className="font-mono text-sm text-cyan-glow/60">%</span>
      </motion.div>

      {/* Sparkline Chart */}
      <div className="h-20 w-full">
        {chartData.length > 1 ? (
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData} margin={{ top: 0, right: 0, bottom: 0, left: 0 }}>
              <defs>
                <linearGradient id="gpuGradient" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="oklch(0.75 0.15 195 / 40%)" />
                  <stop offset="100%" stopColor="oklch(0.75 0.15 195 / 0%)" />
                </linearGradient>
              </defs>
              <XAxis dataKey="time" hide />
              <YAxis domain={[0, 100]} hide />
              <Area
                type="monotone"
                dataKey="value"
                stroke="oklch(0.75 0.15 195)"
                strokeWidth={1.5}
                fill="url(#gpuGradient)"
                animationDuration={300}
              />
            </AreaChart>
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
