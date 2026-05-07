'use client'

import { useMissionStore } from '@/stores/mission-store'
import { GlowingCard, PulseIndicator, CyberBadge } from '@/components/shared/GlowingCard'
import { motion } from 'framer-motion'
import { cn } from '@/lib/utils'
import { getGlowColor } from '@/lib/colors'
import { Cpu, HardDrive, Wifi, Clock, Server, Zap } from 'lucide-react'

export function SystemOverview() {
  const { agents, metrics, systemOnline } = useMissionStore()
  const activeAgents = agents.filter(a => a.status === 'working' || a.status === 'thinking').length
  const completedTasks = agents.filter(a => a.status === 'complete').length
  const totalTokens = agents.reduce((sum, a) => sum + a.tokensUsed, 0)

  const statCards = [
    {
      label: 'AI AGENTS',
      value: `${activeAgents}/${agents.length}`,
      sublabel: 'Active',
      icon: <Server className="w-4 h-4" />,
      color: 'cyan' as const,
      glow: true,
    },
    {
      label: 'TASKS DONE',
      value: completedTasks.toString(),
      sublabel: 'Completed',
      icon: <Zap className="w-4 h-4" />,
      color: 'emerald' as const,
      glow: true,
    },
    {
      label: 'TOKENS',
      value: totalTokens > 1000 ? `${(totalTokens / 1000).toFixed(1)}K` : totalTokens.toString(),
      sublabel: 'Generated',
      icon: <Cpu className="w-4 h-4" />,
      color: 'amber' as const,
      glow: true,
    },
    {
      label: 'MODELS',
      value: metrics.activeModels.toString(),
      sublabel: 'Loaded',
      icon: <HardDrive className="w-4 h-4" />,
      color: 'violet' as const,
      glow: true,
    },
  ]

  return (
    <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
      {statCards.map((stat, i) => (
        <motion.div
          key={stat.label}
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: i * 0.1, duration: 0.4 }}
        >
          <GlowingCard color={stat.color} className="p-3 text-center">
            <div className={cn('flex justify-center mb-2', getGlowColor(stat.color).text)}>
              {stat.icon}
            </div>
            <div className={cn('text-2xl font-bold font-mono', getGlowColor(stat.color).text)}>
              {stat.value}
            </div>
            <div className="text-[10px] font-mono text-muted-foreground uppercase tracking-wider mt-1">
              {stat.label}
            </div>
          </GlowingCard>
        </motion.div>
      ))}
    </div>
  )
}

export function AgentQuickView() {
  const { agents } = useMissionStore()

  return (
    <GlowingCard color="cyan" className="h-full">
      <div className="flex items-center gap-2 mb-3">
        <PulseIndicator color="cyan" active />
        <h3 className="text-xs font-mono font-bold uppercase tracking-wider text-cyan-glow">
          Agent Status
        </h3>
      </div>
      <div className="space-y-2">
        {agents.map((agent, i) => (
          <motion.div
            key={agent.id}
            initial={{ opacity: 0, x: -10 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: i * 0.05 }}
            className="flex items-center gap-2 p-1.5 rounded-md bg-background/30 hover:bg-panel-hover/30 transition-colors"
          >
            <span className="text-sm">{agent.icon}</span>
            <span className={cn('text-xs font-mono font-bold min-w-[60px]', getGlowColor(agent.color).text)}>
              {agent.name}
            </span>
            <CyberBadge
              label={agent.status.toUpperCase()}
              color={
                agent.status === 'idle' ? 'cyan' :
                agent.status === 'thinking' ? 'amber' :
                agent.status === 'working' ? 'emerald' :
                agent.status === 'complete' ? 'emerald' : 'rose'
              }
            />
            <span className="text-[10px] font-mono text-muted-foreground truncate flex-1">
              {agent.task}
            </span>
          </motion.div>
        ))}
      </div>
    </GlowingCard>
  )
}

export function QuickActions() {
  const { agents, updateAgent, addActivity, setCurrentScene } = useMissionStore()

  const handleActivateSwarm = () => {
    agents.forEach((agent, i) => {
      setTimeout(() => {
        updateAgent(agent.id, { status: 'thinking', progress: 10, startTime: Date.now() })
        addActivity({
          id: `activate-${agent.id}-${Date.now()}`,
          timestamp: Date.now(),
          agent: agent.name,
          type: 'system',
          message: `Agent ${agent.name} initialized and ready for task assignment`,
          color: agent.color,
        })
      }, i * 300)
    })
  }

  const handleLaunchMission = () => {
    agents.forEach((agent, i) => {
      setTimeout(() => {
        updateAgent(agent.id, { 
          status: 'working', 
          progress: Math.floor(Math.random() * 30) + 10,
          lastOutput: `Processing ${agent.task.toLowerCase()}...`,
        })
        addActivity({
          id: `mission-${agent.id}-${Date.now()}`,
          timestamp: Date.now(),
          agent: agent.name,
          type: 'action',
          message: `Starting work on: ${agent.task}`,
          color: agent.color,
        })
      }, i * 500)
    })
  }

  return (
    <GlowingCard color="violet" className="h-full">
      <h3 className="text-xs font-mono font-bold uppercase tracking-wider text-violet-glow mb-3">
        Quick Actions
      </h3>
      <div className="space-y-2">
        <motion.button
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          onClick={handleActivateSwarm}
          className="w-full px-3 py-2 rounded-md bg-cyan-glow/10 border border-cyan-glow/30 text-cyan-glow text-xs font-mono font-bold hover:bg-cyan-glow/20 transition-colors"
        >
          ⚡ ACTIVATE SWARM
        </motion.button>
        <motion.button
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          onClick={handleLaunchMission}
          className="w-full px-3 py-2 rounded-md bg-emerald-glow/10 border border-emerald-glow/30 text-emerald-glow text-xs font-mono font-bold hover:bg-emerald-glow/20 transition-colors"
        >
          🚀 LAUNCH MISSION
        </motion.button>
        <motion.button
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          onClick={() => setCurrentScene('demos')}
          className="w-full px-3 py-2 rounded-md bg-amber-glow/10 border border-amber-glow/30 text-amber-glow text-xs font-mono font-bold hover:bg-amber-glow/20 transition-colors"
        >
          🎯 RUN DEMO
        </motion.button>
        <motion.button
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
          onClick={() => setCurrentScene('reveal')}
          className="w-full px-3 py-2 rounded-md bg-rose-glow/10 border border-rose-glow/30 text-rose-glow text-xs font-mono font-bold hover:bg-rose-glow/20 transition-colors"
        >
          🏆 FINAL REVEAL
        </motion.button>
      </div>
    </GlowingCard>
  )
}
