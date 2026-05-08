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
import { useEffect, useRef, useCallback } from 'react'
import { Cpu, Radio } from 'lucide-react'
import { connectWebSocket } from '@/services/backend'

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
  const {
    currentScene, systemOnline, setSystemOnline, setElapsedTime, elapsedTime,
    updateAgent, addActivity, agents, updateMetrics, addMetricPoint,
    setWsConnected, setBackendConnected, setBackendStatus,
  } = useMissionStore()
  const initializedRef = useRef(false)
  const wsRef = useRef<{ disconnect: () => void; socket: unknown } | null>(null)
  const backendPollRef = useRef<ReturnType<typeof setInterval> | null>(null)

  // Check backend health and fetch status
  const checkBackend = useCallback(async () => {
    try {
      const res = await fetch('/api/monitor')
      if (res.ok) {
        const data = await res.json()
        setBackendConnected(true)
        setBackendStatus(data)
        setSystemOnline(true)
        return true
      }
    } catch (_err) {
      // Backend unreachable
    }
    setBackendConnected(false)
    return false
  }, [setBackendConnected, setBackendStatus, setSystemOnline])

  // Boot sequence animation + backend connection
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

    // Try to connect to the Python backend
    checkBackend().then((connected) => {
      if (connected) {
        addActivity({
          id: `backend-${Date.now()}`,
          timestamp: Date.now(),
          agent: 'SYSTEM',
          type: 'system',
          message: 'Python backend connected on port 8080',
        })
      } else {
        addActivity({
          id: `backend-fallback-${Date.now()}`,
          timestamp: Date.now(),
          agent: 'SYSTEM',
          type: 'system',
          message: 'Python backend unavailable — using simulated mode',
        })
      }
    })

    // Try to connect WebSocket to backend
    connectWebSocket({
      onConnect: () => {
        setWsConnected(true)
        addActivity({
          id: `ws-connect-${Date.now()}`,
          timestamp: Date.now(),
          agent: 'SYSTEM',
          type: 'system',
          message: 'WebSocket connected to Python backend',
        })
      },
      onDisconnect: () => {
        setWsConnected(false)
      },
      onEvent: (event: string, data: unknown) => {
        // Handle real-time events from the Python backend
        if (event === 'agent_status') {
          const agentData = data as { agentId: string; status: string; progress?: number; output?: string }
          const agentId = agentData.agentId
          if (agentId) {
            const statusMap: Record<string, string> = {
              idle: 'idle',
              thinking: 'thinking',
              working: 'working',
              complete: 'complete',
              error: 'error',
            }
            updateAgent(agentId, {
              status: (statusMap[agentData.status] || 'idle') as 'idle' | 'thinking' | 'working' | 'complete' | 'error',
              ...(agentData.progress !== undefined && { progress: agentData.progress }),
              ...(agentData.output && { lastOutput: agentData.output }),
            })
          }
        } else if (event === 'agent_output') {
          const outputData = data as { agentId: string; message: string; tokensUsed?: number }
          if (outputData.agentId && outputData.message) {
            addActivity({
              id: `ws-output-${Date.now()}-${Math.random().toString(36).slice(2)}`,
              timestamp: Date.now(),
              agent: outputData.agentId,
              type: 'thought',
              message: outputData.message,
            })
            if (outputData.tokensUsed) {
              const agent = useMissionStore.getState().agents.find(a => a.id === outputData.agentId)
              if (agent) {
                updateAgent(outputData.agentId, {
                  tokensUsed: agent.tokensUsed + outputData.tokensUsed,
                })
              }
            }
          }
        } else if (event === 'metrics_update') {
          const metricsData = data as Record<string, unknown>
          if (metricsData) {
            const now = Date.now()
            if (typeof metricsData.gpuUsage === 'number') {
              addMetricPoint('gpuUsage', { time: now, value: metricsData.gpuUsage as number })
            }
            if (typeof metricsData.memoryUsage === 'number') {
              addMetricPoint('memoryUsage', { time: now, value: metricsData.memoryUsage as number })
            }
            if (typeof metricsData.tokenSpeed === 'number') {
              addMetricPoint('tokenSpeed', { time: now, value: metricsData.tokenSpeed as number })
            }
            updateMetrics({
              ...(typeof metricsData.activeModels === 'number' && { activeModels: metricsData.activeModels }),
              ...(typeof metricsData.totalTokens === 'number' && { totalTokens: metricsData.totalTokens }),
              ...(typeof metricsData.inferenceQueue === 'number' && { inferenceQueue: metricsData.inferenceQueue }),
              ...(typeof metricsData.cpuUsage === 'number' && { cpuUsage: metricsData.cpuUsage }),
              ...(typeof metricsData.ramUsage === 'number' && { ramUsage: metricsData.ramUsage }),
            })
          }
        } else if (event === 'activity') {
          const activityData = data as { agent: string; type: string; message: string }
          if (activityData.agent && activityData.message) {
            addActivity({
              id: `ws-activity-${Date.now()}-${Math.random().toString(36).slice(2)}`,
              timestamp: Date.now(),
              agent: activityData.agent,
              type: (['thought', 'action', 'communication', 'result', 'system'].includes(activityData.type)
                ? activityData.type
                : 'system') as 'thought' | 'action' | 'communication' | 'result' | 'system',
              message: activityData.message,
            })
          }
        } else if (event === 'system_status') {
          setBackendStatus(data as Record<string, unknown>)
        }
      },
    }).then((ws) => {
      wsRef.current = ws
    }).catch(() => {
      // WebSocket connection failed — will operate in simulated mode
    })

    // Poll backend health periodically (every 30s)
    backendPollRef.current = setInterval(() => {
      checkBackend()
    }, 30000)

    return () => {
      wsRef.current?.disconnect()
      if (backendPollRef.current) {
        clearInterval(backendPollRef.current)
      }
    }
  }, [checkBackend, setSystemOnline, addActivity, setWsConnected, setBackendConnected, setBackendStatus, updateAgent, updateMetrics, addMetricPoint])

  // Timer
  useEffect(() => {
    const interval = setInterval(() => {
      setElapsedTime(elapsedTime + 1)
    }, 1000)
    return () => clearInterval(interval)
  }, [elapsedTime, setElapsedTime])

  // Fetch real metrics from backend periodically, with simulated fallback
  useEffect(() => {
    const { backendConnected } = useMissionStore.getState()

    const interval = setInterval(async () => {
      // Try to get real metrics from backend
      if (backendConnected) {
        try {
          const res = await fetch('/api/monitor')
          if (res.ok) {
            const data = await res.json()
            if (data.source === 'python-backend') {
              // Use real metrics from backend
              const now = Date.now()
              if (data.hardware?.gpuUsage !== undefined) {
                addMetricPoint('gpuUsage', { time: now, value: data.hardware.gpuUsage })
              }
              if (data.hardware?.ramUsage !== undefined) {
                addMetricPoint('memoryUsage', { time: now, value: data.hardware.ramUsage })
              }
              if (data.services?.inference?.avgLatency) {
                // Parse avgLatency like "1.2s" to a number
                const speed = parseFloat(String(data.services.inference.avgLatency)) * 20
                addMetricPoint('tokenSpeed', { time: now, value: speed })
              }
              updateMetrics({
                activeModels: data.services?.inference?.queue !== undefined
                  ? 1 + (data.services.inference.queue as number)
                  : undefined,
                totalTokens: useMissionStore.getState().agents.reduce((sum, a) => sum + a.tokensUsed, 0),
                inferenceQueue: data.services?.inference?.queue ?? undefined,
                cpuUsage: data.hardware?.cpuUsage ?? undefined,
                ramUsage: data.hardware?.ramUsage ?? undefined,
              })
              return // Real data received, skip simulation
            }
          }
        } catch (_err) {
          // Fall through to simulated metrics
        }
      }

      // Simulated metrics (fallback)
      const now = Date.now()
      const currentAgents = useMissionStore.getState().agents
      addMetricPoint('gpuUsage', { time: now, value: 15 + Math.random() * 35 + (currentAgents.filter(a => a.status === 'working').length * 10) })
      addMetricPoint('memoryUsage', { time: now, value: 45 + Math.random() * 15 })
      addMetricPoint('tokenSpeed', { time: now, value: 10 + Math.random() * 30 + (currentAgents.filter(a => a.status === 'working').length * 8) })
      updateMetrics({
        activeModels: 1 + currentAgents.filter(a => a.status === 'working' || a.status === 'thinking').length,
        totalTokens: currentAgents.reduce((sum, a) => sum + a.tokensUsed, 0),
        inferenceQueue: currentAgents.filter(a => a.status === 'thinking').length,
        cpuUsage: 20 + Math.random() * 30 + (currentAgents.filter(a => a.status === 'working').length * 8),
        ramUsage: 45 + Math.random() * 15,
      })
    }, 2000)
    return () => clearInterval(interval)
  }, [addMetricPoint, updateMetrics])

  // Simulated agent activity when working (fallback when backend is not connected)
  useEffect(() => {
    const interval = setInterval(() => {
      // Only run simulated agent activity if not connected to backend
      const { backendConnected } = useMissionStore.getState()
      if (backendConnected) return // Real events come via WebSocket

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
