'use client'

import { GlowingCard } from '@/components/shared/GlowingCard'
import { motion } from 'framer-motion'
import { Cpu, Zap, Shield, Rocket, Activity, Globe, Lock, Code } from 'lucide-react'
import { useMissionStore } from '@/stores/mission-store'
import { cn } from '@/lib/utils'

export function WelcomeDashboard() {
  const { agents, metrics, setCurrentScene } = useMissionStore()
  
  return (
    <div className="min-h-[calc(100vh-140px)] flex flex-col items-center justify-center py-12 px-6 relative overflow-hidden">
      {/* Background Decor */}
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[800px] h-[800px] bg-cyan-glow/5 rounded-full blur-[120px] pointer-events-none" />
      <div className="absolute top-0 left-0 w-full h-full grid-pattern opacity-10 pointer-events-none" />

      <div className="text-center space-y-6 max-w-4xl relative z-10">
        <motion.div
          initial={{ scale: 0.9, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-cyan-glow/10 border border-cyan-glow/20 text-cyan-glow text-xs font-mono font-bold mb-4"
        >
          <Activity className="w-3 h-3 animate-pulse" />
          SYSTEM VERSION 2.0.4 — ONLINE
        </motion.div>

        <motion.h1 
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="text-7xl font-bold font-mono tracking-tighter leading-tight"
        >
          ARIA <span className="text-cyan-glow">MISSION</span> CONTROL
        </motion.h1>
        
        <motion.p 
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 0.2 }}
          className="text-xl text-muted-foreground font-mono max-w-2xl mx-auto"
        >
          A decentralized multi-agent swarm orchestrator for complex problem solving, autonomous software engineering, and multimodal AI synthesis.
        </motion.p>

        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.4 }}
          className="pt-8"
        >
           <button 
             onClick={() => setCurrentScene('problem-solver')}
             className="group relative px-12 py-5 bg-cyan-glow text-black font-mono font-black text-lg rounded-xl overflow-hidden transition-all hover:scale-105 active:scale-95 shadow-[0_0_40px_rgba(6,182,212,0.4)]"
           >
              <span className="relative z-10 flex items-center gap-3">
                 INITIALIZE MISSION <Rocket className="w-5 h-5 group-hover:translate-x-1 group-hover:-translate-y-1 transition-transform" />
              </span>
              <div className="absolute inset-0 bg-white translate-y-full group-hover:translate-y-0 transition-transform duration-300" />
           </button>
        </motion.div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 w-full max-w-6xl mt-20 relative z-10">
        <StatusCard icon={<Cpu />} label="ACTIVE MODELS" value={metrics.activeModels} sub="Local Inference" color="cyan" />
        <StatusCard icon={<Zap />} label="THROUGHPUT" value="48.2" sub="tokens/sec" color="amber" />
        <StatusCard icon={<Globe />} label="NODES" value={agents.length} sub="Swarm Agents" color="violet" />
        <StatusCard icon={<Lock />} label="SECURITY" value="SHIELD-V3" sub="Active Protection" color="emerald" />
      </div>

      {/* Tech Stack Footer */}
      <motion.div 
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 0.6 }}
        className="mt-20 flex items-center gap-12 text-muted-foreground opacity-40 hover:opacity-100 transition-opacity"
      >
         <div className="flex items-center gap-2 font-mono text-[10px] font-bold">
            <Code className="w-4 h-4" /> FASTAPI
         </div>
         <div className="flex items-center gap-2 font-mono text-[10px] font-bold">
            <Activity className="w-4 h-4" /> NEXT.JS 14
         </div>
         <div className="flex items-center gap-2 font-mono text-[10px] font-bold">
            <Zap className="w-4 h-4" /> OLLAMA
         </div>
         <div className="flex items-center gap-2 font-mono text-[10px] font-bold">
            <Shield className="w-4 h-4" /> KOKORO
         </div>
      </motion.div>
    </div>
  )
}

function StatusCard({ icon, label, value, sub, color }: any) {
  return (
    <GlowingCard className="p-6 group hover:border-white/20 transition-colors">
      <div className={cn("w-10 h-10 rounded-lg flex items-center justify-center mb-4 border transition-all group-hover:scale-110", 
        color === 'cyan' ? "text-cyan-glow border-cyan-glow/20 bg-cyan-glow/5" :
        color === 'amber' ? "text-amber-glow border-amber-glow/20 bg-amber-glow/5" :
        color === 'violet' ? "text-violet-glow border-violet-glow/20 bg-violet-glow/5" :
        "text-emerald-glow border-emerald-glow/20 bg-emerald-glow/5"
      )}>
        {icon}
      </div>
      <p className="text-[10px] font-mono font-bold text-muted-foreground uppercase tracking-widest">{label}</p>
      <div className="flex items-baseline gap-2">
        <p className="text-3xl font-bold font-mono text-foreground">{value}</p>
        <p className="text-[10px] font-mono text-muted-foreground">{sub}</p>
      </div>
    </GlowingCard>
  )
}
