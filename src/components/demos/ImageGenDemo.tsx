'use client'

import { useState, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { ImageIcon, Sparkles, RotateCcw, Download } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { GlowingCard, CyberBadge, PulseIndicator } from '@/components/shared/GlowingCard'
import { useMissionStore } from '@/stores/mission-store'
import { cn } from '@/lib/utils'

export function ImageGenDemo() {
  const { activeDemo, setActiveDemo, demoOutput, setDemoOutput } = useMissionStore()
  const [prompt, setPrompt] = useState('')
  const [loading, setLoading] = useState(false)
  const [progress, setProgress] = useState(0)
  const [imageUrl, setImageUrl] = useState<string | null>(null)

  const isActive = activeDemo === 'image'

  const handleGenerate = useCallback(async () => {
    if (!prompt.trim() || loading) return

    setLoading(true)
    setActiveDemo('image')
    setProgress(0)
    setImageUrl(null)

    // Simulate progress
    const progressInterval = setInterval(() => {
      setProgress((prev) => {
        if (prev >= 90) {
          clearInterval(progressInterval)
          return 90
        }
        return prev + Math.random() * 15
      })
    }, 500)

    try {
      const res = await fetch('/api/demo/image', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt: prompt.trim() }),
      })

      const data = await res.json()
      clearInterval(progressInterval)
      setProgress(100)

      if (data.image) {
        setImageUrl(data.image)
        setDemoOutput('image', data.image)
      } else {
        setDemoOutput('image', data.error || 'Image generation failed')
      }
    } catch (_e) {
      clearInterval(progressInterval)
      setProgress(0)
      setDemoOutput('image', 'Network error! Could not generate image.')
    } finally {
      setLoading(false)
    }
  }, [prompt, loading, setActiveDemo, setDemoOutput])

  const handleReset = () => {
    setPrompt('')
    setImageUrl(null)
    setProgress(0)
  }

  return (
    <GlowingCard color="violet" className="relative overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <motion.div
            animate={{ rotate: 360 }}
            transition={{ duration: 20, repeat: Infinity, ease: 'linear' }}
          >
            <Sparkles className="w-5 h-5 text-violet-glow" />
          </motion.div>
          <h3 className="text-lg font-bold font-mono text-violet-glow tracking-wide">
            AI IMAGE GENERATION
          </h3>
        </div>
        <div className="flex items-center gap-2">
          <CyberBadge label="DIFFUSION" color="violet" variant="solid" />
          {isActive && <PulseIndicator color="violet" size="sm" />}
        </div>
      </div>

      {/* Input */}
      <div className="flex gap-2 mb-4">
        <Input
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleGenerate()}
          placeholder="Describe the image you want..."
          className="border-violet-glow/20 bg-background/50 font-mono text-sm placeholder:text-muted-foreground/50 focus-visible:border-violet-glow/50 focus-visible:ring-violet-glow/20"
          disabled={loading}
        />
        <Button
          onClick={handleGenerate}
          disabled={loading || !prompt.trim()}
          className={cn(
            'relative overflow-hidden bg-violet-glow/20 text-violet-glow border border-violet-glow/30 hover:bg-violet-glow/30 font-mono font-bold tracking-wider shrink-0',
            loading && 'animate-glow-pulse'
          )}
        >
          <div className="flex items-center gap-1.5">
            <ImageIcon className="w-4 h-4" />
            {loading ? 'GEN...' : 'GENERATE'}
          </div>
        </Button>
      </div>

      {/* Image Display Area */}
      <div className="relative rounded-md border border-violet-glow/10 overflow-hidden bg-background/30">
        <AnimatePresence mode="wait">
          {loading ? (
            <motion.div
              key="loading"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="flex flex-col items-center justify-center py-16"
            >
              {/* Animated gradient placeholder */}
              <div className="relative w-full max-w-[320px] aspect-square rounded-md overflow-hidden mb-4">
                <motion.div
                  className="absolute inset-0"
                  animate={{
                    background: [
                      'linear-gradient(135deg, oklch(0.15 0.08 280) 0%, oklch(0.2 0.12 300) 50%, oklch(0.15 0.08 320) 100%)',
                      'linear-gradient(135deg, oklch(0.2 0.12 300) 0%, oklch(0.15 0.08 320) 50%, oklch(0.2 0.12 280) 100%)',
                      'linear-gradient(135deg, oklch(0.15 0.08 320) 0%, oklch(0.2 0.12 280) 50%, oklch(0.15 0.08 300) 100%)',
                    ],
                  }}
                  transition={{ duration: 3, repeat: Infinity }}
                />

                {/* Progress overlay */}
                <div className="absolute inset-0 flex flex-col items-center justify-center">
                  <motion.div
                    animate={{ scale: [1, 1.2, 1], opacity: [0.5, 1, 0.5] }}
                    transition={{ duration: 2, repeat: Infinity }}
                  >
                    <Sparkles className="w-8 h-8 text-violet-glow" />
                  </motion.div>

                  {/* Progress bar */}
                  <div className="w-32 h-1.5 bg-violet-glow/10 rounded-full mt-4 overflow-hidden">
                    <motion.div
                      className="h-full bg-violet-glow rounded-full"
                      initial={{ width: '0%' }}
                      animate={{ width: `${progress}%` }}
                      transition={{ duration: 0.3 }}
                    />
                  </div>
                  <span className="text-[10px] font-mono text-violet-glow/60 mt-1.5">
                    {Math.round(progress)}% — RENDERING
                  </span>
                </div>
              </div>
            </motion.div>
          ) : imageUrl ? (
            <motion.div
              key="image"
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0 }}
              className="p-2"
            >
              <div className="relative rounded-md overflow-hidden">
                <img
                  src={imageUrl}
                  alt={prompt}
                  className="w-full max-h-[400px] object-contain mx-auto"
                />
                {/* Glow border overlay */}
                <div className="absolute inset-0 rounded-md ring-1 ring-inset ring-violet-glow/20 pointer-events-none" />
              </div>

              {/* Image actions */}
              <div className="flex items-center justify-between mt-2">
                <span className="text-[10px] font-mono text-violet-glow/40 truncate max-w-[200px]">
                  &quot;{prompt}&quot;
                </span>
                <div className="flex gap-1">
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={handleReset}
                    className="text-violet-glow/50 hover:text-violet-glow font-mono text-xs h-7"
                  >
                    <RotateCcw className="w-3 h-3 mr-1" />
                    NEW
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="text-violet-glow/50 hover:text-violet-glow font-mono text-xs h-7"
                    onClick={() => {
                      if (imageUrl) {
                        const a = document.createElement('a')
                        a.href = imageUrl
                        a.download = 'generated-image.png'
                        a.click()
                      }
                    }}
                  >
                    <Download className="w-3 h-3 mr-1" />
                    SAVE
                  </Button>
                </div>
              </div>
            </motion.div>
          ) : (
            <motion.div
              key="empty"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="flex flex-col items-center justify-center py-16 text-muted-foreground/30"
            >
              {/* Animated gradient placeholder */}
              <div className="relative w-full max-w-[240px] aspect-video rounded-md overflow-hidden mb-3">
                <motion.div
                  className="absolute inset-0"
                  animate={{
                    background: [
                      'linear-gradient(135deg, oklch(0.12 0.06 280) 0%, oklch(0.15 0.08 300) 50%, oklch(0.12 0.06 320) 100%)',
                      'linear-gradient(135deg, oklch(0.15 0.08 300) 0%, oklch(0.12 0.06 320) 50%, oklch(0.15 0.08 280) 100%)',
                    ],
                  }}
                  transition={{ duration: 4, repeat: Infinity, repeatType: 'reverse' }}
                />
                <div className="absolute inset-0 flex items-center justify-center">
                  <ImageIcon className="w-10 h-10 text-violet-glow/20" />
                </div>
              </div>
              <span className="font-mono text-xs">Describe an image to generate</span>
              <span className="font-mono text-[10px] mt-1 text-muted-foreground/20">
                Powered by AI diffusion models
              </span>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Decorative glow */}
      <div className="absolute -top-8 -right-8 w-32 h-32 bg-violet-glow/5 rounded-full blur-2xl pointer-events-none" />
      <div className="absolute -bottom-6 -left-6 w-20 h-20 bg-violet-glow/3 rounded-full blur-xl pointer-events-none" />
    </GlowingCard>
  )
}
