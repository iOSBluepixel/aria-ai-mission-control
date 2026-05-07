'use client'

import { useState, useEffect, useMemo } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  ScanLine,
  Boxes,
  Code2,
  ShieldAlert,
  Rocket,
  TrendingUp,
  ChevronRight,
  RotateCcw,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { GlowingCard, CyberBadge, PulseIndicator } from '@/components/shared/GlowingCard'
import { useMissionStore } from '@/stores/mission-store'
import { cn } from '@/lib/utils'
import { getGlowColor } from '@/lib/colors'

// Phase configurations
const phases = [
  { id: 0, label: 'PROCESSING', color: 'cyan' as const, icon: ScanLine },
  { id: 1, label: 'ARCHITECTURE', color: 'cyan' as const, icon: Boxes },
  { id: 2, label: 'CODE', color: 'emerald' as const, icon: Code2 },
  { id: 3, label: 'RISK ANALYSIS', color: 'rose' as const, icon: ShieldAlert },
  { id: 4, label: 'DEPLOYMENT', color: 'amber' as const, icon: Rocket },
  { id: 5, label: 'BUSINESS IMPACT', color: 'violet' as const, icon: TrendingUp },
]

// Animated scanning effect for Phase 0
function ScanningEffect() {
  return (
    <div className="relative h-64 rounded-md border border-cyan-glow/10 bg-background/30 overflow-hidden">
      {/* Grid pattern */}
      <div className="absolute inset-0 grid-pattern opacity-30" />

      {/* Scanning line */}
      <motion.div
        className="absolute left-0 right-0 h-0.5 bg-cyan-glow/60"
        style={{ boxShadow: '0 0 20px oklch(0.75 0.15 195 / 40%), 0 0 60px oklch(0.75 0.15 195 / 20%)' }}
        animate={{ top: ['0%', '100%'] }}
        transition={{ duration: 3, repeat: Infinity, ease: 'linear' }}
      />

      {/* Processing text */}
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <motion.div
          animate={{ opacity: [0.4, 1, 0.4] }}
          transition={{ duration: 2, repeat: Infinity }}
        >
          <ScanLine className="w-12 h-12 text-cyan-glow mb-3" />
        </motion.div>
        <h4 className="text-2xl font-bold font-mono text-cyan-glow tracking-widest mb-2">
          PROCESSING
        </h4>
        <div className="flex gap-1">
          {[0, 1, 2, 3, 4].map((i) => (
            <motion.div
              key={i}
              className="w-2 h-2 rounded-full bg-cyan-glow"
              animate={{ opacity: [0.2, 1, 0.2], scale: [0.8, 1, 0.8] }}
              transition={{ duration: 1.5, repeat: Infinity, delay: i * 0.2 }}
            />
          ))}
        </div>
        <span className="text-[10px] font-mono text-cyan-glow/40 mt-4 tracking-wider">
          ANALYZING REQUIREMENTS & CONSTRAINTS
        </span>
      </div>

      {/* Corner markers */}
      {[
        'top-2 left-2',
        'top-2 right-2',
        'bottom-2 left-2',
        'bottom-2 right-2',
      ].map((pos, i) => (
        <div key={i} className={cn('absolute w-4 h-4 border-cyan-glow/30', pos)}>
          <div
            className={cn(
              'absolute w-3 h-0.5 bg-cyan-glow/40',
              i % 2 === 0 ? 'left-0 top-0' : 'right-0 top-0'
            )}
          />
          <div
            className={cn(
              'absolute w-0.5 h-3 bg-cyan-glow/40',
              i < 2 ? 'left-0 top-0' : 'left-0 bottom-0'
            )}
          />
        </div>
      ))}
    </div>
  )
}

