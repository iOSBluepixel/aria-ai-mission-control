'use client'

import { useMissionStore } from '@/stores/mission-store'
import { GlowingCard } from '@/components/shared/GlowingCard'
import { motion, AnimatePresence } from 'framer-motion'
import { Code, Layout, Bug, Rocket, Folder, Play, Loader2, FileCode, Terminal, GitBranch, AlertTriangle, Trash2 } from 'lucide-react'
import { useState, useEffect, useMemo, useRef, useCallback } from 'react'
import { cn } from '@/lib/utils'
import { FileTreeViewer } from './FileTreeViewer'
import { getGlowColor } from '@/lib/colors'

export function CodeGeneratorDashboard() {
  const {
    currentMission, activities, codeGenFiles, clearCodeGenFiles,
    setCurrentMission, backendStatus,
    codeGenLogs, addCodeGenLog, clearCodeGenLogs, setCodeGenLogSessionId, codeGenLogSessionId,
  } = useMissionStore()
  const [prompt, setPrompt] = useState('')
  const [isGenerating, setIsGenerating] = useState(false)
  const [files, setFiles] = useState<string[]>([])
  const [viewMode, setViewMode] = useState<'logs' | 'files' | 'preview'>('logs')
  // agentStatuses: track per-agent progress for parallel visualization
  const [agentStatuses, setAgentStatuses] = useState<Record<string, { status: 'idle'|'active'|'done'|'error', lastMsg: string, fileCount: number }>>({}
  )
  const logEndRef = useRef<HTMLDivElement>(null)
  const hasAutoSwitchedRef = useRef(false)
  const lastActivityCountRef = useRef(0)

  const handleClearMemory = useCallback(() => {
    setPrompt('')
    setIsGenerating(false)
    setFiles([])
    setViewMode('logs')
    clearCodeGenLogs()        // wipe store-based logs
    clearCodeGenFiles()
    setCurrentMission(null)
    setCodeGenLogSessionId(null)
    setAgentStatuses({})
    hasAutoSwitchedRef.current = false
    // Point ref to current activities.length so ONLY future new activities are ingested
    lastActivityCountRef.current = useMissionStore.getState().activities.length
  }, [clearCodeGenFiles, clearCodeGenLogs, setCurrentMission, setCodeGenLogSessionId])

  const steps = [
    { id: 'design', label: 'UI/UX DESIGN', icon: <Layout className="w-4 h-4" />, color: 'violet' },
    { id: 'logic', label: 'CORE LOGIC', icon: <Code className="w-4 h-4" />, color: 'cyan' },
    { id: 'qa', label: 'QA & TEST', icon: <Bug className="w-4 h-4" />, color: 'emerald' },
    { id: 'build', label: 'DEPLOYMENT', icon: <Rocket className="w-4 h-4" />, color: 'amber' },
  ]

  const codeMission = currentMission?.mission_type === 'code_gen' ? currentMission : null
  const missionStatus = codeMission?.status ?? 'idle'
  const missionError = missionStatus === 'error' ? codeMission?.error : null
  const projectPlan = codeMission?.plan ?? null
  const previewUrl   = codeMission?.preview_url  as string | undefined
  const backendUrl   = codeMission?.backend_url   as string | undefined
  const frontendUrl  = codeMission?.frontend_url  as string | undefined
  const outputDir    = codeMission?.output_dir    as string | undefined
  const validation   = codeMission?.validation    as { py_ok: number; py_errors: number } | undefined
  const fileCount = Object.keys(codeGenFiles).length
  const workspaceFiles = fileCount > 0 ? Object.keys(codeGenFiles) : files
  const isBackendGenerating = missionStatus === 'started' || missionStatus === 'running'
  const isBusy = isGenerating || isBackendGenerating
  const activeStep = useMemo(() => {
    if (!codeMission) return 0
    const completedTasks = Object.values(codeMission.tasks || {}).filter((t: any) => t.status === 'completed').length
    if (missionStatus === 'complete') return steps.length
    if (missionStatus === 'error') return Math.max(0, completedTasks)
    return Math.min(steps.length - 1, completedTasks)
  }, [codeMission, missionStatus])

  const runSimulation = useCallback(async (userPrompt: string, missionId: string) => {
    const { addActivity, addCodeGenFile } = useMissionStore.getState()
    
    addActivity({
      id: `sim-start-${Date.now()}`,
      timestamp: Date.now(),
      agent: 'ORCHESTRATOR',
      type: 'system',
      message: `Local Orchestration Engine starting for: "${userPrompt.slice(0, 60)}..."`,
      color: 'cyan',
      missionType: 'code_gen'
    })

    // Phase 1: Architecture
    await new Promise(r => setTimeout(r, 1000))
    setCurrentMission({
      mission_id: missionId,
      status: 'running',
      plan: {
        project_name: 'Simulated ERP System',
        project_type: 'Full Stack Dashboard',
        tech_stack: ['Next.js', 'FastAPI', 'TailwindCSS'],
        module_count: 3
      },
      tasks: {
        task0: { status: 'completed' },
        task1: { status: 'in_progress' },
        task2: { status: 'waiting' },
        task3: { status: 'waiting' },
      }
    })
    addActivity({
      id: `sim-arch-${Date.now()}`,
      timestamp: Date.now(),
      agent: 'CTO_ARCH',
      type: 'thought',
      message: 'Decomposing project into modular services: Auth, Data, and Analytics.',
      color: 'violet',
      missionType: 'code_gen'
    })

    // Phase 2: Generation
    const modules = ['Authentication', 'Dashboard_UI', 'Analytics_Engine']
    for (const mod of modules) {
      await new Promise(r => setTimeout(r, 1500))
      const path = `src/${mod.toLowerCase()}.tsx`
      const content = `// Simulated code for ${mod}\nexport const ${mod} = () => {\n  return <div>${mod} Component</div>\n}`
      addCodeGenFile(path, content)
      addActivity({
        id: `sim-gen-${mod}-${Date.now()}`,
        timestamp: Date.now(),
        agent: 'WEB_ENG',
        type: 'action',
        message: `Generated module: ${path}`,
        color: 'emerald',
        missionType: 'code_gen'
      })
    }

    setCurrentMission({
      mission_id: missionId,
      tasks: {
        task0: { status: 'completed' },
        task1: { status: 'completed' },
        task2: { status: 'in_progress' },
        task3: { status: 'waiting' },
      }
    })

    // Phase 3: QA
    await new Promise(r => setTimeout(r, 1000))
    addActivity({
      id: `sim-qa-${Date.now()}`,
      timestamp: Date.now(),
      agent: 'QA_TEST',
      type: 'thought',
      message: 'Running linting and unit tests on generated modules. All tests passed.',
      color: 'amber',
      missionType: 'code_gen'
    })

    setCurrentMission({
      mission_id: missionId,
      tasks: {
        task0: { status: 'completed' },
        task1: { status: 'completed' },
        task2: { status: 'completed' },
        task3: { status: 'in_progress' },
      }
    })

    // Phase 4: Complete
    await new Promise(r => setTimeout(r, 800))
    addActivity({
      id: `sim-done-${Date.now()}`,
      timestamp: Date.now(),
      agent: 'SYSTEM',
      type: 'system',
      message: 'Simulation complete. Mission files available in the tree.',
      color: 'cyan',
      missionType: 'code_gen'
    })

    setCurrentMission({
      mission_id: missionId,
      status: 'complete',
      tasks: {
        task0: { status: 'completed' },
        task1: { status: 'completed' },
        task2: { status: 'completed' },
        task3: { status: 'completed' },
      }
    })
    setIsGenerating(false)
  }, [setCurrentMission])

  
  const handleSkip = async () => {
    if (!currentMission?.mission_id) return
    try {
      await fetch(`/api/ai/mission/${currentMission.mission_id}/skip`, { method: 'POST' })
      useMissionStore.getState().addActivity({
        id: `codegen-skip-${Date.now()}`,
        timestamp: Date.now(),
        agent: 'SYSTEM',
        type: 'system',
        message: '⚡ Manual skip requested: Cancelling current model inference...',
        color: 'amber',
        missionType: 'code_gen'
      })
    } catch (err) {
      console.error("Failed to skip:", err)
    }
  }

  const handleGenerate = () => {
    if (!prompt.trim()) return
    setIsGenerating(true)
    setFiles([])
    setViewMode('logs')
    clearCodeGenFiles()
    hasAutoSwitchedRef.current = false

    const missionId = `client-code-${Date.now()}`
    setCurrentMission({
      mission_id: missionId,
      mission_type: 'code_gen',
      status: 'started',
      description: prompt.slice(0, 200),
      tasks: {
        task0: { status: 'in_progress' },
        task1: { status: 'waiting' },
        task2: { status: 'waiting' },
        task3: { status: 'waiting' },
      },
    })

    const ws = (window as any).wsService
    if (ws && ws.readyState !== WebSocket.CLOSED) {
      try {
        ws.send({
          type: 'start_code_gen',
          prompt: prompt
        })
        useMissionStore.getState().addActivity({
          id: `codegen-dispatch-${Date.now()}`,
          timestamp: Date.now(),
          agent: 'ORCHESTRATOR',
          type: 'system',
          message: ws.readyState === WebSocket.OPEN
            ? 'Build request sent to the real backend orchestrator.'
            : 'WebSocket is still connecting; build request queued for the real backend orchestrator.',
          color: 'cyan',
          missionType: 'code_gen'
        })
      } catch (err) {
        console.error('Failed to send WS command:', err)
        const message = err instanceof Error ? err.message : 'Failed to send WebSocket command.'
        useMissionStore.getState().addActivity({
          id: `codegen-ws-send-error-${Date.now()}`,
          timestamp: Date.now(),
          agent: 'SYSTEM',
          type: 'system',
          message,
          color: 'rose',
          missionType: 'code_gen'
        })
        setCurrentMission({
          mission_id: missionId,
          mission_type: 'code_gen',
          status: 'error',
          error: message,
          tasks: {},
        })
        setIsGenerating(false)
      }
    } else {
      const stateLabel = ws?.readyState === WebSocket.CLOSING ? 'closing' : ws?.readyState === WebSocket.CLOSED ? 'closed' : 'missing'
      const message = `WebSocket is ${stateLabel} — switching to simulation mode.`
      useMissionStore.getState().addActivity({
        id: `codegen-ws-fallback-${Date.now()}`,
        timestamp: Date.now(),
        agent: 'SYSTEM',
        type: 'system',
        message,
        color: 'amber',
        missionType: 'code_gen'
      })
      runSimulation(prompt, missionId)
    }
  }

  // Append NEW activities to codeGenLogs (store-based, persists across remounts)
  useEffect(() => {
    if (activities.length > lastActivityCountRef.current) {
      const newCount = activities.length - lastActivityCountRef.current
      const newOnes = activities.slice(0, newCount)
        .reverse()
        .filter(act => act.missionType === 'code_gen')
      newOnes.forEach(act => addCodeGenLog(act))
      lastActivityCountRef.current = activities.length

      // Update per-agent status for parallel visualization
      newOnes.forEach(act => {
        if (!act.agent || act.agent === 'SYSTEM') return
        setAgentStatuses(prev => {
          const cur = prev[act.agent] || { status: 'idle', lastMsg: '', fileCount: 0 }
          const isError = act.type === 'system' && (act.message?.includes('✗') || act.message?.includes('ERROR'))
          const isDone = act.message?.includes('Written:') || act.message?.includes('✓ All')
          const isFile = act.message?.startsWith('✓ Written:')
          return {
            ...prev,
            [act.agent]: {
              status: isError ? 'error' : isDone ? 'done' : 'active',
              lastMsg: act.message?.slice(0, 80) ?? '',
              fileCount: cur.fileCount + (isFile ? 1 : 0),
            }
          }
        })
      })
    }
  }, [activities, addCodeGenLog])

  useEffect(() => {
    if (fileCount > 0 && viewMode === 'logs' && !hasAutoSwitchedRef.current) {
      hasAutoSwitchedRef.current = true
      queueMicrotask(() => setViewMode('files'))
    }
    if (missionStatus === 'complete' || missionStatus === 'error') {
      queueMicrotask(() => setIsGenerating(false))
    }
  }, [fileCount, missionStatus, viewMode])

  // Auto-scroll logs
  useEffect(() => {
    if (logEndRef.current) {
      logEndRef.current.scrollIntoView({ behavior: 'smooth' })
    }
  }, [codeGenLogs])

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 min-h-[calc(100vh-180px)]">
      {/* Left Panel: Input & Pipeline */}
      <div className="lg:col-span-4 flex flex-col gap-6">
        {backendStatus?.ollama?.health === 'unhealthy' && (
          <motion.div
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center gap-3 text-amber-500"
          >
            <AlertTriangle className="w-5 h-5 shrink-0" />
            <div className="text-[11px] font-mono leading-tight">
              <p className="font-bold uppercase mb-1">
                {!(window as any).wsService || (window as any).wsService.readyState !== WebSocket.OPEN ? 'Full Offline Mode' : 'Ollama Offline'}
              </p>
              <p className="opacity-80">
                {!(window as any).wsService || (window as any).wsService.readyState !== WebSocket.OPEN 
                  ? 'Backend disconnected. Using local simulation engine.'
                  : 'Local LLM not detected. Running in Simulation Mode with pre-defined plans.'
                }
              </p>
            </div>
          </motion.div>
        )}
        <GlowingCard className="p-6">
          <div className="flex flex-col gap-4">
            <h3 className="text-xs font-mono font-bold text-muted-foreground uppercase">Project Architect</h3>
            <textarea
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="Describe the application you want to build (e.g., 'A modern CRM with real-time analytics')..."
              className="bg-background border border-panel-border rounded-lg p-4 font-mono text-sm focus:outline-none focus:border-cyan-glow transition-colors resize-none h-32"
            />
            <div className="flex gap-3">
              <button
                onClick={handleGenerate}
                disabled={isBusy || !prompt.trim()}
                className="flex-1 py-4 rounded-lg bg-cyan-glow/20 border border-cyan-glow/40 hover:bg-cyan-glow/30 text-cyan-glow font-mono font-bold transition-all disabled:opacity-50 flex items-center justify-center gap-2"
              >
                {isBusy ? <Loader2 className="w-5 h-5 animate-spin" /> : <Play className="w-5 h-5" />}
                <span>{isBusy ? 'ORCHESTRATING' : 'INITIALIZE BUILD'}</span>
              </button>
              {(prompt || codeMission || workspaceFiles.length > 0) && (
                <button
                  onClick={handleClearMemory}
                  disabled={isBusy}
                  className="px-4 py-4 rounded-lg bg-rose-500/10 border border-rose-500/30 hover:bg-rose-500/20 text-rose-400 font-mono font-bold transition-all disabled:opacity-50 flex items-center justify-center gap-2"
                  title="Clear Output & Memory"
                >
                  <Trash2 className="w-5 h-5" />
                  <span className="hidden sm:inline">CLEAR</span>
                </button>
              )}

              {isGenerating && (
                <button
                  onClick={handleSkip}
                  className="px-4 py-4 rounded-lg bg-amber-500/10 border border-amber-500/30 hover:bg-amber-500/20 text-amber-400 font-mono font-bold transition-all flex items-center justify-center gap-2"
                  title="Skip slow model and retry with faster fallback"
                >
                  ⚡ SKIP
                </button>
              )}

            </div>
          </div>
        </GlowingCard>

        {/* Pipeline Viz */}
        <GlowingCard className="flex-1 p-6 flex flex-col">
          <h3 className="text-xs font-mono font-bold text-muted-foreground uppercase mb-6">Build Pipeline</h3>
          <div className="space-y-4 flex-1">
            {steps.map((step, i) => {
              const glow = getGlowColor(step.color)
              return (
                <div key={step.id} className="relative">
                  <div className={cn(
                    "flex items-center gap-4 p-4 rounded-xl border transition-all duration-500",
                    activeStep > i ? `${glow.bgMuted} ${glow.borderMuted} ${glow.text}` :
                      activeStep === i && isBusy ? `${glow.border} animate-pulse` :
                    "border-panel-border text-muted-foreground"
                  )}>
                    <div className={cn(
                      "w-10 h-10 rounded-lg flex items-center justify-center bg-background border",
                      activeStep >= i ? `${glow.border} shadow-lg` : "border-panel-border"
                    )}>
                      {step.icon}
                    </div>
                    <div className="flex-1">
                      <p className="text-xs font-mono font-bold">{step.label}</p>
                      <p className="text-[10px] font-mono opacity-60">
                        {activeStep > i ? 'Completed' : activeStep === i && isBusy ? 'In Progress...' : 'Waiting...'}
                      </p>
                    </div>
                    {activeStep > i && <div className="w-2 h-2 rounded-full bg-emerald-glow shadow-[0_0_8px_rgba(16,185,129,0.5)]" />}
                  </div>
                  {i < steps.length - 1 && (
                    <div className={cn(
                      "absolute left-9 top-14 w-0.5 h-4 -translate-x-1/2 transition-colors duration-500",
                      activeStep > i ? `${glow.borderSubtle}` : "bg-panel-border"
                    )} />
                  )}
                </div>
              )
            })}
          </div>
          
          <div className="mt-6 pt-6 border-t border-panel-border">
             <div className="flex justify-between items-center text-[10px] font-mono text-muted-foreground mb-2">
                <span>TOTAL PROGRESS</span>
                <span>{Math.round((activeStep / steps.length) * 100)}%</span>
             </div>
             <div className="w-full h-1 bg-panel-border rounded-full overflow-hidden">
                <motion.div 
                  initial={{ width: 0 }}
                  animate={{ width: `${(activeStep / steps.length) * 100}%` }}
                  className="h-full bg-cyan-glow"
                />
             </div>
          </div>
        </GlowingCard>
      </div>

      {/* Right Panel: File Explorer & Preview */}
      <div className="lg:col-span-8 flex flex-col gap-6">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 h-full">
          {/* File Explorer */}
          <GlowingCard className="lg:col-span-1 flex flex-col overflow-hidden">
            <div className="p-4 border-b border-panel-border flex items-center gap-2">
              <Folder className="w-4 h-4 text-amber-glow" />
              <span className="text-xs font-mono font-bold uppercase tracking-widest">Workspace</span>
            </div>
            <div className="flex-1 overflow-y-auto p-2">
              <AnimatePresence>
                {workspaceFiles.map((file, i) => (
                  <motion.div
                    key={file}
                    initial={{ x: -20, opacity: 0 }}
                    animate={{ x: 0, opacity: 1 }}
                    transition={{ delay: i * 0.1 }}
                    className="flex items-center gap-2 p-2 rounded hover:bg-white/5 cursor-pointer group"
                  >
                    <FileCode className="w-3 h-3 text-cyan-glow/60" />
                    <span className="text-[11px] font-mono text-foreground/80 group-hover:text-foreground transition-colors">{file}</span>
                  </motion.div>
                ))}
              </AnimatePresence>
              {workspaceFiles.length === 0 && (
                <div className="h-full flex items-center justify-center text-[10px] font-mono text-muted-foreground italic p-8 text-center">
                  Real generated files will appear here as agents finish them.
                </div>
              )}
            </div>
          </GlowingCard>

          {/* Preview Window */}
          <GlowingCard className="lg:col-span-2 flex flex-col overflow-hidden">
            <div className="p-4 border-b border-panel-border flex items-center justify-between">
              <div className="flex items-center gap-4">
                <div className="flex gap-1.5 mr-2">
                  <div className="w-2.5 h-2.5 rounded-full bg-red-500/20 border border-red-500/40" />
                  <div className="w-2.5 h-2.5 rounded-full bg-amber-500/20 border border-amber-500/40" />
                  <div className="w-2.5 h-2.5 rounded-full bg-emerald-500/20 border border-emerald-500/40" />
                </div>
                
                {/* View Switcher */}
                <div className="flex items-center gap-1 bg-black/40 rounded-lg p-1 border border-panel-border">
                  <button
                    onClick={() => setViewMode('logs')}
                    className={cn(
                      "px-3 py-1 rounded text-[10px] font-mono font-bold transition-all",
                      viewMode === 'logs' ? "bg-cyan-glow/20 text-cyan-glow border border-cyan-glow/30 shadow-[0_0_10px_rgba(6,182,212,0.1)]" : "text-muted-foreground hover:text-foreground"
                    )}
                  >
                    BUILD LOGS
                  </button>
                  {/* LIVE PREVIEW — opens backend in iframe if available, else external link */}
                  {previewUrl ? (
                    <div className="flex items-center gap-1">
                      <button
                        onClick={() => setViewMode('preview')}
                        className={cn(
                          "px-3 py-1 rounded text-[10px] font-mono font-bold transition-all",
                          viewMode === 'preview'
                            ? "bg-emerald-400/20 text-emerald-400 border border-emerald-400/30 shadow-[0_0_10px_rgba(52,211,153,0.1)]"
                            : "text-emerald-400/70 hover:text-emerald-400"
                        )}
                      >
                        LIVE PREVIEW
                      </button>
                      <a
                        href={previewUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="px-1.5 py-1 rounded text-[9px] font-mono text-emerald-400/60 hover:text-emerald-400 transition-all"
                        title={`Open ${previewUrl} in new tab`}
                      >
                        ↗
                      </a>
                    </div>
                  ) : (
                    <button
                      disabled
                      className="px-3 py-1 rounded text-[10px] font-mono font-bold text-muted-foreground/30 cursor-not-allowed"
                    >
                      LIVE PREVIEW
                    </button>
                  )}
                  <button 
                    onClick={() => setViewMode('files')}
                    className={cn(
                      "px-3 py-1 rounded text-[10px] font-mono font-bold transition-all flex items-center gap-1",
                      viewMode === 'files' ? "bg-amber-400/20 text-amber-400 border border-amber-400/30 shadow-[0_0_10px_rgba(251,191,36,0.1)]" : "text-muted-foreground hover:text-foreground"
                    )}
                  >
                    <GitBranch className="w-2.5 h-2.5" />
                    FILE TREE
                    {Object.keys(codeGenFiles).length > 0 && (
                      <span className="ml-1 px-1 py-0.5 text-[8px] bg-amber-400/20 text-amber-400 rounded">{Object.keys(codeGenFiles).length}</span>
                    )}
                  </button>
                </div>
              </div>

              <div className="flex items-center gap-2">
                 <div className={cn(
                   "w-2 h-2 rounded-full",
                   missionStatus === 'error' ? "bg-rose-500" : activeStep >= 4 ? "bg-emerald-500" : "bg-amber-500 animate-pulse"
                 )} />
                 <span className="text-[10px] font-mono font-bold uppercase">
                   {missionStatus === 'error' ? 'Failed' : activeStep >= 4 ? 'Generated' : 'Building'}
                 </span>
              </div>
            </div>

            <div className="flex-1 bg-white relative">
               <AnimatePresence mode="wait">
                 {viewMode === 'files' ? (
                   <motion.div
                     key="files"
                     initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
                     className="absolute inset-0"
                   >
                     <FileTreeViewer
                       files={codeGenFiles}
                       isGenerating={isBusy}
                       projectName={projectPlan?.project_name}
                     />
                   </motion.div>
                 ) : viewMode === 'logs' ? (
                   <motion.div 
                     key="logs"
                     initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
                     className="absolute inset-0 bg-black/95 flex flex-col overflow-hidden"
                   >
                      {/* Header Status */}
                      <div className="p-6 flex items-center justify-between border-b border-white/5 bg-white/5">
                         <div className="flex items-center gap-4">
                            <div className={cn(
                              "w-10 h-10 rounded-full border-2 flex items-center justify-center transition-all",
                              activeStep >= 4 ? "border-emerald-400/40 text-emerald-400" : "border-cyan-glow/20 border-t-cyan-glow animate-spin text-cyan-glow"
                            )}>
                               {missionStatus === 'error' ? <AlertTriangle className="w-5 h-5 text-rose-400" /> : activeStep >= 4 ? <Rocket className="w-5 h-5" /> : <Terminal className="w-5 h-5" />}
                            </div>
                            <div>
                               <h4 className="text-sm font-mono font-bold text-white uppercase tracking-wider">
                                 {missionStatus === 'error' ? 'Generation Failed' : activeStep >= 4 ? 'Code Generated' : 'Orchestrator Running'}
                               </h4>
                               <p className="text-[10px] font-mono text-muted-foreground">
                                 {missionError ?? (previewUrl ? 'Preview URL available' : `Pipeline stage: ${steps[activeStep]?.label || 'INITIALIZING'}`)}
                               </p>
                            </div>
                         </div>
                         <div className="text-[10px] font-mono text-cyan-glow bg-cyan-glow/10 px-3 py-1 rounded border border-cyan-glow/20 animate-pulse">
                            LIVE AGENT TELEMETRY
                         </div>
                      </div>

                      {/* Parallel Agent Status Grid */}
                      {Object.keys(agentStatuses).length > 0 && (
                        <div className="px-4 pt-3 pb-2 grid grid-cols-2 gap-1.5 border-b border-white/5 shrink-0">
                          {Object.entries(agentStatuses).map(([agent, state]) => {
                            const glow = getGlowColor(
                              agent.includes('BACKEND') ? 'cyan' :
                              agent.includes('FRONTEND') ? 'emerald' :
                              agent.includes('DB') ? 'amber' :
                              agent.includes('AUTH') ? 'rose' : 'violet'
                            )
                            return (
                              <div key={agent} className={cn(
                                "flex items-center gap-2 px-2 py-1.5 rounded-lg border text-[9px] font-mono transition-all duration-300",
                                state.status === 'active' ? `${glow.bgSubtle} ${glow.borderSubtle}` :
                                state.status === 'done' ? 'bg-emerald-glow/5 border-emerald-glow/20' :
                                state.status === 'error' ? 'bg-rose-glow/5 border-rose-glow/20' :
                                'border-panel-border/40'
                              )}>
                                <div className={cn(
                                  'w-1.5 h-1.5 rounded-full shrink-0',
                                  state.status === 'active' ? `${glow.bg} animate-pulse` :
                                  state.status === 'done' ? 'bg-emerald-glow' :
                                  state.status === 'error' ? 'bg-rose-glow' : 'bg-white/20'
                                )} />
                                <div className="flex-1 min-w-0">
                                  <div className={cn('font-bold uppercase truncate text-[8px]', state.status === 'done' ? 'text-emerald-glow' : state.status === 'error' ? 'text-rose-glow' : glow.text)}>
                                    {agent.split(' ')[0]}
                                  </div>
                                  <div className="text-white/25 truncate">{state.lastMsg || 'Initializing...'}</div>
                                </div>
                                {state.fileCount > 0 && (
                                  <span className={cn('shrink-0 px-1 py-0.5 rounded text-[8px]', glow.bgMuted, glow.text)}>
                                    {state.fileCount}f
                                  </span>
                                )}
                              </div>
                            )
                          })}
                        </div>
                      )}

                      {/* Agent Logs */}
                      <div className="flex-1 overflow-y-auto p-6 font-mono text-[11px] space-y-2 custom-scrollbar">
                         {codeGenLogs.length === 0 ? (
                            <div className="h-full flex items-center justify-center text-muted-foreground/40 italic text-center p-8">
                               Connecting to agent swarm telemetry...<br/>
                               Waiting for build initialization.
                            </div>
                         ) : (
                            codeGenLogs.map((activity) => (
                               <motion.div
                                  key={activity.id}
                                  initial={{ opacity: 0, x: -10 }}
                                  animate={{ opacity: 1, x: 0 }}
                                  transition={{ duration: 0.15 }}
                                  className="flex gap-3 leading-relaxed"
                               >
                                  <span suppressHydrationWarning className="text-white/20 shrink-0">
                                     {new Date(activity.timestamp).toLocaleTimeString([], { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                                  </span>
                                  <div className="flex-1">
                                     <span className={cn(
                                         "font-bold uppercase tracking-tight",
                                         getGlowColor(activity.color || 'cyan').text
                                      )}>
                                        {activity.agent}:
                                     </span>
                                     <span className="ml-2 text-white/80">
                                        {activity.message}
                                     </span>
                                  </div>
                               </motion.div>
                            ))
                         )}
                         <div ref={logEndRef} />
                      </div>
                   </motion.div>
                 ) : (
                   <motion.div
                     key="preview"
                     initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
                     className="absolute inset-0"
                   >
                     {previewUrl ? (
                       <iframe
                         src={previewUrl}
                         className="w-full h-full border-none"
                         title="App Preview"
                       />
                     ) : (
                       <div className="w-full h-full bg-black/95 overflow-y-auto p-8 space-y-5 font-mono text-[11px]">
                         <div className="flex items-center gap-3 mb-2">
                           <Rocket className="w-5 h-5 text-emerald-400" />
                           <h3 className="text-sm font-bold uppercase tracking-widest text-white">Deploy Report</h3>
                         </div>

                         {outputDir && (
                           <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30">
                             <p className="text-emerald-400 font-bold uppercase text-[9px] tracking-widest mb-2">📁 Output Directory</p>
                             <p className="text-white/90 break-all">{outputDir}</p>
                             <p className="text-white/40 mt-1 text-[10px]">All generated files are written here. Open in your editor to inspect.</p>
                           </div>
                         )}

                         {backendUrl && (
                           <div className="p-4 rounded-xl bg-cyan-500/10 border border-cyan-500/30">
                             <p className="text-cyan-400 font-bold uppercase text-[9px] tracking-widest mb-2">🚀 Backend Server</p>
                             <div className="flex items-center gap-3 flex-wrap">
                               <span className="text-white/90">{backendUrl}</span>
                               <a href={backendUrl} target="_blank" rel="noopener noreferrer"
                                 className="px-2 py-0.5 bg-cyan-500/20 text-cyan-400 rounded text-[9px] hover:bg-cyan-500/40 transition-all">
                                 OPEN ↗
                               </a>
                               <a href={`${backendUrl}/docs`} target="_blank" rel="noopener noreferrer"
                                 className="px-2 py-0.5 bg-cyan-500/10 text-cyan-400/70 rounded text-[9px] hover:bg-cyan-500/30 transition-all">
                                 API DOCS ↗
                               </a>
                             </div>
                           </div>
                         )}

                         {frontendUrl && (
                            <div className="p-4 rounded-xl bg-violet-500/10 border border-violet-500/30">
                              <p className="text-violet-400 font-bold uppercase text-[9px] tracking-widest mb-2">🌐 Frontend Server</p>
                              <div className="flex items-center gap-3 flex-wrap">
                                <span className="text-white/90">{frontendUrl}</span>
                                <a href={frontendUrl} target="_blank" rel="noopener noreferrer"
                                  className="px-2 py-0.5 bg-violet-500/20 text-violet-400 rounded text-[9px] hover:bg-violet-500/40 transition-all">
                                  OPEN FRONTEND ↗
                                </a>
                              </div>
                              <p className="text-white/40 mt-2 text-[10px]">
                                Next.js frontend has been successfully compiled and started automatically in the background.
                              </p>
                            </div>
                         )}

                         {validation && (
                           <div className={`p-4 rounded-xl border ${
                             validation.py_errors === 0
                               ? 'bg-emerald-500/10 border-emerald-500/30'
                               : 'bg-amber-500/10 border-amber-500/30'
                           }`}>
                             <p className={`font-bold uppercase text-[9px] tracking-widest mb-2 ${
                               validation.py_errors === 0 ? 'text-emerald-400' : 'text-amber-400'
                             }`}>🐍 Python Syntax Validation</p>
                             <p className="text-white/80">
                               {validation.py_ok} file(s) passed &nbsp;·&nbsp;
                               <span className={validation.py_errors > 0 ? 'text-rose-400' : 'text-emerald-400'}>
                                 {validation.py_errors} error(s)
                               </span>
                             </p>
                           </div>
                         )}

                         {!outputDir && !backendUrl && !frontendUrl && (
                           <div className="p-6 text-center text-white/30 italic">
                             Deploy phase has not completed yet — results appear here after generation finishes.
                           </div>
                         )}
                       </div>
                     )}
                   </motion.div>
                 )}
               </AnimatePresence>
            </div>
          </GlowingCard>
        </div>
      </div>
    </div>
  )
}
