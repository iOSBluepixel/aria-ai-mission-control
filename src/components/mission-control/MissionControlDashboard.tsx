'use client'

import { SystemOverview, AgentQuickView, QuickActions } from './SystemOverview'
import { ActivityFeed, MiniActivityFeed } from './ActivityFeed'
import { SwarmVisualization } from '@/components/agents/SwarmVisualization'
import { GlowingCard, PulseIndicator } from '@/components/shared/GlowingCard'
import { motion } from 'framer-motion'
import { useMissionStore } from '@/stores/mission-store'
import { Radio, Layers } from 'lucide-react'

export function MissionControlDashboard() {
  const { systemOnline, agents } = useMissionStore()

  return (
    <div className="space-y-4">
      {/* System Stats Bar */}
      <SystemOverview />

      {/* Main Grid: Swarm + Activity Feed + Agent Quick View + Actions */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Swarm Visualization - takes 2 cols */}
        <motion.div
          initial={{ opacity: 0, scale: 0.95 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ delay: 0.2, duration: 0.5 }}
          className="lg:col-span-2"
        >
          <GlowingCard color="cyan" className="h-full">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <Radio className="w-4 h-4 text-cyan-glow" />
                <h3 className="text-xs font-mono font-bold uppercase tracking-wider text-cyan-glow">
                  Swarm Network
                </h3>
              </div>
              <div className="flex items-center gap-1.5">
                <PulseIndicator color="cyan" active={systemOnline} />
                <span className="text-[10px] font-mono text-muted-foreground">
                  {agents.filter(a => a.status !== 'idle').length} ACTIVE
                </span>
              </div>
            </div>
            <SwarmVisualization />
          </GlowingCard>
        </motion.div>

        {/* Right Column: Actions + Agent Quick View */}
        <div className="space-y-4">
          <QuickActions />
          <AgentQuickView />
        </div>
      </div>

      {/* Activity Feed */}
      <ActivityFeed />
    </div>
  )
}
