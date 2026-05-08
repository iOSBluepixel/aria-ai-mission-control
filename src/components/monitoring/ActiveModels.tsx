'use client'

import { useMissionStore } from '@/stores/mission-store'
import { GlowingCard, CyberBadge } from '@/components/shared/GlowingCard'
import { motion } from 'framer-motion'
import { HardDrive, MemoryStick } from 'lucide-react'
import { useMemo } from 'react'

interface ModelEntry {
  name: string
  size: string
  status: 'loaded' | 'loading' | 'unloading'
  memoryEstimate: string
  memoryPercent: number
}

// Derive active models from agents in the store
function useActiveModels(): ModelEntry[] {
  const agents = useMissionStore((s) => s.agents)

  return useMemo(() => {
    const modelMap = new Map<string, { count: number; statuses: Set<string> }>()

    for (const agent of agents) {
      const existing = modelMap.get(agent.model)
      if (existing) {
        existing.count++
        existing.statuses.add(agent.status)
      } else {
        modelMap.set(agent.model, {
          count: 1,
          statuses: new Set([agent.status]),
        })
      }
    }

    const entries: ModelEntry[] = []
    let idx = 0
    const sizeMap: Record<string, string> = {
      'Qwen2.5 7B': '7B',
      'Phi-3 Mini': '3.8B',
      'DeepSeek Coder 6.7B': '6.7B',
      'Gemma 2B': '2B',
      'Llava 7B': '7B',
    }
    const memMap: Record<string, { estimate: string; percent: number }> = {
      'Qwen2.5 7B': { estimate: '4.2 GB', percent: 26 },
      'Phi-3 Mini': { estimate: '2.3 GB', percent: 14 },
      'DeepSeek Coder 6.7B': { estimate: '4.0 GB', percent: 25 },
      'Gemma 2B': { estimate: '1.4 GB', percent: 9 },
      'Llava 7B': { estimate: '4.5 GB', percent: 28 },
    }

    for (const [model, info] of modelMap) {
      const isActive = info.statuses.has('thinking') || info.statuses.has('working')
      const isIdle = info.statuses.has('idle') && !isActive
      const mem = memMap[model] ?? { estimate: '3.0 GB', percent: 19 }

      entries.push({
        name: model,
        size: sizeMap[model] ?? '?',
        status: isActive ? 'loaded' : isIdle ? 'loaded' : 'loaded',
        memoryEstimate: mem.estimate,
        memoryPercent: mem.percent,
      })
      idx++
    }

    return entries
  }, [agents])
}

function statusColor(status: ModelEntry['status']): 'cyan' | 'amber' | 'rose' {
  switch (status) {
    case 'loaded':
      return 'cyan'
    case 'loading':
      return 'amber'
    case 'unloading':
      return 'rose'
  }
}

function statusLabel(status: ModelEntry['status']): string {
  switch (status) {
    case 'loaded':
      return 'LOADED'
    case 'loading':
      return 'LOADING'
    case 'unloading':
      return 'UNLOADING'
  }
}

export function ActiveModels() {
  const models = useActiveModels()

  return (
    <GlowingCard color="rose" className="flex flex-col gap-3">
      {/* Header */}
      <div className="flex items-center justify-between">
        <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-rose-glow/70">
          Active Models
        </span>
        <span className="font-mono text-[10px] text-rose-glow/40">
          {models.length} loaded
        </span>
      </div>

      {/* Model List */}
      <div className="flex flex-col gap-2 max-h-64 overflow-y-auto custom-scrollbar">
        {models.map((model, i) => (
          <motion.div
            key={model.name}
            initial={{ opacity: 0, x: -8 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.3, delay: i * 0.05 }}
            className="flex flex-col gap-2 rounded-md border border-rose-glow/10 bg-rose-glow/[0.03] px-3 py-2.5"
          >
            {/* Top row: name + status */}
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <HardDrive className="h-3 w-3 text-rose-glow/50" />
                <span className="font-mono text-xs font-semibold text-foreground/90">
                  {model.name}
                </span>
              </div>
              <CyberBadge
                label={statusLabel(model.status)}
                color={statusColor(model.status)}
                variant="solid"
              />
            </div>

            {/* Bottom row: memory bar */}
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-1">
                <MemoryStick className="h-2.5 w-2.5 text-rose-glow/40" />
                <span className="font-mono text-[10px] text-muted-foreground">
                  {model.memoryEstimate}
                </span>
              </div>
              <div className="h-1 flex-1 overflow-hidden rounded-full bg-rose-glow/10">
                <motion.div
                  className="h-full rounded-full bg-rose-glow/60"
                  initial={{ width: 0 }}
                  animate={{ width: `${model.memoryPercent}%` }}
                  transition={{ duration: 0.6, ease: 'easeOut', delay: i * 0.05 }}
                />
              </div>
              <span className="font-mono text-[10px] text-rose-glow/40">
                {model.size}
              </span>
            </div>
          </motion.div>
        ))}

        {models.length === 0 && (
          <div className="flex items-center justify-center py-6">
            <span className="font-mono text-xs text-muted-foreground/50">No models loaded</span>
          </div>
        )}
      </div>
    </GlowingCard>
  )
}
