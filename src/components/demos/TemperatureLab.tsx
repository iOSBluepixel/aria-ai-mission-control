'use client'

import { useState, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Thermometer, Play, RotateCcw, Snowflake, Sun, Flame } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Slider } from '@/components/ui/slider'
import { GlowingCard, CyberBadge, PulseIndicator } from '@/components/shared/GlowingCard'
import { useMissionStore } from '@/stores/mission-store'
import { cn } from '@/lib/utils'

interface TempResult {
  temperature: number
  label: string
  output: string
}

const tempPresets = [
  { temp: 0.2, label: 'PRECISE', icon: Snowflake, color: 'cyan' as const },
  { temp: 1.0, label: 'BALANCED', icon: Sun, color: 'amber' as const },
  { temp: 1.8, label: 'CREATIVE', icon: Flame, color: 'rose' as const },
]

export function TemperatureLab() {
  const { activeDemo, setActiveDemo, demoOutput, setDemoOutput } = useMissionStore()
  const [prompt, setPrompt] = useState('')
  const [customTemp, setCustomTemp] = useState([1.0])
  const [loading, setLoading] = useState(false)
  const [results, setResults] = useState<TempResult[]>([])

  const isActive = activeDemo === 'temperature'

  const tempColor = (t: number) => {
    if (t <= 0.4) return 'cyan-glow'
    if (t <= 1.2) return 'amber-glow'
    return 'rose-glow'
  }

  const handleGenerate = useCallback(async () => {
    if (!prompt.trim() || loading) return

    setLoading(true)
    setActiveDemo('temperature')
    setResults([])

    try {
      // Call with 3 different temperatures simultaneously
      const responses = await Promise.all(
        tempPresets.map(async (preset) => {
          const res = await fetch('/api/demo/temperature', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ prompt: prompt.trim(), temperature: preset.temp }),
          })
          const data = await res.json()
          return {
            temperature: preset.temp,
            label: preset.label,
            output: data.output || data.error || 'Generation failed',
          }
        })
      )

      setResults(responses)
      setDemoOutput('temperature', JSON.stringify(responses))
    } catch (_e) {
      setResults(
        tempPresets.map((preset) => ({
          temperature: preset.temp,
          label: preset.label,
          output: 'Network error! Could not reach the server.',
        }))
      )
    } finally {
      setLoading(false)
    }
  }, [prompt, loading, setActiveDemo, setDemoOutput])

  const handleCustomGenerate = useCallback(async () => {
    if (!prompt.trim() || loading) return

    setLoading(true)
    setActiveDemo('temperature')
    setResults([])

    try {
      const res = await fetch('/api/demo/temperature', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt: prompt.trim(), temperature: customTemp[0] }),
      })
      const data = await res.json()
      setResults([{
        temperature: customTemp[0],
        label: `CUSTOM T=${customTemp[0].toFixed(1)}`,
        output: data.output || data.error || 'Generation failed',
      }])
      setDemoOutput('temperature', JSON.stringify([{ temperature: customTemp[0], output: data.output }]))
    } catch (_e) {
      setResults([{
        temperature: customTemp[0],
        label: `CUSTOM T=${customTemp[0].toFixed(1)}`,
        output: 'Network error!',
      }])
    } finally {
      setLoading(false)
    }
  }, [prompt, loading, customTemp, setActiveDemo, setDemoOutput])

  const handleReset = () => {
    setPrompt('')
    setResults([])
    setCustomTemp([1.0])
  }

  return (
    <GlowingCard color="cyan" className="relative overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <motion.div
            animate={{ scale: [1, 1.1, 1] }}
            transition={{ duration: 3, repeat: Infinity }}
          >
            <Thermometer className="w-5 h-5 text-cyan-glow" />
          </motion.div>
          <h3 className="text-lg font-bold font-mono text-cyan-glow tracking-wide">
            TEMPERATURE LAB
          </h3>
        </div>
        <div className="flex items-center gap-2">
          <CyberBadge label="EXPERIMENT" color="cyan" variant="solid" />
          {isActive && <PulseIndicator color="cyan" size="sm" />}
        </div>
      </div>

      {/* Prompt Input */}
      <div className="mb-4">
        <label className="text-xs font-mono text-muted-foreground mb-1.5 block tracking-wider">
          PROMPT
        </label>
        <Input
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="Write a creative prompt..."
          className="border-cyan-glow/20 bg-background/50 font-mono text-sm placeholder:text-muted-foreground/50 focus-visible:border-cyan-glow/50 focus-visible:ring-cyan-glow/20"
          disabled={loading}
        />
      </div>

      {/* Temperature Slider */}
      <div className="mb-4 p-3 rounded-md border border-cyan-glow/10 bg-background/20">
        <div className="flex items-center justify-between mb-2">
          <label className="text-xs font-mono text-muted-foreground tracking-wider">
            TEMPERATURE
          </label>
          <span className={cn(
            'text-sm font-mono font-bold',
            `text-${tempColor(customTemp[0])}`
          )}>
            {customTemp[0].toFixed(2)}
          </span>
        </div>
        <Slider
          value={customTemp}
          onValueChange={setCustomTemp}
          min={0}
          max={2}
          step={0.1}
          className="w-full"
        />
        <div className="flex justify-between mt-1">
          <span className="text-[10px] font-mono text-cyan-glow/50">PRECISE</span>
          <span className="text-[10px] font-mono text-amber-glow/50">BALANCED</span>
          <span className="text-[10px] font-mono text-rose-glow/50">CREATIVE</span>
        </div>
      </div>

      {/* Action Buttons */}
      <div className="flex gap-2 mb-4">
        <Button
          onClick={handleGenerate}
          disabled={loading || !prompt.trim()}
          className="relative overflow-hidden bg-cyan-glow/20 text-cyan-glow border border-cyan-glow/30 hover:bg-cyan-glow/30 font-mono font-bold tracking-wider text-xs"
        >
          {loading ? (
            <motion.div
              className="flex items-center gap-1"
              animate={{ opacity: [0.5, 1, 0.5] }}
              transition={{ duration: 1.5, repeat: Infinity }}
            >
              <Thermometer className="w-3 h-3" />
              GENERATING...
            </motion.div>
          ) : (
            <div className="flex items-center gap-1.5">
              <Play className="w-3 h-3" />
              COMPARE 3 TEMPS
            </div>
          )}
        </Button>
        <Button
          onClick={handleCustomGenerate}
          disabled={loading || !prompt.trim()}
          variant="outline"
          className="border-cyan-glow/20 text-cyan-glow/70 hover:bg-cyan-glow/10 font-mono text-xs"
        >
          CUSTOM TEMP
        </Button>
        {results.length > 0 && (
          <Button
            variant="ghost"
            size="sm"
            onClick={handleReset}
            className="text-cyan-glow/50 hover:text-cyan-glow font-mono text-xs ml-auto"
          >
            <RotateCcw className="w-3 h-3 mr-1" />
            RESET
          </Button>
        )}
      </div>

      {/* Results - Side by Side */}
      <AnimatePresence mode="wait">
        {results.length > 0 && (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            className={cn(
              'grid gap-3',
              results.length === 3 ? 'grid-cols-1 sm:grid-cols-3' : 'grid-cols-1'
            )}
          >
            {results.map((result, i) => {
              const preset = tempPresets[i]
              const Icon = preset?.icon || Thermometer
              const isLow = result.temperature <= 0.4
              const isMid = result.temperature > 0.4 && result.temperature <= 1.2
              const borderColor = isLow ? 'border-cyan-glow/20' : isMid ? 'border-amber-glow/20' : 'border-rose-glow/20'
              const textColor = isLow ? 'text-cyan-glow' : isMid ? 'text-amber-glow' : 'text-rose-glow'
              const bgColor = isLow ? 'bg-cyan-glow/5' : isMid ? 'bg-amber-glow/5' : 'bg-rose-glow/5'

              return (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.15 }}
                  className={cn(
                    'rounded-md border p-3',
                    borderColor,
                    bgColor
                  )}
                >
                  <div className="flex items-center gap-2 mb-2">
                    <Icon className={cn('w-4 h-4', textColor)} />
                    <span className={cn('text-xs font-mono font-bold', textColor)}>
                      {result.label}
                    </span>
                    <CyberBadge
                      label={`T=${result.temperature.toFixed(1)}`}
                      color={isLow ? 'cyan' : isMid ? 'amber' : 'rose'}
                      variant="outline"
                    />
                  </div>
                  <p className="text-xs font-mono text-foreground/80 leading-relaxed whitespace-pre-wrap">
                    {result.output}
                  </p>
                </motion.div>
              )
            })}
          </motion.div>
        )}
      </AnimatePresence>

      {/* Empty State */}
      {results.length === 0 && !loading && (
        <div className="flex flex-col items-center justify-center py-8 text-muted-foreground/30">
          <Thermometer className="w-10 h-10 mb-2" />
          <span className="font-mono text-xs">Enter a prompt and compare temperatures</span>
          <span className="font-mono text-[10px] mt-1">See how temperature affects AI creativity</span>
        </div>
      )}

      {/* Decorative glow */}
      <div className="absolute -bottom-8 -left-8 w-24 h-24 bg-cyan-glow/5 rounded-full blur-2xl pointer-events-none" />
    </GlowingCard>
  )
}
