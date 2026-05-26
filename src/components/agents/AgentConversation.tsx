'use client'

import { useEffect, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { cn } from '@/lib/utils'
import { useMissionStore, type ActivityItem } from '@/stores/mission-store'

// Color map for sender agent names
const colorMap: Record<string, string> = {
  cyan: 'text-cyan-glow',
  emerald: 'text-emerald-glow',
  amber: 'text-amber-glow',
  rose: 'text-rose-glow',
  violet: 'text-violet-glow',
}

function formatTimestamp(ts: number): string {
  const d = new Date(ts)
  return d.toLocaleTimeString('en-US', {
    hour12: false,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}

// Resolve agent name → color class
function agentColorClass(agentName: string, activities: ActivityItem[]): string {
  // Try to match from activity's color field
  const match = activities.find((a) => a.agent === agentName && a.color)
  if (match?.color && colorMap[match.color]) {
    return colorMap[match.color]
  }
  return 'text-cyan-glow'
}

export function AgentConversation() {
  const activities = useMissionStore((s) => s.activities)
  const scrollRef = useRef<HTMLDivElement>(null)

  // Filter to communication-type messages only
  const comms = activities.filter((a) => a.type === 'communication')

  // Auto-scroll to bottom on new messages
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [comms.length])

  return (
    <div
      ref={scrollRef}
      className={cn(
        'max-h-96 overflow-y-auto custom-scrollbar',
        'flex flex-col gap-2 p-3 rounded-lg',
        'bg-background/30 border border-panel-border/50'
      )}
    >
      {comms.length === 0 && (
        <div className="flex items-center justify-center py-8">
          <p className="text-sm font-mono text-muted-foreground/50 tracking-wider">
            NO INTER-AGENT COMMUNICATION YET
          </p>
        </div>
      )}

      <AnimatePresence initial={false}>
        {comms.map((msg) => (
          <motion.div
            key={msg.id}
            initial={{ opacity: 0, y: 10, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, scale: 0.95 }}
            transition={{ duration: 0.3, ease: 'easeOut' }}
            className={cn(
              'flex flex-col gap-1 rounded-md px-3 py-2',
              'bg-panel/50 border border-panel-border/30',
              'hover:bg-panel-hover/50 transition-colors duration-200'
            )}
          >
            {/* Sender + timestamp row */}
            <div className="flex items-center justify-between gap-2">
              <span
                className={cn(
                  'text-xs font-mono font-bold tracking-wider uppercase',
                  agentColorClass(msg.agent, activities)
                )}
              >
                {msg.agent}
              </span>
              <span suppressHydrationWarning className="text-[10px] font-mono text-muted-foreground/60 tracking-wider">
                {formatTimestamp(msg.timestamp)}
              </span>
            </div>

            {/* Message content */}
            <p className="text-sm font-mono text-foreground/80 leading-relaxed break-words">
              <span className="text-foreground/30 mr-1">&gt;</span>
              {msg.message}
            </p>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  )
}
