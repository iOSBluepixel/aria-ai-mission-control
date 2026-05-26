'use client'

import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { cn } from '@/lib/utils'
import { getGlowColor } from '@/lib/colors'
import { GlowingCard, PulseIndicator, CyberBadge } from '@/components/shared/GlowingCard'
import { useMissionStore, type Agent, type AgentStatus } from '@/stores/mission-store'
import { Clock, Cpu, Hash } from 'lucide-react'

// Map agent status to its glow color
const statusColorMap: Record<AgentStatus, 'cyan' | 'emerald' | 'amber' | 'rose' | 'violet'> = {
  idle: 'cyan',
  thinking: 'amber',
  working: 'emerald',
  complete: 'emerald',
  error: 'rose',
}

const statusLabelMap: Record<AgentStatus, string> = {
  idle: 'IDLE',
  thinking: 'THINKING',
  working: 'WORKING',
  complete: 'COMPLETE',
  error: 'ERROR',
}

// Map glow color names to CSS color values for SVG / inline styles
const colorHexMap: Record<string, string> = {
  cyan: 'oklch(0.75 0.15 195)',
  emerald: 'oklch(0.7 0.18 155)',
  amber: 'oklch(0.78 0.15 80)',
  rose: 'oklch(0.7 0.2 20)',
  violet: 'oklch(0.7 0.2 300)',
}

type GlowColor = 'cyan' | 'emerald' | 'amber' | 'rose' | 'violet'

function toGlowColor(color: string): GlowColor {
  return ['cyan', 'emerald', 'amber', 'rose', 'violet'].includes(color)
    ? color as GlowColor
    : 'cyan'
}

interface AgentCardProps {
  agent: Agent
  index?: number
}

function formatElapsedTime(startTime: number | null): string {
  if (!startTime) return '--:--'
  const diff = Math.floor((Date.now() - startTime) / 1000)
  const mins = Math.floor(diff / 60)
  const secs = diff % 60
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`
}

function formatTokens(tokens: number): string {
  if (tokens >= 1_000_000) return `${(tokens / 1_000_000).toFixed(1)}M`
  if (tokens >= 1_000) return `${(tokens / 1_000).toFixed(1)}K`
  return tokens.toString()
}

export function AgentCard({ agent, index = 0 }: AgentCardProps) {
  const statusColor = statusColorMap[agent.status]
  const agentColor = toGlowColor(agent.color)
  const isPulsing = agent.status === 'thinking' || agent.status === 'working'

  // Re-render every second to update elapsed time
  const [, setTick] = useState(0)
  useEffect(() => {
    if (agent.startTime == null) return
    const id = setInterval(() => setTick((t) => t + 1), 1000)
    return () => clearInterval(id)
  }, [agent.startTime])

  return (
    <motion.div
      initial={{ opacity: 0, y: 20, scale: 0.95 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{
        duration: 0.5,
        delay: index * 0.1,
        ease: [0.25, 0.46, 0.45, 0.94],
      }}
      whileHover={{ scale: 1.02 }}
      className="h-full"
    >
      <GlowingCard
        color={statusColor}
        glow
        pulse={isPulsing}
        className={cn(
          'h-full transition-shadow duration-300 hover:shadow-[0_0_30px_var(--hover-glow)]',
          'flex flex-col gap-3'
        )}
      >
        {/* Header: Icon + Name + Role Badge + Status */}
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-3 min-w-0">
            <motion.span
              className="text-2xl shrink-0"
              animate={isPulsing ? { scale: [1, 1.15, 1] } : {}}
              transition={{ repeat: Infinity, duration: 1.5, ease: 'easeInOut' }}
            >
              {agent.icon}
            </motion.span>
            <div className="min-w-0">
              <h3
                className={cn(
                  'text-lg font-bold font-mono tracking-wider truncate',
                  getGlowColor(agentColor).text
                )}
                style={{ color: colorHexMap[agentColor] }}
              >
                {agent.name}
              </h3>
              <CyberBadge label={agent.role} color={agentColor} variant="outline" />
            </div>
          </div>

          {/* Status indicator */}
          <div className="flex items-center gap-2 shrink-0">
            <span
              className={cn(
                'text-[10px] font-mono font-bold tracking-wider uppercase',
                getGlowColor(statusColor).text
              )}
              style={{ color: colorHexMap[statusColor] }}
            >
              {statusLabelMap[agent.status]}
            </span>
            <PulseIndicator color={statusColor} size="sm" active={agent.status !== 'idle'} />
          </div>
        </div>

        {/* Task description */}
        <p className="text-sm text-muted-foreground font-mono truncate" title={agent.task}>
          {agent.task}
        </p>

        {/* Progress bar */}
        <div className="space-y-1">
          <div className="flex items-center justify-between">
            <span className="text-[10px] font-mono text-muted-foreground tracking-wider uppercase">
              Progress
            </span>
            <span
              className={cn('text-xs font-mono font-bold', getGlowColor(agent.color).text)}
              style={{ color: colorHexMap[agent.color] }}
            >
              {agent.progress}%
            </span>
          </div>
          <div className="h-1.5 w-full rounded-full bg-panel-border overflow-hidden">
            <motion.div
              className="h-full rounded-full"
              style={{ backgroundColor: colorHexMap[agent.color] }}
              initial={{ width: 0 }}
              animate={{ width: `${agent.progress}%` }}
              transition={{ duration: 0.8, ease: 'easeOut' }}
            />
          </div>
        </div>

        {/* Last output */}
        <div className="bg-background/50 rounded px-2 py-1.5 border border-panel-border/50">
          <p className="text-[11px] font-mono text-muted-foreground truncate" title={agent.lastOutput}>
            <span className="text-foreground/40 mr-1">&gt;</span>
            {agent.lastOutput}
          </p>
        </div>

        {/* Footer metadata */}
        <div className="flex items-center gap-3 text-[10px] font-mono text-muted-foreground mt-auto">
          <div className="flex items-center gap-1" title="Model">
            <Cpu className="w-3 h-3" />
            <span>{agent.model}</span>
          </div>
          <div className="flex items-center gap-1" title="Tokens used">
            <Hash className="w-3 h-3" />
            <span>{formatTokens(agent.tokensUsed)}</span>
          </div>
          <div className="flex items-center gap-1 ml-auto" title="Elapsed time">
            <Clock className="w-3 h-3" />
            <span>{formatElapsedTime(agent.startTime)}</span>
          </div>
        </div>
      </GlowingCard>
    </motion.div>
  )
}