// Architecture diagram for Phase 1
function ArchitectureReveal() {
  const nodes = [
    { id: 'client', label: 'CLIENT', x: 150, y: 30, color: 'cyan' },
    { id: 'gateway', label: 'API GATEWAY', x: 150, y: 90, color: 'amber' },
    { id: 'auth', label: 'AUTH', x: 50, y: 150, color: 'rose' },
    { id: 'service', label: 'SERVICE', x: 150, y: 150, color: 'emerald' },
    { id: 'cache', label: 'CACHE', x: 250, y: 150, color: 'violet' },
    { id: 'db', label: 'DATABASE', x: 150, y: 210, color: 'emerald' },
  ]

  const connections = [
    ['client', 'gateway'],
    ['gateway', 'auth'],
    ['gateway', 'service'],
    ['gateway', 'cache'],
    ['service', 'db'],
  ]

  const nodeMap = Object.fromEntries(nodes.map((n) => [n.id, n]))

  return (
    <div className="rounded-md border border-cyan-glow/10 bg-background/20 p-4">
      <div className="flex items-center gap-2 mb-3">
        <Boxes className="w-4 h-4 text-cyan-glow/60" />
        <span className="text-xs font-mono text-cyan-glow/60 tracking-wider">SYSTEM ARCHITECTURE</span>
      </div>
      <svg viewBox="0 0 300 250" className="w-full max-w-[400px] mx-auto">
        {/* Connection lines */}
        {connections.map(([from, to], i) => {
          const fromNode = nodeMap[from]
          const toNode = nodeMap[to]
          return (
            <motion.line
              key={`${from}-${to}`}
              x1={fromNode.x}
              y1={fromNode.y}
              x2={toNode.x}
              y2={toNode.y}
              stroke="oklch(0.5 0.05 260)"
              strokeWidth={1.5}
              strokeDasharray="4 2"
              initial={{ pathLength: 0, opacity: 0 }}
              animate={{ pathLength: 1, opacity: 1 }}
              transition={{ duration: 0.6, delay: i * 0.15 }}
            />
          )
        })}

        {/* Nodes */}
        {nodes.map((node, i) => {
          const fillMap: Record<string, string> = {
            cyan: 'oklch(0.75 0.15 195)',
            amber: 'oklch(0.78 0.15 80)',
            rose: 'oklch(0.7 0.2 20)',
            emerald: 'oklch(0.7 0.18 155)',
            violet: 'oklch(0.7 0.2 300)',
          }
          return (
            <motion.g
              key={node.id}
              initial={{ opacity: 0, scale: 0 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: 0.3 + i * 0.12, duration: 0.4, type: 'spring' }}
            >
              <rect
                x={node.x - 35}
                y={node.y - 14}
                width={70}
                height={28}
                rx={4}
                fill="oklch(0.12 0.015 260)"
                stroke={fillMap[node.color]}
                strokeWidth={1}
                strokeOpacity={0.5}
              />
              <text
                x={node.x}
                y={node.y + 1}
                textAnchor="middle"
                dominantBaseline="middle"
                className="font-mono text-[9px] font-bold"
                fill={fillMap[node.color]}
              >
                {node.label}
              </text>
            </motion.g>
          )
        })}
      </svg>
    </div>
  )
}

