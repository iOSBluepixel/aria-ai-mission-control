'use client'

import { useState, useEffect, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Flame, Zap, RotateCcw } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { GlowingCard, CyberBadge, PulseIndicator } from '@/components/shared/GlowingCard'
import { useMissionStore } from '@/stores/mission-store'
import { cn } from '@/lib/utils'

export function RoastDemo() {
  const { activeDemo, setActiveDemo, demoOutput, setDemoOutput } = useMissionStore()
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [displayedText, setDisplayedText] = useState('')
  const [isTyping, setIsTyping] = useState(false)

  const isActive = activeDemo === 'roast'
  const output = demoOutput['roast'] || ''

  // Typewriter effect
  useEffect(() => {
    if (!output) {
      setDisplayedText('')
      setIsTyping(false)
      return
    }

    setIsTyping(true)
    let index = 0
    setDisplayedText('')

    const interval = setInterval(() => {
      if (index < output.length) {
        setDisplayedText(output.slice(0, index + 1))
        index++
      } else {
        setIsTyping(false)
        clearInterval(interval)
      }
    }, 25)

    return () => clearInterval(interval)
  }, [output])

  const handleRoast = useCallback(async () => {
    if (!input.trim() || loading) return

    setLoading(true)
    setActiveDemo('roast')
    setDemoOutput('roast', '')

    try {
      const res = await fetch('/api/demo/roast', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ topic: input.trim() }),
      })

      const data = await res.json()
      setDemoOutput('roast', data.output || data.error || 'Kuch toh gadbad hai daya...')
    } catch (_e) {
      setDemoOutput('roast', 'Network error! Server se connection toot gaya bhai 😤')
    } finally {
      setLoading(false)
    }
  }, [input, loading, setActiveDemo, setDemoOutput])

  const handleReset = () => {
    setInput('')
    setDemoOutput('roast', '')
    setDisplayedText('')
    setIsTyping(false)
  }

  return (
    <GlowingCard color="amber" className="relative overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <motion.div
            animate={{ rotate: [0, 10, -10, 0], scale: [1, 1.1, 1] }}
            transition={{ duration: 2, repeat: Infinity, repeatDelay: 3 }}
          >
            <Flame className="w-5 h-5 text-amber-glow" />
          </motion.div>
          <h3 className="text-lg font-bold font-mono text-amber-glow tracking-wide">
            HINGLISH ROAST GENERATOR
          </h3>
        </div>
        <div className="flex items-center gap-2">
          <CyberBadge label="HINDI+EN" color="amber" variant="solid" />
          {isActive && <PulseIndicator color="amber" size="sm" />}
        </div>
      </div>

      {/* Input Section */}
      <div className="flex gap-2 mb-4">
        <Input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleRoast()}
          placeholder="Naam ya topic daalo..."
          className="border-amber-glow/20 bg-background/50 font-mono text-sm placeholder:text-muted-foreground/50 focus-visible:border-amber-glow/50 focus-visible:ring-amber-glow/20"
          disabled={loading}
        />
        <Button
          onClick={handleRoast}
          disabled={loading || !input.trim()}
          className={cn(
            'relative overflow-hidden bg-amber-glow/20 text-amber-glow border border-amber-glow/30 hover:bg-amber-glow/30 font-mono font-bold tracking-wider shrink-0',
            loading && 'animate-glow-pulse'
          )}
        >
          {loading ? (
            <div className="flex items-center gap-1">
              <Flame className="w-4 h-4" />
              <span className="flex gap-0.5">
                <motion.span animate={{ opacity: [0, 1, 0] }} transition={{ duration: 0.8, repeat: Infinity, delay: 0 }}>●</motion.span>
                <motion.span animate={{ opacity: [0, 1, 0] }} transition={{ duration: 0.8, repeat: Infinity, delay: 0.2 }}>●</motion.span>
                <motion.span animate={{ opacity: [0, 1, 0] }} transition={{ duration: 0.8, repeat: Infinity, delay: 0.4 }}>●</motion.span>
              </span>
            </div>
          ) : (
            <div className="flex items-center gap-1.5">
              <Zap className="w-4 h-4" />
              ROAST
            </div>
          )}
        </Button>
      </div>

      {/* Output Section */}
      <div className="min-h-[120px] rounded-md border border-amber-glow/10 bg-background/30 p-3 relative">
        <AnimatePresence mode="wait">
          {loading && !output ? (
            <motion.div
              key="loading"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="flex items-center justify-center h-[80px]"
            >
              <div className="flex items-center gap-2 text-amber-glow/60 font-mono text-sm">
                <Flame className="w-4 h-4 animate-pulse" />
                Roast taiyyar ho raha hai...
                <motion.span animate={{ opacity: [0.3, 1, 0.3] }} transition={{ duration: 1.5, repeat: Infinity }}>
                  🔥
                </motion.span>
              </div>
            </motion.div>
          ) : displayedText ? (
            <motion.div
              key="output"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
            >
              <p className="font-mono text-sm leading-relaxed text-amber-glow/90 whitespace-pre-wrap">
                {displayedText}
                {isTyping && (
                  <span className="animate-typing-cursor text-amber-glow">▌</span>
                )}
              </p>
            </motion.div>
          ) : (
            <motion.div
              key="empty"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="flex flex-col items-center justify-center h-[80px] text-muted-foreground/40"
            >
              <Flame className="w-8 h-8 mb-2" />
              <span className="font-mono text-xs">Enter a name or topic to get roasted</span>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Reset Button */}
      {output && !loading && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="mt-3 flex justify-end"
        >
          <Button
            variant="ghost"
            size="sm"
            onClick={handleReset}
            className="text-amber-glow/50 hover:text-amber-glow font-mono text-xs"
          >
            <RotateCcw className="w-3 h-3 mr-1" />
            RESET
          </Button>
        </motion.div>
      )}

      {/* Decorative corner glow */}
      <div className="absolute -top-8 -right-8 w-24 h-24 bg-amber-glow/5 rounded-full blur-2xl pointer-events-none" />
    </GlowingCard>
  )
}
