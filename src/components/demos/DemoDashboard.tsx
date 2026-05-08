'use client'

import { motion } from 'framer-motion'
import { Flame, Thermometer, ImageIcon } from 'lucide-react'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs'
import { RoastDemo } from './RoastDemo'
import { TemperatureLab } from './TemperatureLab'
import { ImageGenDemo } from './ImageGenDemo'
import { CyberBadge } from '@/components/shared/GlowingCard'

export function DemoDashboard() {
  return (
    <div className="space-y-4">
      {/* Section Header */}
      <motion.div
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex items-center gap-3"
      >
        <div className="flex items-center gap-2">
          <div className="w-1.5 h-8 bg-amber-glow rounded-full" />
          <h2 className="text-xl font-bold font-mono text-foreground tracking-wide">
            AI DEMOS
          </h2>
        </div>
        <CyberBadge label="INTERACTIVE" color="amber" variant="solid" />
        <CyberBadge label="LIVE" color="emerald" variant="outline" />
      </motion.div>

      {/* Tabs */}
      <Tabs defaultValue="roast" className="w-full">
        <TabsList className="bg-panel border border-panel-border w-full sm:w-auto">
          <TabsTrigger
            value="roast"
            className="data-[state=active]:bg-amber-glow/15 data-[state=active]:text-amber-glow font-mono text-xs tracking-wider gap-1.5"
          >
            <Flame className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">ROAST</span>
            <span className="sm:hidden">🔥</span>
          </TabsTrigger>
          <TabsTrigger
            value="temperature"
            className="data-[state=active]:bg-cyan-glow/15 data-[state=active]:text-cyan-glow font-mono text-xs tracking-wider gap-1.5"
          >
            <Thermometer className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">TEMP LAB</span>
            <span className="sm:hidden">🌡️</span>
          </TabsTrigger>
          <TabsTrigger
            value="image"
            className="data-[state=active]:bg-violet-glow/15 data-[state=active]:text-violet-glow font-mono text-xs tracking-wider gap-1.5"
          >
            <ImageIcon className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">IMAGE GEN</span>
            <span className="sm:hidden">🎨</span>
          </TabsTrigger>
        </TabsList>

        <TabsContent value="roast" className="mt-4">
          <motion.div
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.3 }}
          >
            <RoastDemo />
          </motion.div>
        </TabsContent>

        <TabsContent value="temperature" className="mt-4">
          <motion.div
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.3 }}
          >
            <TemperatureLab />
          </motion.div>
        </TabsContent>

        <TabsContent value="image" className="mt-4">
          <motion.div
            initial={{ opacity: 0, x: -20 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.3 }}
          >
            <ImageGenDemo />
          </motion.div>
        </TabsContent>
      </Tabs>
    </div>
  )
}
