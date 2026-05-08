'use client'

import { useState, useCallback, useMemo } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Search, Database, ChevronDown, ChevronUp, Braces, Network } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { GlowingCard, CyberBadge, PulseIndicator } from '@/components/shared/GlowingCard'
import { useMissionStore } from '@/stores/mission-store'
import { cn } from '@/lib/utils'

interface RAGResult {
  chunk: string
  score: number
  source: string
}

export function KnowledgePanel() {
  const { ragQuery, setRagQuery, ragResults, setRagResults } = useMissionStore()
  const [loading, setLoading] = useState(false)
  const [expandedChunks, setExpandedChunks] = useState<Set<number>>(new Set())
  const [showContextPreview, setShowContextPreview] = useState(false)

  const toggleChunk = (index: number) => {
    setExpandedChunks((prev) => {
      const next = new Set(prev)
      if (next.has(index)) {
        next.delete(index)
      } else {
        next.add(index)
      }
      return next
    })
  }

  const handleSearch = useCallback(async () => {
    if (!ragQuery.trim() || loading) return

    setLoading(true)
    setRagResults([])

    try {
      const res = await fetch('/api/rag/search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: ragQuery.trim() }),
      })

      const data = await res.json()
      if (data.results) {
        setRagResults(data.results)
      } else {
        setRagResults([])
      }
    } catch (_e) {
      setRagResults([])
    } finally {
      setLoading(false)
    }
  }, [ragQuery, loading, setRagQuery, setRagResults])

  // Highlight matching terms in chunk text
  const highlightText = (text: string, query: string) => {
    if (!query.trim()) return text

    const words = query.toLowerCase().split(/\s+/).filter(Boolean)
    if (words.length === 0) return text

    const regex = new RegExp(`(${words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`, 'gi')
    const parts = text.split(regex)

    return parts.map((part, i) => {
      if (words.some((w) => part.toLowerCase() === w)) {
        return (
          <mark key={i} className="bg-emerald-glow/20 text-emerald-glow rounded px-0.5">
            {part}
          </mark>
        )
      }
      return part
    })
  }

  // Context assembly preview
  const contextPreview = useMemo(() => {
    if (ragResults.length === 0) return ''
    return ragResults
      .map((r, i) => `[CHUNK ${i + 1}] (source: ${r.source}, score: ${(r.score * 100).toFixed(1)}%)\n${r.chunk}`)
      .join('\n\n---\n\n')
  }, [ragResults])

  // SVG embedding graph data
  const graphNodes = useMemo(() => {
    if (ragResults.length === 0) return []

    // Create a simple visualization: query node + result nodes
    const nodes = [
      { id: 'query', x: 150, y: 30, r: 12, label: 'QUERY', color: 'emerald' },
    ]

    ragResults.forEach((result, i) => {
      const angle = (Math.PI * 2 * i) / ragResults.length - Math.PI / 2
      const radius = 80
      nodes.push({
        id: `chunk-${i}`,
        x: 150 + Math.cos(angle) * radius,
        y: 120 + Math.sin(angle) * radius,
        r: 8 + result.score * 6,
        label: `C${i + 1}`,
        color: result.score > 0.7 ? 'emerald' : result.score > 0.4 ? 'amber' : 'rose',
      })
    })

    return nodes
  }, [ragResults])

  return (
    <GlowingCard color="emerald" className="relative overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <motion.div
            animate={{ scale: [1, 1.05, 1] }}
            transition={{ duration: 3, repeat: Infinity }}
          >
            <Database className="w-5 h-5 text-emerald-glow" />
          </motion.div>
          <h3 className="text-lg font-bold font-mono text-emerald-glow tracking-wide">
            RAG KNOWLEDGE PANEL
          </h3>
        </div>
        <div className="flex items-center gap-2">
          <CyberBadge label="SEMANTIC" color="emerald" variant="solid" />
          <CyberBadge label={`${ragResults.length} CHUNKS`} color="emerald" variant="outline" />
        </div>
      </div>

      {/* Search Input */}
      <div className="flex gap-2 mb-4">
        <Input
          value={ragQuery}
          onChange={(e) => setRagQuery(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
          placeholder="Semantic search query..."
          className="border-emerald-glow/20 bg-background/50 font-mono text-sm placeholder:text-muted-foreground/50 focus-visible:border-emerald-glow/50 focus-visible:ring-emerald-glow/20"
          disabled={loading}
        />
        <Button
          onClick={handleSearch}
          disabled={loading || !ragQuery.trim()}
          className="relative overflow-hidden bg-emerald-glow/20 text-emerald-glow border border-emerald-glow/30 hover:bg-emerald-glow/30 font-mono font-bold tracking-wider shrink-0"
        >
          {loading ? (
            <motion.div
              className="flex items-center gap-1"
              animate={{ opacity: [0.5, 1, 0.5] }}
              transition={{ duration: 1.5, repeat: Infinity }}
            >
              <Search className="w-4 h-4" />
              SEARCHING...
            </motion.div>
          ) : (
            <div className="flex items-center gap-1.5">
              <Search className="w-4 h-4" />
              SEARCH
            </div>
          )}
        </Button>
      </div>

      {/* Vector Similarity Graph */}
      {ragResults.length > 0 && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="mb-4 rounded-md border border-emerald-glow/10 bg-background/20 p-3"
        >
          <div className="flex items-center gap-2 mb-2">
            <Network className="w-3.5 h-3.5 text-emerald-glow/60" />
            <span className="text-[10px] font-mono text-emerald-glow/60 tracking-wider">VECTOR SIMILARITY GRAPH</span>
          </div>
          <svg viewBox="0 0 300 200" className="w-full max-w-[300px] mx-auto" style={{ height: '160px' }}>
            {/* Connection lines */}
            {graphNodes.slice(1).map((node, i) => {
              const queryNode = graphNodes[0]
              const opacity = ragResults[i]?.score || 0
              return (
                <motion.line
                  key={`line-${i}`}
                  x1={queryNode.x}
                  y1={queryNode.y}
                  x2={node.x}
                  y2={node.y}
                  stroke="oklch(0.7 0.18 155)"
                  strokeWidth={opacity * 2.5}
                  strokeOpacity={opacity * 0.6}
                  strokeDasharray="4 2"
                  initial={{ pathLength: 0 }}
                  animate={{ pathLength: 1 }}
                  transition={{ duration: 0.5, delay: i * 0.1 }}
                />
              )
            })}

            {/* Nodes */}
            {graphNodes.map((node, i) => {
              const colorMap = {
                emerald: { fill: 'oklch(0.7 0.18 155)', glow: 'oklch(0.7 0.18 155 / 20%)' },
                amber: { fill: 'oklch(0.78 0.15 80)', glow: 'oklch(0.78 0.15 80 / 20%)' },
                rose: { fill: 'oklch(0.7 0.2 20)', glow: 'oklch(0.7 0.2 20 / 20%)' },
              }
              const colors = colorMap[node.color as keyof typeof colorMap]

              return (
                <motion.g
                  key={node.id}
                  initial={{ opacity: 0, scale: 0 }}
                  animate={{ opacity: 1, scale: 1 }}
                  transition={{ delay: i * 0.1, duration: 0.3 }}
                >
                  <circle
                    cx={node.x}
                    cy={node.y}
                    r={node.r + 4}
                    fill={colors.glow}
                  />
                  <circle
                    cx={node.x}
                    cy={node.y}
                    r={node.r}
                    fill={colors.fill}
                    opacity={0.9}
                  />
                  <text
                    x={node.x}
                    y={node.y + 1}
                    textAnchor="middle"
                    dominantBaseline="middle"
                    className="fill-background text-[8px] font-bold font-mono"
                  >
                    {node.label}
                  </text>
                </motion.g>
              )
            })}
          </svg>
        </motion.div>
      )}

      {/* Search Results */}
      <div className="space-y-2 max-h-96 overflow-y-auto custom-scrollbar">
        <AnimatePresence>
          {ragResults.length > 0 ? (
            ragResults.map((result, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, x: -20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: 20 }}
                transition={{ delay: i * 0.1 }}
                className="rounded-md border border-emerald-glow/10 bg-background/20 overflow-hidden"
              >
                {/* Result Header */}
                <button
                  onClick={() => toggleChunk(i)}
                  className="w-full flex items-center justify-between p-3 hover:bg-emerald-glow/5 transition-colors"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <Database className="w-3.5 h-3.5 text-emerald-glow/60 shrink-0" />
                    <span className="text-xs font-mono text-emerald-glow/80 truncate">
                      {result.source}
                    </span>
                  </div>
                  <div className="flex items-center gap-2 shrink-0 ml-2">
                    {/* Relevance bar */}
                    <div className="w-16 h-1.5 bg-emerald-glow/10 rounded-full overflow-hidden">
                      <motion.div
                        className="h-full rounded-full"
                        style={{
                          backgroundColor:
                            result.score > 0.7
                              ? 'oklch(0.7 0.18 155)'
                              : result.score > 0.4
                                ? 'oklch(0.78 0.15 80)'
                                : 'oklch(0.7 0.2 20)',
                        }}
                        initial={{ width: '0%' }}
                        animate={{ width: `${result.score * 100}%` }}
                        transition={{ duration: 0.5, delay: i * 0.1 }}
                      />
                    </div>
                    <span className="text-[10px] font-mono text-emerald-glow/60 w-10 text-right">
                      {(result.score * 100).toFixed(0)}%
                    </span>
                    {expandedChunks.has(i) ? (
                      <ChevronUp className="w-3.5 h-3.5 text-emerald-glow/40" />
                    ) : (
                      <ChevronDown className="w-3.5 h-3.5 text-emerald-glow/40" />
                    )}
                  </div>
                </button>

                {/* Chunk Text */}
                <AnimatePresence>
                  {expandedChunks.has(i) && (
                    <motion.div
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: 'auto', opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      transition={{ duration: 0.2 }}
                      className="overflow-hidden"
                    >
                      <div className="px-3 pb-3 pt-1 border-t border-emerald-glow/5">
                        <p className="text-xs font-mono text-foreground/70 leading-relaxed">
                          {highlightText(result.chunk, ragQuery)}
                        </p>
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
              </motion.div>
            ))
          ) : !loading ? (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="flex flex-col items-center justify-center py-8 text-muted-foreground/30"
            >
              <Database className="w-10 h-10 mb-2" />
              <span className="font-mono text-xs">Search the knowledge base</span>
              <span className="font-mono text-[10px] mt-1">Semantic vector search across documents</span>
            </motion.div>
          ) : null}
        </AnimatePresence>
      </div>

      {/* Context Assembly Preview */}
      {ragResults.length > 0 && (
        <div className="mt-4">
          <button
            onClick={() => setShowContextPreview(!showContextPreview)}
            className="flex items-center gap-2 text-[10px] font-mono text-emerald-glow/50 hover:text-emerald-glow/80 transition-colors"
          >
            <Braces className="w-3 h-3" />
            {showContextPreview ? 'HIDE' : 'SHOW'} CONTEXT ASSEMBLY
            {showContextPreview ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
          </button>

          <AnimatePresence>
            {showContextPreview && (
              <motion.div
                initial={{ height: 0, opacity: 0 }}
                animate={{ height: 'auto', opacity: 1 }}
                exit={{ height: 0, opacity: 0 }}
                className="overflow-hidden"
              >
                <div className="mt-2 rounded-md border border-emerald-glow/10 bg-background/30 p-3 max-h-48 overflow-y-auto custom-scrollbar">
                  <pre className="text-[10px] font-mono text-emerald-glow/60 whitespace-pre-wrap leading-relaxed">
                    {contextPreview}
                  </pre>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      )}

      {/* Decorative glow */}
      <div className="absolute -bottom-8 -right-8 w-28 h-28 bg-emerald-glow/5 rounded-full blur-2xl pointer-events-none" />
    </GlowingCard>
  )
}