// Code reveal for Phase 2
function CodeReveal() {
  const codeLines = [
    { text: '// Auto-generated service handler', type: 'comment' },
    { text: 'import { Router } from "express";', type: 'import' },
    { text: 'import { validateInput } from "./middleware";', type: 'import' },
    { text: '', type: 'empty' },
    { text: 'const router = Router();', type: 'code' },
    { text: '', type: 'empty' },
    { text: 'router.post("/api/process", async (req, res) => {', type: 'code' },
    { text: '  const { payload } = req.body;', type: 'code' },
    { text: '  const validated = validateInput(payload);', type: 'code' },
    { text: '  const result = await processTask(validated);', type: 'code' },
    { text: '  res.json({ success: true, data: result });', type: 'code' },
    { text: '});', type: 'code' },
    { text: '', type: 'empty' },
    { text: 'export default router;', type: 'code' },
  ]

  const [visibleLines, setVisibleLines] = useState(0)

  useEffect(() => {
    if (visibleLines < codeLines.length) {
      const timer = setTimeout(() => {
        setVisibleLines((v) => v + 1)
      }, 120)
      return () => clearTimeout(timer)
    }
  }, [visibleLines, codeLines.length])

  const getLineClass = (type: string) => {
    switch (type) {
      case 'comment':
        return 'text-muted-foreground/50'
      case 'import':
        return 'text-cyan-glow'
      case 'string':
        return 'text-amber-glow'
      default:
        return 'text-foreground/80'
    }
  }

  return (
    <div className="rounded-md border border-emerald-glow/10 bg-background/20 overflow-hidden">
      <div className="flex items-center gap-2 px-3 py-2 border-b border-emerald-glow/10 bg-background/40">
        <div className="flex gap-1.5">
          <div className="w-2.5 h-2.5 rounded-full bg-rose-glow/40" />
          <div className="w-2.5 h-2.5 rounded-full bg-amber-glow/40" />
          <div className="w-2.5 h-2.5 rounded-full bg-emerald-glow/40" />
        </div>
        <span className="text-[10px] font-mono text-emerald-glow/40 ml-2">service-handler.ts</span>
      </div>
      <div className="p-3 font-mono text-xs leading-relaxed overflow-x-auto">
        {codeLines.slice(0, visibleLines).map((line, i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, x: -10 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.15 }}
            className="flex"
          >
            <span className="text-muted-foreground/20 w-6 text-right mr-3 select-none shrink-0">
              {i + 1}
            </span>
            <span className={getLineClass(line.type)}>
              {line.type === 'string' ? (
                <>
                  &quot;{line.text}&quot;
                </>
              ) : (
                line.text || '\u00A0'
              )}
            </span>
          </motion.div>
        ))}
        {visibleLines < codeLines.length && (
          <div className="flex">
            <span className="text-muted-foreground/20 w-6 text-right mr-3 select-none shrink-0">
              {visibleLines + 1}
            </span>
            <span className="animate-typing-cursor text-emerald-glow">▌</span>
          </div>
        )}
      </div>
    </div>
  )
}

// Risk analysis for Phase 3
function RiskReveal() {
  const risks = [
    { title: 'Injection Vulnerability', severity: 'HIGH', score: 87, description: 'SQL injection risk in user input parsing', color: 'rose' as const },
    { title: 'Rate Limiting Gap', severity: 'MEDIUM', score: 62, description: 'API endpoints lack proper rate limiting', color: 'amber' as const },
    { title: 'Token Expiry Config', severity: 'LOW', score: 34, description: 'JWT tokens have extended expiry window', color: 'emerald' as const },
    { title: 'CORS Misconfiguration', severity: 'MEDIUM', score: 55, description: 'Overly permissive CORS policy detected', color: 'amber' as const },
  ]

  return (
    <div className="space-y-2">
      {risks.map((risk, i) => (
        <motion.div
          key={i}
          initial={{ opacity: 0, x: -30, scale: 0.95 }}
          animate={{ opacity: 1, x: 0, scale: 1 }}
          transition={{ delay: i * 0.25, duration: 0.4, type: 'spring' }}
          className={cn(
            'rounded-md border p-3',
            risk.color === 'rose' ? 'border-rose-glow/20 bg-rose-glow/5' :
            risk.color === 'amber' ? 'border-amber-glow/20 bg-amber-glow/5' :
            'border-emerald-glow/20 bg-emerald-glow/5'
          )}
        >
          <div className="flex items-center justify-between mb-1.5">
            <div className="flex items-center gap-2">
              <ShieldAlert className={cn(
                'w-3.5 h-3.5',
                risk.color === 'rose' ? 'text-rose-glow' :
                risk.color === 'amber' ? 'text-amber-glow' :
                'text-emerald-glow'
              )} />
              <span className="text-xs font-mono font-bold text-foreground/90">{risk.title}</span>
            </div>
            <CyberBadge
              label={risk.severity}
              color={risk.color}
              variant="solid"
            />
          </div>
          <p className="text-[10px] font-mono text-muted-foreground/70 mb-2">{risk.description}</p>
          {/* Risk score bar */}
          <div className="flex items-center gap-2">
            <div className="flex-1 h-1 bg-background/40 rounded-full overflow-hidden">
              <motion.div
                className={cn(
                  'h-full rounded-full',
                  risk.color === 'rose' ? 'bg-rose-glow' :
                  risk.color === 'amber' ? 'bg-amber-glow' :
                  'bg-emerald-glow'
                )}
                initial={{ width: '0%' }}
                animate={{ width: `${risk.score}%` }}
                transition={{ duration: 0.8, delay: i * 0.25 + 0.3 }}
              />
            </div>
            <span className="text-[10px] font-mono text-muted-foreground/50 w-8 text-right">
              {risk.score}%
            </span>
          </div>
        </motion.div>
      ))}
    </div>
  )
}

