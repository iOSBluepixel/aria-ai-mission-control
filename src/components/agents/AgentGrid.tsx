'use client'

import { motion } from 'framer-motion'
import { useMissionStore } from '@/stores/mission-store'
import { AgentCard } from '@/components/agents/AgentCard'

export function AgentGrid() {
  const agents = useMissionStore((s) => s.agents)

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
      {agents.map((agent, i) => (
        <motion.div
          key={agent.id}
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{
            duration: 0.5,
            delay: i * 0.1,
            ease: [0.25, 0.46, 0.45, 0.94],
          }}
        >
          <AgentCard agent={agent} index={i} />
        </motion.div>
      ))}
    </div>
  )
}
