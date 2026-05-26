'use client'

import React, { useState, useEffect, useRef } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  Mic, Music, Image as ImageIcon, Terminal, Zap, Shield, 
  Cpu, Database, Wifi, WifiOff, Download, Play, Trash2, 
  Layers, HardDrive, BarChart3, Activity, Clock, Maximize2
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { useMissionStore } from '@/stores/mission-store'

type DemoTab = 'music' | 'voice' | 'image'

export function ModelsDemoDashboard() {
  const { metrics, agents } = useMissionStore()
  const [activeTab, setActiveTab] = useState<DemoTab>('voice')
  const [prompt, setPrompt] = useState('')
  const [isGenerating, setIsGenerating] = useState(false)
  const [logs, setLogs] = useState<Array<{ time: string, msg: string, type: 'info' | 'success' | 'error' | 'model' }>>([
    { time: new Date().toLocaleTimeString(), msg: '✅ Mission Control: Local AI Demo Suite ready.', type: 'success' },
    { time: new Date().toLocaleTimeString(), msg: '💡 Select a tool below to begin local inference.', type: 'info' }
  ])
  const [result, setResult] = useState<string | null>(null)
  const [roastText, setRoastText] = useState<string | null>(null)
  const [wifiOnline, setWifiOnline] = useState(true)
  const logEndRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [logs])

  const addLog = (msg: string, type: 'info' | 'success' | 'error' | 'model' = 'info') => {
    setLogs(prev => [...prev, { time: new Date().toLocaleTimeString(), msg, type }])
  }

  const runModel = async () => {
    if (!prompt.trim() || isGenerating) return
    
    setIsGenerating(true)
    // Use a small delay or separate state updates to ensure React flushes the clear
    setResult(null)
    setRoastText(null)
    
    const endpoint = `/api/demo/${activeTab}`
    const bodyKey = activeTab === 'voice' ? 'text' : 'prompt'
    
    addLog(`🚀 Initializing ${activeTab.toUpperCase()} pipeline...`, 'model')
    addLog(`📦 Loading model weights into RAM...`, 'info')

    try {
      if (activeTab === 'voice') {
        addLog(`🧠 Crafting a Hinglish roast for "${prompt}"...`, 'model')
      }
      
      const res = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ [bodyKey]: prompt })
      })
      
      const data = await res.json()
      
      if (data.status === 'success') {
        if (activeTab === 'voice' && data.roast) {
          setRoastText(data.roast)
          addLog(`🔥 MODEL OUTPUT: "${data.roast}"`, 'success')
          addLog(`🔊 Synthesizing speech via Kokoro 82M...`, 'model')
        }
        addLog(`✅ Generation complete. Output saved locally.`, 'success')
        setResult(data.file || data.image)
      } else {
        addLog(`❌ Error: ${data.error || data.detail || 'Generation failed'}`, 'error')
      }
    } catch (err: any) {
      addLog(`❌ Fatal Error: ${err.message}`, 'error')
    } finally {
      setIsGenerating(false)
    }
  }

  const clearLogs = () => {
    setLogs([{ time: new Date().toLocaleTimeString(), msg: '🧹 Logs cleared.', type: 'info' }])
  }

  return (
    <div className="flex flex-col gap-6 min-h-screen text-slate-200 pb-12">
      
      {/* Top Metrics Row */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 shrink-0">
        <MetricCard 
          icon={<Cpu className="text-cyan-400" />} 
          label="CPU LOAD" 
          value={`${metrics.cpuUsage}%`} 
          progress={metrics.cpuUsage}
          color="cyan"
        />
        <MetricCard 
          icon={<HardDrive className="text-emerald-400" />} 
          label="RAM USAGE" 
          value={`${metrics.ramUsage.toFixed(1)} GB`} 
          progress={(metrics.ramUsage / 16) * 100}
          color="emerald"
        />
        <MetricCard 
          icon={<Activity className="text-amber-400" />} 
          label="INFERENCE" 
          value={isGenerating ? "ACTIVE" : "IDLE"} 
          progress={isGenerating ? 100 : 0}
          color="amber"
          pulse={isGenerating}
        />
        <div 
          onClick={() => setWifiOnline(!wifiOnline)}
          className={cn(
            "p-4 rounded-xl border transition-all cursor-pointer flex flex-col justify-between",
            wifiOnline 
              ? "bg-emerald-500/5 border-emerald-500/20 hover:border-emerald-500/40" 
              : "bg-rose-500/5 border-rose-500/20 hover:border-rose-500/40"
          )}
        >
          <div className="flex items-center justify-between text-[10px] font-mono font-bold tracking-widest opacity-60">
            <span>NETWORK STATUS</span>
            {wifiOnline ? <Wifi className="w-3 h-3 text-emerald-400" /> : <WifiOff className="w-3 h-3 text-rose-400" />}
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className={cn("text-xl font-bold font-syne", wifiOnline ? "text-emerald-400" : "text-rose-400")}>
              {wifiOnline ? "ONLINE" : "KILLSWITCH"}
            </span>
          </div>
          <div className="text-[10px] font-mono mt-1 opacity-50">
            {wifiOnline ? "Click to simulate offline mode" : "OFFLINE: AI runs isolated"}
          </div>
        </div>
      </div>

      {/* Main Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 flex-1 min-h-0">
        
        {/* Left: Tool Selection & Input */}
        <div className="lg:col-span-8 flex flex-col gap-6 min-h-0">
          
          {/* Tool Cards */}
          <div className="grid grid-cols-3 gap-4 shrink-0">
            <ToolTab 
              active={activeTab === 'voice'} 
              onClick={() => { setActiveTab('voice'); setPrompt(''); setResult(null); }}
              icon={<Mic />}
              label="HINGLISH ROAST"
              desc="Qwen 2.5 + Kokoro 82M"
              color="emerald"
            />
            <ToolTab 
              active={activeTab === 'image'} 
              onClick={() => { setActiveTab('image'); setPrompt(''); setResult(null); }}
              icon={<ImageIcon />}
              label="POSTER GEN"
              desc="DreamShaper 8 LCM"
              color="cyan"
            />
            <ToolTab 
              active={activeTab === 'music'} 
              onClick={() => { setActiveTab('music'); setPrompt(''); setResult(null); }}
              icon={<Music />}
              label="MUSIC GEN"
              desc="MusicGen Small"
              color="amber"
            />
          </div>

          {/* Input Area */}
          <div className="p-6 rounded-2xl bg-slate-900/40 border border-slate-800/60 shadow-xl flex flex-col gap-4">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-mono font-bold text-slate-400 tracking-widest uppercase">
                {activeTab === 'voice' ? "ROAST TARGET" : "GENERATION PROMPT"}
              </h3>
              <div className="flex items-center gap-2 text-[10px] font-mono text-slate-500">
                <Shield className="w-3 h-3" />
                <span>100% PRIVATE • LOCAL INFERENCE</span>
              </div>
            </div>

            <div className="relative">
              <textarea
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                placeholder={
                  activeTab === 'voice' ? "Enter an occupation (e.g. Project Manager, HR, Dev)..." :
                  activeTab === 'image' ? "Describe a cinematic movie poster..." :
                  "Describe the style of music (e.g. upbeat lofi tech beats)..."
                }
                className="w-full bg-slate-950/50 border border-slate-800 rounded-xl p-4 font-mono text-sm h-32 focus:outline-none focus:border-emerald-500/50 transition-all resize-none shadow-inner"
              />
              <div className="absolute bottom-4 right-4 flex gap-2">
                {activeTab === 'music' && (
                  <div className="flex gap-1 mr-2">
                    {['Tech Hype', 'Chill Lofi', 'Epic'].map(p => (
                      <button 
                        key={p} 
                        onClick={() => setPrompt(p === 'Tech Hype' ? 'upbeat electronic tech music' : p === 'Chill Lofi' ? 'chill lofi beats' : 'epic orchestral symphony')}
                        className="text-[9px] font-mono bg-slate-800 hover:bg-slate-700 px-2 py-1 rounded border border-slate-700 transition-colors"
                      >
                        {p}
                      </button>
                    ))}
                  </div>
                )}
                <button
                  onClick={runModel}
                  disabled={!prompt.trim() || isGenerating}
                  className="px-6 py-2 rounded-lg bg-emerald-500 text-slate-950 font-bold font-mono text-xs flex items-center gap-2 hover:bg-emerald-400 transition-all disabled:opacity-30 disabled:hover:bg-emerald-500"
                >
                  {isGenerating ? <Download className="w-4 h-4 animate-bounce" /> : <Play className="w-4 h-4" />}
                  {isGenerating ? "GENERATING..." : "RUN MODEL"}
                </button>
              </div>
            </div>
          </div>

          {/* Live Log Feed */}
          <div className="flex-1 min-h-0 rounded-2xl bg-slate-950/50 border border-slate-800/60 overflow-hidden flex flex-col">
            <div className="px-4 py-2 border-b border-slate-800/60 flex items-center justify-between bg-slate-900/40">
              <div className="flex items-center gap-2">
                <Terminal className="w-3 h-3 text-emerald-400" />
                <span className="text-[10px] font-mono font-bold tracking-widest text-slate-400">TELEMETRY LOG</span>
              </div>
              <button onClick={clearLogs} className="text-[9px] font-mono text-slate-600 hover:text-slate-400 transition-colors uppercase">Clear</button>
            </div>
            <div className="flex-1 overflow-y-auto p-4 font-mono text-[11px] space-y-1.5 custom-scrollbar">
              {logs.map((log, i) => (
                <div key={i} className="flex gap-3 leading-relaxed">
                  <span suppressHydrationWarning className="text-slate-600 shrink-0">[{log.time}]</span>
                  <span className={cn(
                    log.type === 'success' ? 'text-emerald-400' :
                    log.type === 'error' ? 'text-rose-400' :
                    log.type === 'model' ? 'text-cyan-400 font-bold' :
                    'text-slate-300'
                  )}>
                    {log.msg}
                  </span>
                </div>
              ))}
              <div ref={logEndRef} />
            </div>
          </div>
        </div>

        {/* Right: Output Preview */}
        <div className="lg:col-span-4 flex flex-col gap-6 min-h-0">
          
          {/* Result Card */}
          <div className="rounded-2xl bg-slate-900/40 border border-slate-800/60 flex flex-col overflow-hidden shadow-2xl">
            <div className="p-4 border-b border-slate-800/60 bg-slate-900/40">
              <h3 className="text-xs font-mono font-bold text-slate-400 tracking-widest uppercase">OUTPUT PREVIEW</h3>
            </div>
            
            <div className="flex-1 flex flex-col items-center justify-center p-6 bg-slate-950/20">
              <AnimatePresence mode="wait">
                {!result ? (
                  <motion.div 
                    initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
                    className="flex flex-col items-center gap-4 text-slate-600"
                  >
                    <div className="w-16 h-16 rounded-2xl border-2 border-dashed border-slate-800 flex items-center justify-center">
                      <Zap className="w-8 h-8 opacity-20" />
                    </div>
                    <p className="text-[10px] font-mono uppercase tracking-widest">Awaiting local inference...</p>
                  </motion.div>
                ) : activeTab === 'image' && result ? (
                  <motion.div 
                    key={result}
                    initial={{ scale: 0.9, opacity: 0 }} animate={{ scale: 1, opacity: 1 }}
                    className="w-full flex flex-col gap-4"
                  >
                    <div 
                      className="relative group cursor-pointer overflow-hidden rounded-xl border border-slate-800 shadow-2xl bg-slate-950"
                      onClick={() => window.open(result, '_blank')}
                    >
                      <img 
                        src={`${result}?t=${Date.now()}`} 
                        alt="Generated" 
                        className="w-full aspect-square object-contain transition-transform duration-500 group-hover:scale-105" 
                      />
                      <div className="absolute inset-0 bg-black/40 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
                        <div className="p-3 rounded-full bg-white/10 backdrop-blur-md border border-white/20">
                          <Maximize2 className="w-6 h-6 text-white" />
                        </div>
                      </div>
                    </div>
                    <a href={result} download className="flex items-center justify-center gap-2 text-[10px] font-mono text-emerald-400 hover:underline">
                      <Download className="w-3 h-3" /> DOWNLOAD POSTER
                    </a>
                    <p className="text-[10px] font-mono text-slate-500 text-center uppercase tracking-widest">Click image to view full size</p>
                  </motion.div>
                ) : (
                  <motion.div 
                    initial={{ y: 20, opacity: 0 }} animate={{ y: 0, opacity: 1 }}
                    className="w-full flex flex-col gap-6"
                  >
                    {activeTab === 'voice' && roastText && (
                      <div className="p-4 rounded-xl bg-emerald-500/5 border border-emerald-500/20">
                        <p className="text-xs font-mono text-emerald-400 italic leading-relaxed text-center">
                          &quot;{roastText}&quot;
                        </p>
                      </div>
                    )}
                    <div className="flex flex-col items-center gap-4">
                      <button 
                        onClick={() => {
                          const audio = document.getElementById('demo-audio-player') as HTMLAudioElement;
                          if (audio) {
                            audio.currentTime = 0;
                            audio.play();
                          }
                        }}
                        className="w-20 h-20 rounded-full bg-emerald-500/10 border-2 border-emerald-500/30 flex items-center justify-center text-emerald-400 hover:bg-emerald-500/20 hover:scale-105 transition-all group"
                      >
                        <Play className="w-10 h-10 fill-current group-hover:scale-110 transition-transform" />
                      </button>
                      <audio 
                        id="demo-audio-player"
                        key={result} 
                        controls 
                        src={result} 
                        className="w-full h-8 opacity-60 hover:opacity-100 transition-opacity" 
                        autoPlay 
                      />
                      <p className="text-[10px] font-mono text-slate-500 uppercase tracking-widest">Click icon to replay</p>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </div>

          {/* Privacy Banner */}
          <div className="p-6 rounded-2xl bg-emerald-500/5 border border-emerald-500/20 text-center flex flex-col gap-2">
            <h4 className="text-2xl font-bold font-syne text-emerald-400 tracking-tight">0 BYTES</h4>
            <p className="text-[10px] font-mono text-emerald-400/60 leading-relaxed uppercase">
              Sent to external servers.<br/>
              <span className="text-emerald-400 font-bold underline">Your data stays on your device.</span>
            </p>
          </div>

          {/* Presentation Flow */}
          <div className="p-6 rounded-2xl bg-slate-900/40 border border-slate-800/60 flex flex-col gap-4">
            <h3 className="text-[10px] font-mono font-bold text-slate-500 tracking-widest uppercase">STEPS</h3>
            <div className="space-y-2">
              <Step item="1. Brain Wakes Up" active={true} />
              <Step item="2. Give it a Job" active={!!prompt} />
              <Step item="3. Bring in the Team" active={isGenerating} />
              <Step item="4. Feed it Real Work" active={!!result} />
              <Step item="5. Twist — Kill the WiFi" active={!wifiOnline} />
            </div>
          </div>
        </div>

      </div>

      <style jsx global>{`
        .font-syne { font-family: 'Syne', sans-serif; }
        .custom-scrollbar::-webkit-scrollbar { width: 4px; }
        .custom-scrollbar::-webkit-scrollbar-track { background: transparent; }
        .custom-scrollbar::-webkit-scrollbar-thumb { background: #1e293b; border-radius: 2px; }
        @keyframes bounce-x {
          0%, 100% { transform: translateX(0); }
          50% { transform: translateX(4px); }
        }
        .animate-bounce-x { animation: bounce-x 1s infinite; }
      `}</style>
    </div>
  )
}

function MetricCard({ icon, label, value, progress, color, pulse = false }: any) {
  const colors: any = {
    cyan: "bg-cyan-400",
    emerald: "bg-emerald-400",
    amber: "bg-amber-400",
    rose: "bg-rose-400"
  }
  
  return (
    <div className="p-4 rounded-xl bg-slate-900/40 border border-slate-800/60 flex flex-col justify-between hover:border-slate-700 transition-colors">
      <div className="flex items-center justify-between text-[10px] font-mono font-bold tracking-widest opacity-60">
        <span>{label}</span>
        {icon}
      </div>
      <div className="mt-2 flex items-baseline gap-2">
        <span className={cn("text-xl font-bold font-syne", pulse && "animate-pulse")}>{value}</span>
      </div>
      <div className="mt-3 h-1 w-full bg-slate-800 rounded-full overflow-hidden">
        <motion.div 
          initial={{ width: 0 }}
          animate={{ width: `${progress}%` }}
          className={cn("h-full rounded-full transition-all duration-500", colors[color])}
        />
      </div>
    </div>
  )
}

function ToolTab({ active, onClick, icon, label, desc, color }: any) {
  const activeStyles: any = {
    emerald: "border-emerald-500/50 bg-emerald-500/5 shadow-[0_0_20px_rgba(16,185,129,0.1)]",
    cyan: "border-cyan-500/50 bg-cyan-500/5 shadow-[0_0_20px_rgba(6,182,212,0.1)]",
    amber: "border-amber-500/50 bg-amber-500/5 shadow-[0_0_20px_rgba(245,158,11,0.1)]",
  }

  const iconColors: any = {
    emerald: "text-emerald-400",
    cyan: "text-cyan-400",
    amber: "text-amber-400",
  }

  return (
    <button 
      onClick={onClick}
      className={cn(
        "p-4 rounded-2xl border text-left transition-all group",
        active 
          ? activeStyles[color] 
          : "border-slate-800 bg-slate-900/20 hover:border-slate-700 hover:bg-slate-900/40"
      )}
    >
      <div className={cn("mb-3 transition-transform group-hover:scale-110 duration-300", active ? iconColors[color] : "text-slate-600")}>
        {React.cloneElement(icon, { className: "w-6 h-6" })}
      </div>
      <div className={cn("text-xs font-bold font-syne mb-1 transition-colors", active ? "text-white" : "text-slate-400")}>
        {label}
      </div>
      <div className="text-[10px] font-mono text-slate-500 line-clamp-1">
        {desc}
      </div>
    </button>
  )
}

function Step({ item, active }: { item: string, active: boolean }) {
  return (
    <div className={cn(
      "flex items-center gap-3 text-[11px] font-mono transition-colors",
      active ? "text-emerald-400" : "text-slate-700"
    )}>
      <div className={cn(
        "w-2 h-2 rounded-full border",
        active ? "bg-emerald-400 border-emerald-400 shadow-[0_0_8px_rgba(16,185,129,0.5)]" : "border-slate-800"
      )} />
      {item}
    </div>
  )
}