// Deployment plan for Phase 4
function DeploymentReveal() {
  const steps = [
    { time: '00:00', label: 'Infrastructure Provision', status: 'complete', color: 'emerald' as const },
    { time: '02:30', label: 'Container Build & Push', status: 'complete', color: 'emerald' as const },
    { time: '05:00', label: 'Database Migration', status: 'active', color: 'amber' as const },
    { time: '07:15', label: 'Service Deployment', status: 'pending', color: 'cyan' as const },
    { time: '09:00', label: 'Health Check & Validation', status: 'pending', color: 'cyan' as const },
    { time: '10:30', label: 'Traffic Switch', status: 'pending', color: 'cyan' as const },
  ]

  return (
    <div className="rounded-md border border-amber-glow/10 bg-background/20 p-3">
      <div className="flex items-center gap-2 mb-3">
        <Rocket className="w-4 h-4 text-amber-glow/60" />
        <span className="text-xs font-mono text-amber-glow/60 tracking-wider">DEPLOYMENT TIMELINE</span>
      </div>
      <div className="relative">
        {/* Timeline line */}
        <div className="absolute left-[28px] top-2 bottom-2 w-0.5 bg-amber-glow/10" />

        {steps.map((step, i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: i * 0.2, duration: 0.3 }}
            className="flex items-center gap-3 py-2 relative"
          >
            {/* Timeline dot */}
            <div className="flex flex-col items-center shrink-0">
              <motion.div
                className={cn(
                  'w-3 h-3 rounded-full border-2 z-10',
                  step.status === 'complete'
                    ? 'bg-emerald-glow border-emerald-glow'
                    : step.status === 'active'
                      ? 'bg-amber-glow border-amber-glow'
                      : 'bg-background border-cyan-glow/30'
                )}
                animate={
                  step.status === 'active'
                    ? { scale: [1, 1.3, 1], opacity: [1, 0.7, 1] }
                    : {}
                }
                transition={{ duration: 1.5, repeat: Infinity }}
              />
            </div>

            {/* Step content */}
            <div className="flex items-center gap-2 min-w-0 flex-1">
              <span className="text-[10px] font-mono text-amber-glow/40 w-10 shrink-0">
                {step.time}
              </span>
              <span
                className={cn(
                  'text-xs font-mono truncate',
                  step.status === 'complete'
                    ? 'text-emerald-glow/80 line-through'
                    : step.status === 'active'
                      ? 'text-amber-glow font-bold'
                      : 'text-muted-foreground/50'
                )}
              >
                {step.label}
              </span>
              {step.status === 'active' && (
                <CyberBadge label="LIVE" color="amber" variant="solid" />
              )}
            </div>
          </motion.div>
        ))}
      </div>
    </div>
  )
}

