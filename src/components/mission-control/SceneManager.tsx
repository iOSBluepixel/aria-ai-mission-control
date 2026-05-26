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
  Radio,
} from 'lucide-react'

const scenes: { key: SceneType; label: string; icon: React.ReactNode; color: string }[] = [
  { key: 'welcome', label: 'Welcome', icon: <Monitor className="w-4 h-4" />, color: 'text-cyan-glow' },
  { key: 'problem-solver', label: 'Problem Solver', icon: <Users className="w-4 h-4" />, color: 'text-emerald-glow' },
  { key: 'understand-ai', label: 'Understand AI', icon: <Activity className="w-4 h-4" />, color: 'text-amber-glow' },
  { key: 'models-demo', label: 'Models Demo', icon: <Sparkles className="w-4 h-4" />, color: 'text-rose-glow' },
  { key: 'code-generator', label: 'Code Gen', icon: <Radio className="w-4 h-4" />, color: 'text-cyan-glow' },
  { key: 'rag', label: 'RAG', icon: <BookOpen className="w-4 h-4" />, color: 'text-violet-glow' },
]

export function SceneManager() {
  const { currentScene, setCurrentScene } = useMissionStore()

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

function UsageBar({ value, label }: { value: number; label: string }) {
  const pct = Math.min(100, Math.max(0, value))
  const barColor =
    pct >= 85 ? 'bg-rose-500' : pct >= 60 ? 'bg-amber-400' : 'bg-emerald-400'
  const textColor =
    pct >= 85 ? 'text-rose-400' : pct >= 60 ? 'text-amber-400' : 'text-emerald-400'

  return (
    <div className="flex items-center gap-1.5">
      <span className="text-muted-foreground uppercase tracking-widest text-[9px]">{label}</span>
      <div className="relative w-16 h-[5px] rounded-full bg-white/5 border border-white/10 overflow-hidden">
        <motion.div
          className={cn('h-full rounded-full', barColor, pct >= 85 && 'animate-pulse')}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.8, ease: 'easeOut' }}
        />
      </div>
      <span className={cn('w-7 text-right tabular-nums text-[10px]', textColor)}>
        {pct.toFixed(0)}%
      </span>
    </div>
  )
}

function Divider() {
  return <div className="w-px h-3 bg-panel-border shrink-0" />
}

export function SystemStatusBar() {
  const {
    systemOnline,
    presentationActive,
    elapsedTime,
    agents,
    wsConnected,
    metrics,
    backendStatus,
  } = useMissionStore()

  const activeAgents = agents.filter(
    (a) => a.status === 'working' || a.status === 'thinking'
  ).length

  const formatUptime = (seconds: number) => {
    const h = Math.floor(seconds / 3600)
    const m = Math.floor((seconds % 3600) / 60)
    const s = seconds % 60
    return `${h.toString().padStart(2, '0')}:${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`
  }

  return (
    <div className="flex items-center gap-3 text-[10px] font-mono text-muted-foreground">
      {/* System status */}
      <div className="flex items-center gap-1.5">
        <div
          className={cn(
            'w-1.5 h-1.5 rounded-full',
            systemOnline ? 'bg-emerald-glow animate-pulse' : 'bg-rose-glow'
          )}
        />
        <span>{systemOnline ? 'ONLINE' : 'OFFLINE'}</span>
      </div>
      <Divider />

      {/* RAM bar */}
      <UsageBar value={metrics.ramUsage ?? 0} label="RAM" />
      <Divider />

      {/* CPU bar */}
      <UsageBar value={metrics.cpuUsage ?? 0} label="CPU" />
      <Divider />

      {/* Active models */}
      <div className="flex items-center gap-1">
        <span>
          MODELS:{' '}
          <span className="text-violet-400">{metrics.activeModels}</span>
        </span>
      </div>
      <Divider />

      {/* Agents */}
      <div className="flex items-center gap-1">
        <span>
          AGENTS:{' '}
          <span className="text-cyan-glow">
            {activeAgents}/{agents.length}
          </span>
        </span>
      </div>
      <Divider />

      {/* Ollama Status */}
      <div className="flex items-center gap-1.5">
        <Sparkles className="w-3 h-3" />
        <span className={cn(
          "font-bold",
          backendStatus?.ollama?.health === 'healthy' ? 'text-cyan-glow' : 
          backendStatus?.ollama?.health === 'unhealthy' ? 'text-rose-glow' : 'text-muted-foreground'
        )}>
          OLLAMA: {String(backendStatus?.ollama?.health || 'OFF').toUpperCase()}
        </span>
      </div>
      <Divider />

      {/* WS */}
      <div className="flex items-center gap-1.5">
        <Radio className="w-3 h-3" />
        <span className={wsConnected ? 'text-emerald-400' : 'text-muted-foreground'}>
          {wsConnected ? 'LIVE' : 'LOCAL'}
        </span>
      </div>
      <Divider />

      {/* Uptime */}
      <span className="text-amber-glow">{formatUptime(elapsedTime)}</span>

      {presentationActive && (
        <>
          <Divider />
          <span className="text-rose-glow animate-pulse">● LIVE</span>
        </>
      )}
    </div>
  )
}
