'use client'

import { useMissionStore } from '@/stores/mission-store'
import { GlowingCard } from '@/components/shared/GlowingCard'
import { motion } from 'framer-motion'
import { Cpu, Hash, Clock, Layers, Activity, Server } from 'lucide-react'
import { useMemo } from 'react'

function formatUptime(seconds: number): string {
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = Math.floor(seconds % 60)
  if (h > 0) return `${h}h ${m}m`
  if (m > 0) return `${m}m ${s}s`
  return `${s}s`
}

function formatNumber(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`
  return n.toString()
}

interface MiniStatProps {
  icon: React.ReactNode
  label: string
  value: string
  subValue?: string
  bar?: number // 0-100 for progress bar
  barColor?: string
}

function MiniStat({ icon, label, value, subValue, bar, barColor }: MiniStatProps) {
  return (
    <div className="flex flex-col gap-1.5 rounded-md border border-violet-glow/10 bg-violet-glow/[0.03] px-3 py-2.5">
      <div className="flex items-center gap-2">
        <span className="text-violet-glow/60">{icon}</span>
        <span className="font-mono text-[9px] font-semibold uppercase tracking-wider text-muted-foreground">
          {label}
        </span>
      </div>
      <motion.div
        className="flex items-baseline gap-1"
        key={value}
        initial={{ opacity: 0.5, y: 2 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.25 }}
      >
        <span className="font-mono text-lg font-bold text-violet-glow">{value}</span>
        {subValue && (
          <span className="font-mono text-[10px] text-violet-glow/50">{subValue}</span>
        )}
      </motion.div>
      {bar !== undefined && (
        <div className="h-1 w-full overflow-hidden rounded-full bg-violet-glow/10">
          <motion.div
            className="h-full rounded-full"
            style={{
              backgroundColor: barColor ?? 'oklch(0.7 0.2 300)',
            }}
            initial={{ width: 0 }}
            animate={{ width: `${Math.min(bar, 100)}%` }}
            transition={{ duration: 0.5, ease: 'easeOut' }}
          />
        </div>
      )}
    </div>
  )
}

export function SystemHealth() {
  const metrics = useMissionStore((s) => s.metrics)
  const elapsedTime = useMissionStore((s) => s.elapsedTime)
  const agents = useMissionStore((s) => s.agents)

  const activeAgents = useMemo(() => {
    return agents.filter((a) => a.status === 'thinking' || a.status === 'working').length
  }, [agents])

  return (
    <GlowingCard color="violet" className="flex flex-col gap-3">
      {/* Header */}
      <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-violet-glow/70">
        System Health
      </span>

      {/* Stats Grid */}
      <div className="grid grid-cols-2 gap-2">
        <MiniStat
          icon={<Server className="h-3 w-3" />}
          label="Active Models"
          value={metrics.activeModels.toString()}
        />
        <MiniStat
          icon={<Hash className="h-3 w-3" />}
          label="Total Tokens"
          value={formatNumber(metrics.totalTokens)}
        />
        <MiniStat
          icon={<Layers className="h-3 w-3" />}
          label="Inference Queue"
          value={metrics.inferenceQueue.toString()}
        />
        <MiniStat
          icon={<Cpu className="h-3 w-3" />}
          label="CPU Usage"
          value={`${metrics.cpuUsage.toFixed(0)}%`}
          bar={metrics.cpuUsage}
          barColor="oklch(0.7 0.2 300 / 80%)"
        />
        <MiniStat
          icon={<Clock className="h-3 w-3" />}
          label="Uptime"
          value={formatUptime(elapsedTime)}
        />
        <MiniStat
          icon={<Activity className="h-3 w-3" />}
          label="Agent Load"
          value={`${activeAgents}/${agents.length}`}
          subValue="active"
        />
      </div>
    </GlowingCard>
  )
}