// Business impact for Phase 5
function BusinessImpactReveal() {
  const [counts, setCounts] = useState({
    users: 0,
    revenue: 0,
    efficiency: 0,
    costReduction: 0,
  })

  const targets = {
    users: 12847,
    revenue: 234,
    efficiency: 67,
    costReduction: 42,
  }

  useEffect(() => {
    const duration = 2000
    const interval = 20
    const steps = duration / interval

    const timer = setInterval(() => {
      setCounts((prev) => ({
        users: Math.min(prev.users + Math.ceil(targets.users / steps), targets.users),
        revenue: Math.min(prev.revenue + Math.ceil(targets.revenue / steps), targets.revenue),
        efficiency: Math.min(prev.efficiency + Math.ceil(targets.efficiency / steps), targets.efficiency),
        costReduction: Math.min(
          prev.costReduction + Math.ceil(targets.costReduction / steps),
          targets.costReduction
        ),
      }))
    }, interval)

    return () => clearInterval(timer)
  }, [])

  const metrics = [
    { label: 'ACTIVE USERS', value: counts.users.toLocaleString(), suffix: '', color: 'violet' as const, icon: '👥' },
    { label: 'REVENUE ($K)', value: `$${counts.revenue}K`, suffix: '', color: 'emerald' as const, icon: '💰' },
    { label: 'EFFICIENCY GAIN', value: `${counts.efficiency}%`, suffix: '', color: 'cyan' as const, icon: '⚡' },
    { label: 'COST REDUCTION', value: `${counts.costReduction}%`, suffix: '', color: 'amber' as const, icon: '📉' },
  ]

  return (
    <div className="grid grid-cols-2 gap-3">
      {metrics.map((metric, i) => (
        <motion.div
          key={i}
          initial={{ opacity: 0, y: 20, scale: 0.9 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={{ delay: i * 0.15, duration: 0.5, type: 'spring' }}
          className={cn(
            'rounded-md border p-4 text-center',
            metric.color === 'violet' ? 'border-violet-glow/20 bg-violet-glow/5' :
            metric.color === 'emerald' ? 'border-emerald-glow/20 bg-emerald-glow/5' :
            metric.color === 'cyan' ? 'border-cyan-glow/20 bg-cyan-glow/5' :
            'border-amber-glow/20 bg-amber-glow/5'
          )}
        >
          <span className="text-lg mb-1 block">{metric.icon}</span>
          <motion.div
            className={cn(
              'text-2xl font-bold font-mono mb-1',
              metric.color === 'violet' ? 'text-violet-glow' :
              metric.color === 'emerald' ? 'text-emerald-glow' :
              metric.color === 'cyan' ? 'text-cyan-glow' :
              'text-amber-glow'
            )}
          >
            {metric.value}
          </motion.div>
          <span className="text-[10px] font-mono text-muted-foreground/50 tracking-wider">
            {metric.label}
          </span>
        </motion.div>
      ))}
    </div>
  )
}

// Main SolutionReveal Component
export function SolutionReveal() {
  const { revealPhase, setRevealPhase } = useMissionStore()
  const currentPhase = phases[revealPhase] || phases[0]

  const handleNext = () => {
    if (revealPhase < phases.length - 1) {
      setRevealPhase(revealPhase + 1)
    }
  }

  const handleReset = () => {
    setRevealPhase(0)
  }

  const isLastPhase = revealPhase >= phases.length - 1

  return (
    <div className="space-y-4">
      {/* Phase indicator bar */}
      <div className="flex items-center gap-2">
        {phases.map((phase, i) => {
          const Icon = phase.icon
          const isCompleted = i < revealPhase
          const isCurrent = i === revealPhase
          return (
            <motion.div
              key={phase.id}
              className="flex items-center gap-1"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ delay: i * 0.05 }}
            >
              <button
                onClick={() => i <= revealPhase && setRevealPhase(i)}
                className={cn(
                  'flex items-center gap-1.5 px-2 py-1 rounded text-[10px] font-mono tracking-wider transition-all',
                  isCompleted
                    ? 'bg-emerald-glow/10 text-emerald-glow border border-emerald-glow/20'
                    : isCurrent
                      ? 'bg-panel border border-panel-border text-foreground'
                      : 'text-muted-foreground/30 border border-transparent'
                )}
                disabled={i > revealPhase}
              >
                <Icon className="w-3 h-3" />
                <span className="hidden sm:inline">{phase.label}</span>
              </button>
              {i < phases.length - 1 && (
                <ChevronRight className="w-3 h-3 text-muted-foreground/20" />
              )}
            </motion.div>
          )
        })}
      </div>

      {/* Main Reveal Area */}
      <GlowingCard color={currentPhase.color} pulse={true}>
        {/* Phase Header */}
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-3">
            <motion.div
              key={`icon-${revealPhase}`}
              initial={{ rotate: -90, scale: 0 }}
              animate={{ rotate: 0, scale: 1 }}
              transition={{ type: 'spring', stiffness: 200 }}
            >
              {<currentPhase.icon className={cn('w-6 h-6', getGlowColor(currentPhase.color).text)} />}
            </motion.div>
            <motion.h3
              key={`title-${revealPhase}`}
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              className={cn(
                'text-xl font-bold font-mono tracking-widest',
                getGlowColor(currentPhase.color).text
              )}
            >
              {currentPhase.label}
            </motion.h3>
          </div>
          <div className="flex items-center gap-2">
            <CyberBadge
              label={`PHASE ${revealPhase + 1}/${phases.length}`}
              color={currentPhase.color}
              variant="solid"
            />
            <PulseIndicator color={currentPhase.color} size="md" />
          </div>
        </div>

        {/* Phase Content */}
        <AnimatePresence mode="wait">
          <motion.div
            key={revealPhase}
            initial={{ opacity: 0, y: 20, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -20, scale: 0.98 }}
            transition={{ duration: 0.5, ease: 'easeOut' }}
          >
            {revealPhase === 0 && <ScanningEffect />}
            {revealPhase === 1 && <ArchitectureReveal />}
            {revealPhase === 2 && <CodeReveal />}
            {revealPhase === 3 && <RiskReveal />}
            {revealPhase === 4 && <DeploymentReveal />}
            {revealPhase === 5 && <BusinessImpactReveal />}
          </motion.div>
        </AnimatePresence>
      </GlowingCard>

      {/* Navigation */}
      <div className="flex items-center justify-between">
        <Button
          variant="ghost"
          size="sm"
          onClick={handleReset}
          className="text-muted-foreground/40 hover:text-foreground font-mono text-xs"
        >
          <RotateCcw className="w-3 h-3 mr-1" />
          RESTART
        </Button>

        {!isLastPhase && (
          <motion.div whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}>
            <Button
              onClick={handleNext}
              style={{
                backgroundColor: `${getGlowColor(currentPhase.color).hex}20`,
                color: getGlowColor(currentPhase.color).hex,
                borderColor: `${getGlowColor(currentPhase.color).hex}50`,
              }}
              className="relative overflow-hidden font-mono font-bold tracking-wider border hover:opacity-80"
            >
              <motion.span
                className="flex items-center gap-2"
                animate={{ x: [0, 2, 0] }}
                transition={{ duration: 2, repeat: Infinity }}
              >
                REVEAL NEXT
                <ChevronRight className="w-4 h-4" />
              </motion.span>
            </Button>
          </motion.div>
        )}

        {isLastPhase && (
          <CyberBadge label="REVEAL COMPLETE" color="violet" variant="solid" className="text-xs px-3 py-1" />
        )}
      </div>
    </div>
  )
}
