'use client'

import { useMissionStore, type SceneType } from '@/stores/mission-store'
import { cn } from '@/lib/utils'
import { motion } from 'framer-motion'
import {
  Monitor,
  Users,
  Activity,
  BookOpen,
  Sparkles,
  Trophy,
  Radio,
} from 'lucide-react'

const scenes: { key: SceneType; label: string; icon: React.ReactNode; color: string }[] = [
  { key: 'mission-control', label: 'Mission Control', icon: <Monitor className="w-4 h-4" />, color: 'text-cyan-glow' },
  { key: 'agents', label: 'Agent Swarm', icon: <Users className="w-4 h-4" />, color: 'text-emerald-glow' },
  { key: 'monitoring', label: 'Monitoring', icon: <Activity className="w-4 h-4" />, color: 'text-amber-glow' },
  { key: 'rag', label: 'Knowledge Base', icon: <BookOpen className="w-4 h-4" />, color: 'text-violet-glow' },
  { key: 'demos', label: 'Demos', icon: <Sparkles className="w-4 h-4" />, color: 'text-rose-glow' },
  { key: 'reveal', label: 'Final Reveal', icon: <Trophy className="w-4 h-4" />, color: 'text-emerald-glow' },
]

export function SceneManager() {
  const { currentScene, setCurrentScene, presentationActive, systemOnline } = useMissionStore()

  return (
    <div className="flex items-center gap-1">
      {scenes.map((scene) => {
        const isActive = currentScene === scene.key
        return (
          <motion.button
            key={scene.key}
            onClick={() => setCurrentScene(scene.key)}
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
            className={cn(
              'relative flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-mono font-medium transition-all duration-200',
              isActive
                ? 'bg-primary/20 text-primary border border-primary/40'
                : 'text-muted-foreground hover:text-foreground hover:bg-panel-hover border border-transparent'
            )}
          >
            {isActive && (
              <motion.div
                layoutId="scene-indicator"
                className="absolute inset-0 rounded-md bg-primary/10 border border-primary/30"
                transition={{ type: 'spring', duration: 0.4 }}
              />
            )}
            <span className={cn('relative z-10', isActive && scene.color)}>
              {scene.icon}
            </span>
            <span className="relative z-10 hidden lg:inline">{scene.label}</span>
          </motion.button>
        )
      })}
    </div>
  )
}

export function SystemStatusBar() {
  const { systemOnline, presentationActive, elapsedTime, agents, wsConnected } = useMissionStore()
  const activeAgents = agents.filter(a => a.status === 'working' || a.status === 'thinking').length
  const totalTokens = agents.reduce((sum, a) => sum + a.tokensUsed, 0)

  const formatUptime = (seconds: number) => {
    const h = Math.floor(seconds / 3600)
    const m = Math.floor((seconds % 3600) / 60)
    const s = seconds % 60
    return `${h.toString().padStart(2, '0')}:${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`
  }

  return (
    <div className="flex items-center gap-4 text-[10px] font-mono text-muted-foreground">
      <div className="flex items-center gap-1.5">
        <div className={cn('w-1.5 h-1.5 rounded-full', systemOnline ? 'bg-emerald-glow animate-pulse' : 'bg-rose-glow')} />
        <span>{systemOnline ? 'ONLINE' : 'OFFLINE'}</span>
      </div>
      <div className="w-px h-3 bg-panel-border" />
      <div className="flex items-center gap-1.5">
        <Radio className="w-3 h-3" />
        <span>{wsConnected ? 'WS CONNECTED' : 'WS LOCAL'}</span>
      </div>
      <div className="w-px h-3 bg-panel-border" />
      <div className="flex items-center gap-1.5">
        <span>AGENTS: <span className="text-cyan-glow">{activeAgents}/{agents.length}</span></span>
      </div>
      <div className="w-px h-3 bg-panel-border" />
      <div className="flex items-center gap-1.5">
        <span>TOKENS: <span className="text-emerald-glow">{totalTokens.toLocaleString()}</span></span>
      </div>
      <div className="w-px h-3 bg-panel-border" />
      <div className="flex items-center gap-1.5">
        <span>UPTIME: <span className="text-amber-glow">{formatUptime(elapsedTime)}</span></span>
      </div>
      {presentationActive && (
        <>
          <div className="w-px h-3 bg-panel-border" />
          <div className="flex items-center gap-1.5">
            <span className="text-rose-glow animate-pulse">● LIVE PRESENTATION</span>
          </div>
        </>
      )}
    </div>
  )
}
