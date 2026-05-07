'use client'

import { useMissionStore, type SceneType } from '@/stores/mission-store'
import { SceneManager, SystemStatusBar } from '@/components/mission-control/SceneManager'
import { MissionControlDashboard } from '@/components/mission-control/MissionControlDashboard'
import { AgentGrid } from '@/components/agents/AgentGrid'
import { AgentConversation } from '@/components/agents/AgentConversation'
import { SwarmVisualization } from '@/components/agents/SwarmVisualization'
import { MonitoringDashboard } from '@/components/monitoring/MonitoringDashboard'
import { DemoDashboard } from '@/components/demos/DemoDashboard'
import { KnowledgePanel } from '@/components/rag/KnowledgePanel'
import { SolutionReveal } from '@/components/reveal/SolutionReveal'
import { GlowingCard, PulseIndicator } from '@/components/shared/GlowingCard'
import { motion, AnimatePresence } from 'framer-motion'
import { useEffect, useRef } from 'react'
import { Cpu, Radio } from 'lucide-react'

function AgentScene() {
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div>
          <h2 className="text-lg font-mono font-bold text-foreground mb-4 flex items-center gap-2">
            <Radio className="w-5 h-5 text-cyan-glow" />
            Agent Swarm
          </h2>
          <SwarmVisualization />
        </div>
        <AgentConversation />
      </div>
      <AgentGrid />
    </div>
  )
}

function SceneRouter({ scene }: { scene: SceneType }) {
  switch (scene) {
    case 'mission-control':
      return <MissionControlDashboard />
    case 'agents':
      return <AgentScene />
    case 'monitoring':
      return <MonitoringDashboard />
    case 'rag':
      return <KnowledgePanel />
    case 'demos':
      return <DemoDashboard />
    case 'reveal':
      return <SolutionReveal />
    default:
      return <MissionControlDashboard />
  }
}

