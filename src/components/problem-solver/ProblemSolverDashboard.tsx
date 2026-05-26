'use client'

import { useMissionStore } from '@/stores/mission-store'
import { GlowingCard } from '@/components/shared/GlowingCard'
import { motion, AnimatePresence } from 'framer-motion'
import { Send, Loader2, Terminal, CheckCircle2, Zap, Brain, Target, ArrowRight, ArrowLeft, Network, AlertTriangle, Trash2, MessageSquare, ChevronDown, ChevronUp } from 'lucide-react'
import { useState, useRef, useEffect, useCallback, useMemo } from 'react'
import { cn } from '@/lib/utils'
import ReactMarkdown from 'react-markdown'

type View = 'swarm' | 'synthesis'

export function ProblemSolverDashboard() {
  const { 
    agents, activities, addActivity, updateAgent, backendConnected,
    problemSolverState, setProblemSolverState, backendStatus 
  } = useMissionStore()

  const problemActivities = useMemo(() => {
    return activities.filter(act => act.missionType === 'problem_solver' || !act.missionType)
  }, [activities])

  const { 
    prompt: problem, 
    isOrchestrating: isSolving, 
    synthesis, 
    activeView: view 
  } = problemSolverState

  const [iteration, setIteration] = useState(0)
  const [statusMsg, setStatusMsg] = useState('Awaiting mission directive.')
  const [showHistory, setShowHistory] = useState(false)
  const scrollRef = useRef<HTMLDivElement>(null)

  const handleClearMemory = useCallback(() => {
    setProblemSolverState({
      prompt: '',
      synthesis: '',
      isOrchestrating: false,
      activeView: 'swarm',
      history: []
    })
    setIteration(0)
    setStatusMsg('Awaiting mission directive.')
    agents.forEach(a => updateAgent(a.id, { status: 'idle', progress: 0 }))
  }, [agents, setProblemSolverState, updateAgent])

  // Auto-scroll log
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [activities])

  // Auto-switch to synthesis when it arrives
  useEffect(() => {
    if (synthesis && synthesis.length > 0) {
      setProblemSolverState({ activeView: 'synthesis' })
    }
  }, [synthesis, setProblemSolverState])

  // ── Simulation Fallback ──────────────────────────────────────────────────
  const runSimulation = useCallback(async (prob: string) => {
    addActivity({
      id: `sim-start-${Date.now()}`, timestamp: Date.now(),
      agent: 'ORCHESTRATOR', type: 'system',
      message: `Mission launched (SIMULATION): "${prob.slice(0, 60)}..."`,
      color: 'cyan',
      missionType: 'problem_solver'
    })

    const selectedAgents = [...agents]
      .sort(() => Math.random() - 0.5)
      .slice(0, 5 + Math.floor(Math.random() * 2))

    for (let i = 0; i < selectedAgents.length; i++) {
      const agent = selectedAgents[i]
      setIteration(i + 1)
      setStatusMsg(`${agent.name} is analysing...`)

      updateAgent(agent.id, { status: 'thinking', progress: 10 })
      addActivity({
        id: `think-${agent.id}-${Date.now()}`, timestamp: Date.now(),
        agent: agent.name, type: 'thought',
        message: `Analysing from ${agent.role} perspective...`, color: agent.color,
        missionType: 'problem_solver'
      })

      await new Promise(r => setTimeout(r, 800))
      updateAgent(agent.id, { status: 'working', progress: 50 })
      await new Promise(r => setTimeout(r, 1200))
      updateAgent(agent.id, { status: 'complete', progress: 100 })
      addActivity({
        id: `done-${agent.id}-${Date.now()}`, timestamp: Date.now(),
        agent: agent.name, type: 'result',
        message: `Analysis complete — strategic recommendation generated.`, color: 'emerald',
        missionType: 'problem_solver'
      })
    }

    setProblemSolverState({
      synthesis: `## Executive Briefing\n\nBased on the ${selectedAgents.length}-agent cross-domain analysis of **"${prob}"**:\n\n### Key Findings\n- The problem spans multiple organisational domains requiring coordinated action\n- IoT edge deployment offers the highest immediate ROI with lowest operational risk\n- Local AI inference eliminates cloud dependency and latency bottlenecks\n\n### Top 3 Recommendations\n1. **Phase 1 (0–3 months)**: Deploy edge nodes at primary sites, establish local Ollama inference cluster\n2. **Phase 2 (3–9 months)**: Roll out agent swarm orchestration across all business units\n3. **Phase 3 (9–18 months)**: Full autonomous operations with continuous model fine-tuning on proprietary data\n\n### Immediate Next Steps\n- Identify 2 pilot sites for edge deployment this week\n- Audit existing data pipelines for AI readiness\n- Procure M4 Mac Mini cluster (6 units) for on-premise inference`,
      isOrchestrating: false
    })
    setStatusMsg('Mission complete. Synthesis generated.')
  }, [agents, addActivity, updateAgent, setProblemSolverState])

  // ── Real Backend Solve (SSE) ─────────────────────────────────────────────
  const handleSolve = async () => {
    if (!problem.trim() || isSolving) return
    
    setProblemSolverState({
      isOrchestrating: true,
      synthesis: '',
      activeView: 'swarm'
    })
    
    setIteration(0)
    agents.forEach(a => updateAgent(a.id, { status: 'idle', progress: 0 }))

    if (!backendConnected) {
      await runSimulation(problem)
      return
    }

    try {
      const response = await fetch('/api/problem-solver/solve', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ problem, history: problemSolverState.history || [] })
      })

      if (!response.ok || !response.body) throw new Error('Failed to start solver')

      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      let fullSynthesis = ''

      while (true) {
        const { value, done } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || '' // Keep partial line in buffer

        for (const line of lines) {
          const trimmedLine = line.trim()
          if (!trimmedLine || !trimmedLine.startsWith('data: ')) continue
          try {
            const data = JSON.parse(trimmedLine.slice(6))
            if (data.type === 'orchestrator:plan' || data.type === 'orchestrator:dispatch' || data.type === 'orchestrator:assign') {
              addActivity({ ...data, missionType: 'problem_solver' }); setStatusMsg(data.message)
            } else if (data.type === 'agent:thought' || data.type === 'agent:thinking') {
              updateAgent(data.role, { status: 'thinking', progress: 40 })
              addActivity({ ...data, type: 'thought', missionType: 'problem_solver' })
            } else if (data.type === 'agent:working') {
              updateAgent(data.role, { status: 'working', progress: 65 })
              addActivity({ ...data, type: 'action', missionType: 'problem_solver' })
            } else if (data.type === 'agent:result') {
              updateAgent(data.role, { status: 'complete', progress: 100 })
              addActivity({ ...data, type: 'result', missionType: 'problem_solver' })
              setIteration(prev => prev + 1)
            } else if (data.type === 'orchestrator:synthesis' || data.type === 'orchestrator:synthesizing') {
              if (data.full_synthesis || data.message) {
                fullSynthesis = data.full_synthesis || data.message
                setProblemSolverState({ synthesis: fullSynthesis })
              }
              addActivity({ ...data, missionType: 'problem_solver' })
            } else if (data.type === 'solve:complete') {
              addActivity({ ...data, missionType: 'problem_solver' })
              const newHistory = [...(problemSolverState.history || [])]
              if (fullSynthesis) {
                newHistory.push({ role: 'user', content: problem })
                newHistory.push({ role: 'assistant', content: fullSynthesis })
              }
              setProblemSolverState({ synthesis: fullSynthesis, isOrchestrating: false, history: newHistory })
              setStatusMsg('Mission complete. Analysis ready.')
            } else if (data.type === 'solve:error') {
              addActivity({ ...data, color: 'rose', type: 'system', missionType: 'problem_solver' })
              setProblemSolverState({ isOrchestrating: false })
            }
          } catch (_e) { /* malformed chunk */ }
        }
      }
    } catch (err: any) {
      console.error('Solve Error:', err)
      setProblemSolverState({ isOrchestrating: false })
      setStatusMsg(`Critical Error: ${err.message}`)
      addActivity({
        id: `err-${Date.now()}`, timestamp: Date.now(),
        agent: 'SYSTEM', type: 'system',
        message: `Backend unavailable — switching to simulation mode.`, color: 'amber',
        missionType: 'problem_solver'
      })
      await runSimulation(problem)
    }
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 h-full min-h-0">
      {/* Left Panel */}
      <div className="lg:col-span-8 flex flex-col gap-4 min-h-0 overflow-hidden">
        {backendStatus?.ollama?.health !== 'healthy' && (
          <motion.div
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center gap-3 text-amber-500"
          >
            <AlertTriangle className="w-5 h-5 shrink-0" />
            <div className="text-[11px] font-mono leading-tight">
              <p className="font-bold uppercase mb-1">Ollama Offline</p>
              <p className="opacity-80">Local LLM not detected at localhost:11434. Solving will use <span className="font-bold">Simulation Logic</span> with pre-trained synthesis.</p>
            </div>
          </motion.div>
        )}
        {/* Input */}
        <GlowingCard className="p-4 bg-black/20 flex flex-col gap-4">
          {problemSolverState.history && problemSolverState.history.length > 0 && (
            <div className="flex flex-col gap-2 border border-panel-border/50 rounded-xl p-3 bg-background/50">
              <button 
                onClick={() => setShowHistory(!showHistory)}
                className="flex items-center justify-between text-xs font-mono text-muted-foreground hover:text-cyan-glow transition-colors"
              >
                <div className="flex items-center gap-2">
                  <MessageSquare className="w-4 h-4" />
                  <span className="uppercase tracking-widest font-bold">Conversation Context ({Math.floor(problemSolverState.history.length / 2)} Turns)</span>
                </div>
                {showHistory ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
              </button>
              
              <AnimatePresence>
                {showHistory && (
                  <motion.div 
                    initial={{ height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={{ height: 0, opacity: 0 }}
                    className="overflow-hidden"
                  >
                    <div className="max-h-48 overflow-y-auto custom-scrollbar flex flex-col gap-3 pt-2 mt-2 border-t border-panel-border/30">
                      {problemSolverState.history.map((msg, i) => (
                        <div key={i} className={cn("p-2 rounded-md text-xs font-mono", msg.role === 'user' ? 'bg-cyan-950/30 border border-cyan-900/50 text-cyan-100' : 'bg-black/40 border border-panel-border/50 text-emerald-100/80')}>
                          <div className="font-bold mb-1 opacity-50 uppercase text-[10px] tracking-wider">{msg.role}</div>
                          <div className="whitespace-pre-wrap">{msg.content.slice(0, 300)}{msg.content.length > 300 ? '...' : ''}</div>
                        </div>
                      ))}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          )}
          
          <div className="flex gap-4">
            <textarea
              value={problem}
              onChange={(e) => setProblemSolverState({ prompt: e.target.value })}
              placeholder="Enter your CEO/CTO level directive here..."
              className="w-full bg-background border border-panel-border rounded-xl p-6 font-mono text-sm focus:outline-none focus:border-primary transition-all h-32 resize-none shadow-inner"
            />
            <div className="flex flex-col gap-2">
              <button
                onClick={handleSolve}
                disabled={isSolving || !problem.trim()}
                className="flex-1 px-6 rounded-lg bg-cyan-glow/10 border border-cyan-glow/30 hover:bg-cyan-glow/20 text-cyan-glow font-mono font-bold transition-all disabled:opacity-30 flex flex-col items-center justify-center gap-1 min-w-[80px]"
              >
                {isSolving ? <Loader2 className="w-5 h-5 animate-spin" /> : <Send className="w-5 h-5" />}
                <span className="text-[10px]">SOLVE</span>
              </button>
              {(problem || synthesis || iteration > 0) && (
                <button
                  onClick={handleClearMemory}
                  disabled={isSolving}
                  className="flex-1 px-6 rounded-lg bg-rose-500/10 border border-rose-500/30 hover:bg-rose-500/20 text-rose-400 font-mono font-bold transition-all disabled:opacity-30 flex flex-col items-center justify-center gap-1 min-w-[80px]"
                  title="Clear Output & Memory"
                >
                  <Trash2 className="w-5 h-5" />
                  <span className="text-[10px]">CLEAR</span>
                </button>
              )}
            </div>
          </div>
        </GlowingCard>

        {/* View Toggle + Viz Card */}
        <GlowingCard className="flex-1 flex flex-col overflow-hidden bg-black/60">
          {/* Toggle Header */}
          <div className="flex items-center justify-between px-4 py-2 border-b border-panel-border bg-black/40 shrink-0">
            <div className="flex items-center gap-1 bg-black/40 rounded-lg p-1">
              <button
                onClick={() => setProblemSolverState({ activeView: 'swarm' })}
                className={cn(
                  'flex items-center gap-1.5 px-3 py-1.5 rounded-md text-[11px] font-mono font-bold transition-all',
                  view === 'swarm'
                    ? 'bg-cyan-glow/20 text-cyan-glow border border-cyan-glow/30'
                    : 'text-muted-foreground hover:text-foreground'
                )}
              >
                <Network className="w-3 h-3" />
                SWARM VIEW
              </button>
              <button
                onClick={() => setProblemSolverState({ activeView: 'synthesis' })}
                disabled={!synthesis || synthesis.length === 0}
                className={cn(
                  'flex items-center gap-1.5 px-3 py-1.5 rounded-md text-[11px] font-mono font-bold transition-all',
                  view === 'synthesis'
                    ? 'bg-emerald-400/20 text-emerald-400 border border-emerald-400/30'
                    : (synthesis && synthesis.length > 0)
                      ? 'text-muted-foreground hover:text-emerald-400'
                      : 'text-muted-foreground/30 cursor-not-allowed'
                )}
              >
                <Target className="w-3 h-3" />
                SYNTHESIS
                {synthesis && view !== 'synthesis' && (
                  <span className="ml-1 w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
                )}
              </button>
            </div>

            {/* Arrow hint */}
            {synthesis && (
              <div className="flex items-center gap-1 text-[10px] font-mono text-muted-foreground">
                {view === 'swarm' ? (
                  <button
                    onClick={() => setProblemSolverState({ activeView: 'synthesis' })}
                    className="flex items-center gap-1 hover:text-emerald-400 transition-colors"
                  >
                    <span>Mission complete</span>
                    <ArrowRight className="w-3 h-3 text-emerald-400 animate-bounce-x" />
                  </button>
                ) : (
                  <button
                    onClick={() => setProblemSolverState({ activeView: 'swarm' })}
                    className="flex items-center gap-1 hover:text-cyan-glow transition-colors"
                  >
                    <ArrowLeft className="w-3 h-3 text-cyan-glow" />
                    <span>Back to swarm</span>
                  </button>
                )}
              </div>
            )}
          </div>

          {/* Animated Slide Panel */}
          <div className="flex-1 relative overflow-hidden">
            <AnimatePresence mode="wait" initial={false}>
              {view === 'swarm' ? (
                <motion.div
                  key="swarm"
                  initial={{ x: '-100%', opacity: 0 }}
                  animate={{ x: 0, opacity: 1 }}
                  exit={{ x: '-100%', opacity: 0 }}
                  transition={{ type: 'spring', stiffness: 300, damping: 30 }}
                  className="absolute inset-0"
                >
                  <SwarmViz agents={agents} isSolving={isSolving} />
                </motion.div>
              ) : (
                <motion.div
                  key="synthesis"
                  initial={{ x: '100%', opacity: 0 }}
                  animate={{ x: 0, opacity: 1 }}
                  exit={{ x: '100%', opacity: 0 }}
                  transition={{ type: 'spring', stiffness: 300, damping: 30 }}
                  className="absolute inset-0 overflow-y-auto"
                >
                  <SynthesisView synthesis={synthesis || ''} onBack={() => setProblemSolverState({ activeView: 'swarm' })} />
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </GlowingCard>
      </div>

      {/* Right Panel */}
      <div className="lg:col-span-4 flex flex-col gap-4 min-h-0 overflow-hidden">
        {/* Swarm Log */}
        <GlowingCard className="flex-1 flex flex-col overflow-hidden bg-black/40">
          <div className="p-3 border-b border-panel-border flex items-center justify-between shrink-0">
            <div className="flex items-center gap-2">
              <Terminal className="w-3 h-3 text-cyan-glow" />
              <span className="text-[10px] font-mono font-bold">SWARM LOG</span>
            </div>
            <div className="flex gap-1">
              <div className="w-1.5 h-1.5 rounded-full bg-rose-500 animate-pulse" />
              <div className="w-1.5 h-1.5 rounded-full bg-amber-500 animate-pulse delay-75" />
              <div className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse delay-150" />
            </div>
          </div>
          <div ref={scrollRef} className="flex-1 overflow-y-auto p-3 space-y-2 font-mono text-[10px]">
            {problemActivities.length === 0 && (
              <p className="text-muted-foreground italic">Awaiting telemetry...</p>
            )}
            {problemActivities.map((activity) => (
              <motion.div
                key={activity.id}
                initial={{ opacity: 0, x: -5 }}
                animate={{ opacity: 1, x: 0 }}
                className="flex gap-2"
              >
                <span suppressHydrationWarning className="text-[8px] text-muted-foreground opacity-50 shrink-0 pt-0.5">
                  {new Date(activity.timestamp).toLocaleTimeString([], { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                </span>
                <div className="flex-1 min-w-0">
                  <span className={cn('font-bold', activity.color ? `text-${activity.color}-400` : 'text-cyan-glow')}>
                    {activity.agent}:
                  </span>
                  <span className="ml-1.5 text-foreground/80 whitespace-pre-wrap break-words leading-relaxed">
                    {activity.message}
                  </span>
                </div>
              </motion.div>
            ))}
          </div>
        </GlowingCard>

        {/* Status */}
        <GlowingCard className={cn(
          'p-4 transition-colors duration-500 shrink-0',
          isSolving ? 'bg-cyan-glow/5 border-cyan-glow/20' : synthesis ? 'bg-emerald-400/5 border-emerald-400/20' : 'bg-black/20 border-panel-border'
        )}>
          <div className="flex items-center gap-3">
            <div className="relative">
              <Zap className={cn('w-5 h-5', isSolving ? 'text-cyan-glow animate-pulse' : synthesis ? 'text-emerald-400' : 'text-muted-foreground')} />
              {isSolving && <motion.div animate={{ rotate: 360 }} transition={{ repeat: Infinity, duration: 2, ease: 'linear' }} className="absolute -inset-1 border border-cyan-glow/30 rounded-full border-t-transparent" />}
            </div>
            <div className="flex-1 min-w-0">
              <div className="flex justify-between items-end mb-1">
                <span className="text-[9px] font-mono text-cyan-glow font-bold uppercase">Orchestrator</span>
                <span className="text-[9px] font-mono text-muted-foreground">{iteration} / {agents.length} AGENTS</span>
              </div>
              <p className="text-xs font-mono truncate">{statusMsg}</p>
            </div>
          </div>
        </GlowingCard>
      </div>
    </div>
  )
}

// ── Swarm Visualization ──────────────────────────────────────────────────────

function SwarmViz({ agents, isSolving }: { agents: any[]; isSolving: boolean }) {
  return (
    <div className="relative w-full h-full flex items-center justify-center">
      <div className="absolute inset-0 grid-pattern opacity-10 pointer-events-none" />

      <svg className="absolute inset-0 w-full h-full pointer-events-none">
        {agents.map((agent, i) => {
          const isInner = i < 6
          const ringSize = isInner ? 28 : 42
          const count = isInner ? 6 : 10
          const index = isInner ? i : i - 6
          const angle = (index / count) * 2 * Math.PI - Math.PI / 2
          const x = 50 + ringSize * Math.cos(angle)
          const y = 50 + ringSize * Math.sin(angle)
          const active = agent.status !== 'idle'
          return (
            <motion.line
              key={`line-${agent.id}`}
              x1="50%" y1="50%"
              x2={`${x}%`} y2={`${y}%`}
              stroke={active ? 'rgba(6,182,212,0.6)' : 'rgba(255,255,255,0.05)'}
              strokeWidth={active ? 1.5 : 1}
              initial={{ pathLength: 0 }}
              animate={{ pathLength: active ? 1 : 0 }}
            />
          )
        })}
      </svg>

      {agents.map((agent, i) => {
        const isInner = i < 6
        const ringSize = isInner ? 28 : 42
        const count = isInner ? 6 : 10
        const index = isInner ? i : i - 6
        const angle = (index / count) * 2 * Math.PI - Math.PI / 2
        const x = 50 + ringSize * Math.cos(angle)
        const y = 50 + ringSize * Math.sin(angle)
        const isWorking = agent.status === 'working' || agent.status === 'thinking'
        const isDone = agent.status === 'complete'

        return (
          <motion.div
            key={agent.id}
            className="absolute -translate-x-1/2 -translate-y-1/2 flex flex-col items-center"
            style={{ left: `${x}%`, top: `${y}%` }}
          >
            <motion.div
              animate={{
                scale: isWorking ? [1, 1.15, 1] : 1,
                borderColor: isWorking ? 'rgba(6,182,212,0.8)' : isDone ? 'rgba(52,211,153,0.8)' : 'rgba(255,255,255,0.1)'
              }}
              transition={{ repeat: isWorking ? Infinity : 0, duration: 1.5 }}
              className={cn(
                'w-10 h-10 rounded-full border bg-background flex items-center justify-center text-lg z-10 transition-shadow duration-500',
                isWorking && 'shadow-[0_0_15px_rgba(6,182,212,0.4)]',
                isDone && 'shadow-[0_0_10px_rgba(52,211,153,0.3)]'
              )}
            >
              {agent.icon}
              {isDone && <CheckCircle2 className="absolute -top-1 -right-1 w-4 h-4 text-emerald-400 bg-background rounded-full" />}
            </motion.div>
            <span className={cn(
              'mt-1 text-[8px] font-mono font-bold px-1.5 py-0.5 rounded border transition-colors',
              isWorking ? 'bg-cyan-glow/20 border-cyan-glow/40 text-cyan-glow' :
              isDone ? 'bg-emerald-400/20 border-emerald-400/40 text-emerald-400' :
              'bg-black/60 border-panel-border text-muted-foreground'
            )}>
              {agent.name.split(' ')[0]}
            </span>
          </motion.div>
        )
      })}

      {/* Central Node */}
      <div className="relative z-20">
        <motion.div
          animate={{ scale: isSolving ? [1, 1.05, 1] : 1 }}
          transition={{ repeat: Infinity, duration: 3 }}
          className="w-20 h-20 rounded-full border-2 border-cyan-glow bg-black/80 flex flex-col items-center justify-center shadow-[0_0_30px_rgba(6,182,212,0.2)]"
        >
          <Brain className="w-8 h-8 text-cyan-glow" />
          <span className="text-[10px] font-mono font-bold text-cyan-glow mt-1">ARIA</span>
        </motion.div>
      </div>
    </div>
  )
}

// ── Synthesis View ───────────────────────────────────────────────────────────

function SynthesisView({ synthesis, onBack }: { synthesis: string | null; onBack: () => void }) {
  if (!synthesis) return (
    <div className="flex items-center justify-center h-full text-muted-foreground font-mono text-sm">
      No synthesis yet — run a mission first.
    </div>
  )

  return (
    <div className="min-h-full flex flex-col">
      {/* Synthesis header */}
      <div className="sticky top-0 z-10 p-4 border-b border-panel-border bg-black/80 backdrop-blur-xl flex items-center gap-3">
        <Target className="w-5 h-5 text-emerald-400 shrink-0" />
        <h4 className="text-sm font-mono font-bold text-emerald-400 uppercase tracking-wider">
          MISSION SYNTHESIS — EXECUTIVE BRIEFING
        </h4>
      </div>

      {/* Markdown content */}
      <div className="flex-1 overflow-y-auto min-h-0 p-8">
        <div className="max-w-4xl mx-auto prose prose-invert prose-sm sm:prose-base prose-headings:font-mono prose-headings:text-emerald-400 prose-strong:text-foreground prose-p:text-foreground/90 prose-li:text-foreground/80 prose-h2:border-b prose-h2:border-panel-border prose-h2:pb-2">
          <ReactMarkdown>{synthesis}</ReactMarkdown>
        </div>
      </div>

      {/* Back button */}
      <div className="sticky bottom-0 p-4 border-t border-panel-border bg-black/80 backdrop-blur-xl flex justify-center">
        <button
          onClick={onBack}
          className="flex items-center gap-2 px-8 py-2 bg-cyan-glow/10 border border-cyan-glow/30 hover:bg-cyan-glow/20 text-cyan-glow font-mono text-xs font-bold rounded transition-all"
        >
          <ArrowLeft className="w-3 h-3" />
          BACK TO SWARM
        </button>
      </div>
    </div>
  )
}
