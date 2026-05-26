'use client'

import { useMissionStore, type ActivityItem } from '@/stores/mission-store'
import { GlowingCard, PulseIndicator, CyberBadge } from '@/components/shared/GlowingCard'
import { motion, AnimatePresence } from 'framer-motion'
import { cn } from '@/lib/utils'
import { getGlowColor } from '@/lib/colors'
import {
  Brain,
  Zap,
  MessageSquare,
  CheckCircle2,
  AlertTriangle,
  Bot,
  ArrowRight,
} from 'lucide-react'
import { useEffect, useRef } from 'react'

const typeConfig: Record<ActivityItem['type'], { icon: React.ReactNode; color: 'cyan' | 'emerald' | 'amber' | 'rose' | 'violet'; label: string }> = {
  thought: { icon: <Brain className="w-3.5 h-3.5" />, color: 'violet', label: 'THOUGHT' },
  action: { icon: <Zap className="w-3.5 h-3.5" />, color: 'amber', label: 'ACTION' },
  communication: { icon: <MessageSquare className="w-3.5 h-3.5" />, color: 'cyan', label: 'COMM' },
  result: { icon: <CheckCircle2 className="w-3.5 h-3.5" />, color: 'emerald', label: 'RESULT' },
  system: { icon: <AlertTriangle className="w-3.5 h-3.5" />, color: 'rose', label: 'SYSTEM' },
}

export function ActivityFeed() {
  const { activities } = useMissionStore()
  const scrollRef = useRef<HTMLDivElement>(null)

  return (
    <GlowingCard color="cyan" className="h-full flex flex-col">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <Bot className="w-4 h-4 text-cyan-glow" />
          <h3 className="text-xs font-mono font-bold uppercase tracking-wider text-cyan-glow">
            Live Activity Feed
          </h3>
        </div>
        <div className="flex items-center gap-1.5">
          <PulseIndicator color="cyan" size="sm" active={activities.length > 0} />
          <span className="text-[10px] font-mono text-muted-foreground">
            {activities.length} EVENTS
          </span>
        </div>
      </div>

      <div
        ref={scrollRef}
        className="flex-1 overflow-y-auto custom-scrollbar space-y-1.5 max-h-[500px]"
      >
        <AnimatePresence initial={false}>
          {activities.length === 0 ? (
            <div className="flex items-center justify-center h-32 text-muted-foreground text-xs font-mono">
              <div className="text-center">
                <div className="w-8 h-8 rounded-full border border-panel-border mx-auto mb-2 flex items-center justify-center">
                  <Bot className="w-4 h-4" />
                </div>
                <p>System initialized. Awaiting commands...</p>
              </div>
            </div>
          ) : (
            activities.slice(0, 50).map((activity) => {
              const config = typeConfig[activity.type]
              return (
                <motion.div
                  key={activity.id}
                  initial={{ opacity: 0, x: -20, height: 0 }}
                  animate={{ opacity: 1, x: 0, height: 'auto' }}
                  exit={{ opacity: 0, x: 20, height: 0 }}
                  transition={{ duration: 0.3 }}
                  className={cn(
                    'flex items-start gap-2 p-2 rounded-md',
                    'bg-background/30 border border-panel-border/50',
                    'hover:bg-panel-hover/50 transition-colors'
                  )}
                >
                  <div className={cn('mt-0.5 shrink-0', getGlowColor(config.color).text)}>
                    {config.icon}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-0.5">
                      <span
                        className={cn(
                          'text-[10px] font-mono font-bold',
                          getGlowColor(config.color).text
                        )}
                      >
                        {activity.agent}
                      </span>
                      <CyberBadge label={config.label} color={config.color} />
                    </div>
                    <p className="text-xs text-foreground/80 font-mono leading-relaxed break-words">
                      {activity.message}
                    </p>
                  </div>
                  <span suppressHydrationWarning className="text-[9px] font-mono text-muted-foreground shrink-0">
                    {formatTime(activity.timestamp)}
                  </span>
                </motion.div>
              )
            })
          )}
        </AnimatePresence>
      </div>
    </GlowingCard>
  )
}

function formatTime(timestamp: number): string {
  const date = new Date(timestamp)
  return date.toLocaleTimeString('en-US', { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

export function MiniActivityFeed() {
  const { activities } = useMissionStore()
  const latestActivity = activities[0]

  return (
    <GlowingCard color="cyan" className="p-3">
      <div className="flex items-center gap-2 mb-2">
        <PulseIndicator color="cyan" active={activities.length > 0} />
        <h3 className="text-[10px] font-mono font-bold uppercase tracking-wider text-cyan-glow">
          Latest Activity
        </h3>
      </div>
      <AnimatePresence mode="wait">
        {latestActivity ? (
          <motion.div
            key={latestActivity.id}
            initial={{ opacity: 0, y: 5 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -5 }}
            className="flex items-center gap-2"
          >
            <span className="text-xs font-mono text-muted-foreground">
              {latestActivity.agent}
            </span>
            <ArrowRight className="w-3 h-3 text-panel-border" />
            <span className="text-xs font-mono text-foreground/80 truncate">
              {latestActivity.message}
            </span>
          </motion.div>
        ) : (
          <p className="text-xs font-mono text-muted-foreground">Awaiting activity...</p>
        )}
      </AnimatePresence>
    </GlowingCard>
  )
}