export default function Home() {
  const { currentScene, systemOnline, setSystemOnline, setElapsedTime, elapsedTime, updateAgent, addActivity, agents, updateMetrics, addMetricPoint } = useMissionStore()
  const initializedRef = useRef(false)

  // Boot sequence animation
  useEffect(() => {
    if (initializedRef.current) return
    initializedRef.current = true
    setSystemOnline(true)
    // Initial system boot activities
    const bootMessages = [
      { agent: 'SYSTEM', type: 'system' as const, message: 'Mission Control v1.0 initialized' },
      { agent: 'SYSTEM', type: 'system' as const, message: 'Local AI Runtime: Ollama connected' },
      { agent: 'SYSTEM', type: 'system' as const, message: '8 AI agents registered and standing by' },
      { agent: 'ORCHESTRATOR', type: 'system' as const, message: 'Swarm orchestration engine ready' },
      { agent: 'SYSTEM', type: 'system' as const, message: 'All systems nominal. Awaiting mission directive.' },
    ]
    bootMessages.forEach((msg, i) => {
      setTimeout(() => {
        addActivity({
          id: `boot-${i}-${Date.now()}`,
          timestamp: Date.now(),
          ...msg,
        })
      }, (i + 1) * 800)
    })
  }, [setSystemOnline, addActivity])

  // Timer
  useEffect(() => {
    const interval = setInterval(() => {
      setElapsedTime(elapsedTime + 1)
    }, 1000)
    return () => clearInterval(interval)
  }, [elapsedTime, setElapsedTime])

  // Simulated metrics
  useEffect(() => {
    const interval = setInterval(() => {
      const now = Date.now()
      addMetricPoint('gpuUsage', { time: now, value: 15 + Math.random() * 35 + (agents.filter(a => a.status === 'working').length * 10) })
      addMetricPoint('memoryUsage', { time: now, value: 45 + Math.random() * 15 })
      addMetricPoint('tokenSpeed', { time: now, value: 10 + Math.random() * 30 + (agents.filter(a => a.status === 'working').length * 8) })
      updateMetrics({
        activeModels: 1 + agents.filter(a => a.status === 'working' || a.status === 'thinking').length,
        totalTokens: agents.reduce((sum, a) => sum + a.tokensUsed, 0),
        inferenceQueue: agents.filter(a => a.status === 'thinking').length,
        cpuUsage: 20 + Math.random() * 30 + (agents.filter(a => a.status === 'working').length * 8),
        ramUsage: 45 + Math.random() * 15,
      })
    }, 2000)
    return () => clearInterval(interval)
  }, [agents, addMetricPoint, updateMetrics])

  // Simulated agent activity when working
  useEffect(() => {
    const interval = setInterval(() => {
      agents.forEach(agent => {
        if (agent.status === 'working') {
          const thoughts = [
            `Analyzing ${agent.task.toLowerCase()} requirements...`,
            `Generating solution for ${agent.task.toLowerCase()}...`,
            `Cross-referencing with team outputs...`,
            `Optimizing ${agent.task.toLowerCase()} approach...`,
            `Validating results against constraints...`,
          ]
          if (Math.random() > 0.6) {
            const thought = thoughts[Math.floor(Math.random() * thoughts.length)]
            addActivity({
              id: `thought-${agent.id}-${Date.now()}`,
              timestamp: Date.now(),
              agent: agent.name,
              type: 'thought',
              message: thought,
              color: agent.color,
            })
            updateAgent(agent.id, {
              progress: Math.min(100, agent.progress + Math.floor(Math.random() * 8) + 2),
              tokensUsed: agent.tokensUsed + Math.floor(Math.random() * 50) + 10,
            })
          }
        }
        if (agent.status === 'thinking' && Math.random() > 0.7) {
          updateAgent(agent.id, { 
            status: 'working', 
            progress: Math.floor(Math.random() * 20) + 5,
            lastOutput: `Working on ${agent.task.toLowerCase()}...`
          })
        }
        if (agent.status === 'working' && agent.progress >= 95) {
          updateAgent(agent.id, { 
            status: 'complete', 
            progress: 100,
            lastOutput: `${agent.task} completed successfully.`
          })
          addActivity({
            id: `complete-${agent.id}-${Date.now()}`,
            timestamp: Date.now(),
            agent: agent.name,
            type: 'result',
            message: `${agent.task} — COMPLETED`,
            color: agent.color,
          })
        }
      })
    }, 3000)
    return () => clearInterval(interval)
  }, [agents, addActivity, updateAgent])

  return (
    <div className="min-h-screen flex flex-col bg-background noise-overlay grid-pattern">
      {/* Header */}
      <header className="sticky top-0 z-50 border-b border-panel-border bg-background/80 backdrop-blur-xl">
        <div className="max-w-[1800px] mx-auto px-4 py-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-4">
              <motion.div
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                className="flex items-center gap-3"
              >
                <div className="relative">
                  <Cpu className="w-6 h-6 text-cyan-glow" />
                  <div className="absolute inset-0 w-6 h-6 text-cyan-glow animate-pulse opacity-50">
                    <Cpu className="w-6 h-6" />
                  </div>
                </div>
                <div>
                  <h1 className="text-sm font-bold font-mono tracking-tight">
                    YOUR LAPTOP IS A TEAM
                  </h1>
                  <p className="text-[10px] font-mono text-muted-foreground tracking-widest">
                    LOCAL AI MISSION CONTROL
                  </p>
                </div>
              </motion.div>
            </div>

            <SceneManager />

            <SystemStatusBar />
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-[1800px] mx-auto w-full px-4 py-6">
        <AnimatePresence mode="wait">
          <motion.div
            key={currentScene}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.3 }}
          >
            <SceneRouter scene={currentScene} />
          </motion.div>
        </AnimatePresence>
      </main>

      {/* Footer */}
      <footer className="border-t border-panel-border bg-background/80 backdrop-blur-xl mt-auto">
        <div className="max-w-[1800px] mx-auto px-4 py-2">
          <div className="flex items-center justify-between text-[10px] font-mono text-muted-foreground">
            <div className="flex items-center gap-2">
              <PulseIndicator color="emerald" active={systemOnline} size="sm" />
              <span>ALL SYSTEMS NOMINAL</span>
            </div>
            <span>LOCAL AI • OFFLINE CAPABLE • ZERO CLOUD DEPENDENCY</span>
            <span>v1.0.0 — MISSION CONTROL</span>
          </div>
        </div>
      </footer>
    </div>
  )
}
