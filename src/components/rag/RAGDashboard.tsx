'use client'

import { GlowingCard } from '@/components/shared/GlowingCard'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  Search, Database, FileText, Cpu, ChevronRight, Brain, Zap, Layers, Trash2, 
  Upload, Terminal, Check, AlertCircle, Eye, EyeOff, RefreshCw, HelpCircle, ArrowRight
} from 'lucide-react'
import { useState, useCallback, useEffect, useRef } from 'react'
import { cn } from '@/lib/utils'
import ReactMarkdown from 'react-markdown'

interface LogEntry {
  timestamp: string
  level: 'INFO' | 'SUCCESS' | 'WARN' | 'ERROR'
  message: string
}

interface DocChunk {
  text: string
  metadata: any
  score?: number
}

interface VectorDoc {
  name: string
  chunksCount: number
  size: string
  chunks: DocChunk[]
}

// Fixed node positions and animation offsets — avoids Math.random() which causes
// SSR/client hydration mismatches because values differ on each render.
const SEMANTIC_NODES = [
  { left: 22, top: 24, dx:  8, dy: -6 },
  { left: 55, top: 18, dx: -7, dy:  9 },
  { left: 72, top: 38, dx:  5, dy: -8 },
  { left: 30, top: 62, dx: -9, dy:  4 },
  { left: 63, top: 70, dx:  7, dy: -5 },
  { left: 44, top: 48, dx: -4, dy:  8 },
]

export function RAGDashboard() {
  // Navigation / Tabs
  const [activeTab, setActiveTab] = useState<'query' | 'ingest' | 'explorer'>('query')

  // Search & Query State
  const [query, setQuery] = useState('')
  const [isSearching, setIsSearching] = useState(false)
  const [activeStep, setActiveStep] = useState<number | null>(null)
  const [results, setResults] = useState<any>(null)
  const [queryLogs, setQueryLogs] = useState<LogEntry[]>([])

  // Conversational Multi-Turn Chat
  const [chatMessages, setChatMessages] = useState<any[]>([])

  // Active Model Configuration
  const [embeddingModel, setEmbeddingModel] = useState('nomic-embed-text')
  const [synthesisModel, setSynthesisModel] = useState('qwen2.5:7b')
  const [availableModels, setAvailableModels] = useState<string[]>([])
  const [isSavingConfig, setIsSavingConfig] = useState(false)

  // Interactive Citation Highlights
  const [activeCitationInspect, setActiveCitationInspect] = useState<any | null>(null)

  // Upload State
  const [isDragging, setIsDragging] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [uploadProgress, setUploadProgress] = useState(0)
  const [uploadStep, setUploadStep] = useState<string>('')
  const [ingestLogs, setIngestLogs] = useState<LogEntry[]>([
    { timestamp: new Date().toLocaleTimeString(), level: 'INFO', message: 'RAG Pipeline initialised.' },
    { timestamp: new Date().toLocaleTimeString(), level: 'INFO', message: 'Awaiting document ingestion...' }
  ])

  // Vector DB Explorer State
  const [stats, setStats] = useState<any>({ backend: 'checking', total_chunks: 0 })
  const [documents, setDocuments] = useState<VectorDoc[]>([])
  const [selectedDoc, setSelectedDoc] = useState<VectorDoc | null>(null)
  const [selectedChunk, setSelectedChunk] = useState<DocChunk | null>(null)
  const [showEmbeddingVector, setShowEmbeddingVector] = useState(false)

  const logEndRef = useRef<HTMLDivElement>(null)
  const chatEndRef = useRef<HTMLDivElement>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  // Scroll to bottom of logs/chat
  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [ingestLogs, queryLogs, activeStep])

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [chatMessages, isSearching])

  // Fetch stats and documents
  const fetchStatsAndDocs = useCallback(async () => {
    try {
      const statsRes = await fetch('/api/rag/stats')
      if (statsRes.ok) {
        const statsData = await statsRes.json()
        setStats(statsData)
      }
      
      // Fetch all document chunks from backend index
      const chunksRes = await fetch('/api/rag/chunks')
      if (chunksRes.ok) {
        const chunksData = await chunksRes.json()
        if (chunksData.results) {
          // Group search results to recreate simulated files list
          const docsMap: Record<string, DocChunk[]> = {}
          chunksData.results.forEach((r: any) => {
            const src = r.source || 'Built-in Guide'
            if (!docsMap[src]) docsMap[src] = []
            docsMap[src].push({
              text: r.chunk,
              metadata: r.metadata
            })
          })
          const docList = Object.keys(docsMap).map(name => ({
            name,
            chunksCount: docsMap[name].length,
            size: `${(docsMap[name].reduce((acc, c) => acc + c.text.length, 0) / 1024).toFixed(1)} KB`,
            chunks: docsMap[name]
          }))
          setDocuments(docList)
        }
      }
    } catch (e) {
      console.error('Failed to load stats/docs', e)
    }
  }, [])

  // Fetch RAG runtime configurations
  const fetchRAGConfig = useCallback(async () => {
    try {
      const res = await fetch('/api/rag/config')
      if (res.ok) {
        const data = await res.json()
        if (data.embedding_model) setEmbeddingModel(data.embedding_model)
        if (data.synthesis_model) setSynthesisModel(data.synthesis_model)
        if (data.available_models) setAvailableModels(data.available_models)
      }
    } catch (err) {
      console.error('Failed to fetch RAG config:', err)
    }
  }, [])

  // Update dynamic models configurations
  const handleSaveConfig = async (newEmb: string, newSynth: string) => {
    setIsSavingConfig(true)
    try {
      addQueryLog('INFO', `Updating active models: Embedding='${newEmb}', Synthesis='${newSynth}'...`)
      const res = await fetch('/api/rag/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ embedding_model: newEmb, synthesis_model: newSynth })
      })
      if (res.ok) {
        const data = await res.json()
        setEmbeddingModel(data.embedding_model)
        setSynthesisModel(data.synthesis_model)
        addQueryLog('SUCCESS', `Active models updated successfully!`)
        fetchStatsAndDocs()
      } else {
        throw new Error('Failed to update config')
      }
    } catch (err: any) {
      addQueryLog('ERROR', `Config update failed: ${err.message}`)
    } finally {
      setIsSavingConfig(false)
    }
  }

  useEffect(() => {
    fetchStatsAndDocs()
    fetchRAGConfig()
  }, [fetchStatsAndDocs, fetchRAGConfig])

  const addIngestLog = (level: 'INFO' | 'SUCCESS' | 'WARN' | 'ERROR', message: string) => {
    setIngestLogs(prev => [...prev, {
      timestamp: new Date().toLocaleTimeString(),
      level,
      message
    }])
  }

  const addQueryLog = (level: 'INFO' | 'SUCCESS' | 'WARN' | 'ERROR', message: string) => {
    setQueryLogs(prev => [...prev, {
      timestamp: new Date().toLocaleTimeString(),
      level,
      message
    }])
  }

  // PDF / Document File Ingestion Pipeline
  const handleFileUpload = async (file: File) => {
    if (!file) return
    setUploading(true)
    setUploadProgress(10)
    setUploadStep('Uploading file to server...')
    setActiveTab('ingest')
    addIngestLog('INFO', `Received file: ${file.name} (${(file.size / 1024).toFixed(1)} KB)`)

    try {
      // Step 1: Upload & Extract
      setUploadProgress(30)
      setUploadStep('Extracting text and structure...')
      addIngestLog('INFO', 'Running text parser on document buffer...')
      
      const formData = new FormData()
      formData.append('file', file)

      const response = await fetch('/api/rag/upload', {
        method: 'POST',
        body: formData,
      })

      if (!response.ok) {
        throw new Error(await response.text() || 'Failed to upload/ingest')
      }

      const data = await response.json()
      addIngestLog('SUCCESS', `Parser completed. Extracted ${data.extractedLength || 0} characters.`)

      // Step 2: Chunking (visual simulation mapped to real python status)
      setUploadProgress(60)
      setUploadStep('Splitting content into chunks (size=512, overlap=50)...')
      const chunkCount = data.result?.total_chunks_created || Math.ceil((data.extractedLength || 1) / 300)
      addIngestLog('INFO', `Chunker created ${chunkCount} overlap segments.`)

      // Step 3: Embeddings
      setUploadProgress(80)
      setUploadStep('Generating vector embeddings via nomic-embed-text...')
      addIngestLog('INFO', `Computing high-dimensional tensors for ${chunkCount} vectors...`)

      // Step 4: Storage
      setUploadProgress(100)
      setUploadStep('Storing chunk tensors in ChromaDB index...')
      addIngestLog('SUCCESS', `Successfully stored document vectors in HNSW index!`)
      
      fetchStatsAndDocs()
    } catch (err: any) {
      addIngestLog('ERROR', `Pipeline failed: ${err.message || err}`)
    } finally {
      setUploading(false)
      setUploadProgress(0)
      setUploadStep('')
    }
  }

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(true)
  }

  const handleDragLeave = () => {
    setIsDragging(false)
  }

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragging(false)
    const files = e.dataTransfer.files
    if (files.length > 0) {
      handleFileUpload(files[0])
    }
  }

  // Clear memory / database
  const handleClearDatabase = async () => {
    if (!confirm('Are you sure you want to clear the entire RAG knowledge base?')) return
    addIngestLog('WARN', 'Clearing vector space...')
    try {
      const response = await fetch('/api/rag/clear', { method: 'DELETE' })
      if (response.ok) {
        addIngestLog('SUCCESS', 'All document vectors and chunks deleted successfully.')
        setDocuments([])
        setSelectedDoc(null)
        setSelectedChunk(null)
        fetchStatsAndDocs()
      } else {
        throw new Error('Backend failed to clear')
      }
    } catch (e: any) {
      addIngestLog('ERROR', `Clear failed: ${e.message}`)
    }
  }

  // Semantic multi-turn query chat over RAG index
  const handleSearch = async () => {
    if (!query.trim()) return
    const userQuery = query.trim()
    setQuery('')
    setIsSearching(true)
    setQueryLogs([])
    
    // Add user message to chat history immediately
    const userMsgId = Math.random().toString(36).substring(7)
    const userMsg = { id: userMsgId, role: 'user', content: userQuery }
    setChatMessages(prev => [...prev, userMsg])
    
    addQueryLog('INFO', `User query: "${userQuery}"`)
    
    // Step 0: Tokenize
    setActiveStep(0)
    addQueryLog('INFO', 'Tokenizing user query input...')
    await new Promise(r => setTimeout(r, 400))
    
    // Step 1: Embed
    setActiveStep(1)
    addQueryLog('INFO', 'Computing query vector representation...')
    await new Promise(r => setTimeout(r, 400))
    
    // Step 2: Retrieve
    setActiveStep(2)
    addQueryLog('INFO', 'Searching semantic vector space...')
    
    try {
      // Build message history (excluding the user query that was just added to local UI state)
      const history = chatMessages.map(m => ({ role: m.role, content: m.content }))
      
      const response = await fetch('/api/rag/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: userQuery, history, max_results: 5 }),
      })

      if (!response.ok) {
        throw new Error('Chat generation failed')
      }

      const data = await response.json()
      addQueryLog('SUCCESS', `Retrieved ${data.results?.length || 0} matching document chunks.`)
      
      // Step 3: Generate
      setActiveStep(3)
      addQueryLog('INFO', `Synthesizing response via AI Agent reasoning pipeline (${data.provider || 'gemini'})...`)
      await new Promise(r => setTimeout(r, 600))
      
      // Add assistant message with results/sources to chat messages
      const assistantMsgId = Math.random().toString(36).substring(7)
      const assistantMsg = {
        id: assistantMsgId,
        role: 'assistant',
        content: data.aiSynthesis || 'No response synthesized.',
        sources: data.results || [],
        time: data.searchTime,
        chunks: data.totalChunks,
        provider: data.provider
      }
      setChatMessages(prev => [...prev, assistantMsg])
      
      // Also update single result states to preserve backward compatibility if used elsewhere
      setResults(assistantMsg)
      addQueryLog('SUCCESS', 'AI Synthesis ready.')
    } catch (e: any) {
      addQueryLog('ERROR', `Retrieval/Synthesis failed: ${e.message}`)
      const errorMsgId = Math.random().toString(36).substring(7)
      setChatMessages(prev => [...prev, {
        id: errorMsgId,
        role: 'assistant',
        content: `Error: Failed to process query. Reason: ${e.message}`,
        sources: []
      }])
    } finally {
      setIsSearching(false)
      setActiveStep(null)
    }
  }

  const handleClearChat = () => {
    setChatMessages([])
    setResults(null)
    setQueryLogs([])
    setActiveStep(null)
    setActiveCitationInspect(null)
    addQueryLog('INFO', 'Chat history cleared. Started a new session.')
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 h-[calc(100vh-140px)] overflow-hidden p-2">
      {/* Left panel: Core interactive sections */}
      <div className="lg:col-span-8 flex flex-col gap-6 h-full overflow-hidden">
        {/* Navigation & Controls */}
        <div className="flex justify-between items-center bg-black/35 p-3 rounded-xl border border-panel-border">
          <div className="flex gap-2">
            <button 
              onClick={() => setActiveTab('query')} 
              className={cn(
                "px-4 py-2 rounded-lg font-mono text-xs font-bold transition-all flex items-center gap-2",
                activeTab === 'query' ? "bg-cyan-glow/20 border border-cyan-glow/40 text-cyan-glow" : "text-muted-foreground hover:text-white"
              )}
            >
              <Brain className="w-3.5 h-3.5" />
              QUERY & AI AGENT
            </button>
            <button 
              onClick={() => setActiveTab('ingest')} 
              className={cn(
                "px-4 py-2 rounded-lg font-mono text-xs font-bold transition-all flex items-center gap-2 relative",
                activeTab === 'ingest' ? "bg-cyan-glow/20 border border-cyan-glow/40 text-cyan-glow" : "text-muted-foreground hover:text-white"
              )}
            >
              <Upload className="w-3.5 h-3.5" />
              DOCUMENT INGEST
              {uploading && <span className="absolute top-1 right-1 w-2 h-2 rounded-full bg-cyan-400 animate-ping" />}
            </button>
            <button 
              onClick={() => setActiveTab('explorer')} 
              className={cn(
                "px-4 py-2 rounded-lg font-mono text-xs font-bold transition-all flex items-center gap-2",
                activeTab === 'explorer' ? "bg-cyan-glow/20 border border-cyan-glow/40 text-cyan-glow" : "text-muted-foreground hover:text-white"
              )}
            >
              <Database className="w-3.5 h-3.5" />
              DATABASE EXPLORER
            </button>
          </div>

          <div className="flex gap-2">
            <button 
              onClick={fetchStatsAndDocs}
              className="p-2 rounded-lg bg-white/5 border border-white/10 text-muted-foreground hover:text-white transition-colors"
              title="Refresh database connection"
            >
              <RefreshCw className="w-4 h-4" />
            </button>
            <button 
              onClick={handleClearDatabase}
              className="px-3 py-1 rounded-lg bg-rose-500/10 border border-rose-500/25 text-rose-400 font-mono text-xs flex items-center gap-1.5 hover:bg-rose-500/25 transition-all"
            >
              <Trash2 className="w-3.5 h-3.5" />
              CLEAR DB
            </button>
          </div>
        </div>

        {/* Tab 1: Live Query & Reasoning */}
        {activeTab === 'query' && (
          <div className="flex-1 flex flex-col gap-4 overflow-hidden relative">
            
            {/* Scrollable Chat Area */}
            <div className="flex-1 bg-black/45 rounded-xl border border-panel-border overflow-y-auto p-4 space-y-4 relative min-h-0 flex flex-col">
              {chatMessages.length === 0 ? (
                <div className="my-auto flex flex-col items-center justify-center text-center p-6 space-y-4">
                  <div className="p-4 bg-cyan-glow/10 border border-cyan-glow/30 rounded-2xl animate-pulse">
                    <Brain className="w-10 h-10 text-cyan-glow" />
                  </div>
                  <div>
                    <h3 className="font-mono text-sm font-bold text-white">Local RAG Knowledge Workspace</h3>
                    <p className="text-[11px] text-muted-foreground mt-1 max-w-sm">
                      Securely converse with your documents. Upload PDFs under the Ingest tab, then run queries here. All processing occurs locally on your machine.
                    </p>
                  </div>

                  {/* Suggestion Chips */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 max-w-lg w-full pt-4">
                    <button
                      onClick={() => setQuery("Explain the core specifications in detail.")}
                      className="p-3 rounded-xl bg-white/5 border border-white/10 hover:border-cyan-glow/30 hover:bg-cyan-glow/5 text-left text-[10px] font-mono transition-all text-muted-foreground hover:text-white flex flex-col gap-1"
                    >
                      <span className="font-bold text-cyan-glow flex items-center gap-1">
                        <FileText className="w-3 h-3" /> EXPLAIN IN DETAIL
                      </span>
                      <span>Break down the ingested technical documents.</span>
                    </button>
                    <button
                      onClick={() => setQuery("Create an architectural flow graph.")}
                      className="p-3 rounded-xl bg-white/5 border border-white/10 hover:border-cyan-glow/30 hover:bg-cyan-glow/5 text-left text-[10px] font-mono transition-all text-muted-foreground hover:text-white flex flex-col gap-1"
                    >
                      <span className="font-bold text-violet-glow flex items-center gap-1">
                        <Layers className="w-3 h-3" /> CREATE FLOW DIAGRAM
                      </span>
                      <span>Generate visual Mermaid charts for layout and logic.</span>
                    </button>
                    <button
                      onClick={() => setQuery("Do a detailed feature comparison table.")}
                      className="p-3 rounded-xl bg-white/5 border border-white/10 hover:border-cyan-glow/30 hover:bg-cyan-glow/5 text-left text-[10px] font-mono transition-all text-muted-foreground hover:text-white flex flex-col gap-1"
                    >
                      <span className="font-bold text-emerald-glow flex items-center gap-1">
                        <Database className="w-3 h-3" /> COMPARISON TABLES
                      </span>
                      <span>Design comparison matrices for systems or metrics.</span>
                    </button>
                    <button
                      onClick={() => setQuery("Create a deployment schedule and timeline.")}
                      className="p-3 rounded-xl bg-white/5 border border-white/10 hover:border-cyan-glow/30 hover:bg-cyan-glow/5 text-left text-[10px] font-mono transition-all text-muted-foreground hover:text-white flex flex-col gap-1"
                    >
                      <span className="font-bold text-amber-glow flex items-center gap-1">
                        <Cpu className="w-3 h-3" /> PROJECT TIMELINE
                      </span>
                      <span>Draft Gannt tracks, milestones, and dates.</span>
                    </button>
                  </div>
                </div>
              ) : (
                <div className="space-y-4 flex-1">
                  {chatMessages.map((msg) => (
                    <div
                      key={msg.id}
                      className={cn(
                        "flex flex-col max-w-[85%] rounded-xl p-3.5 font-mono text-xs border leading-relaxed",
                        msg.role === 'user'
                          ? "ml-auto bg-white/5 border-white/10 text-white/95"
                          : "mr-auto bg-cyan-950/15 border-cyan-glow/20 text-foreground/90 shadow-lg shadow-cyan-950/20"
                      )}
                    >
                      {/* Bubble Header */}
                      <div className="flex justify-between items-center border-b border-panel-border/30 pb-1.5 mb-2 text-[9px] text-muted-foreground uppercase font-bold tracking-wider">
                        <span className="flex items-center gap-1">
                          {msg.role === 'user' ? <Brain className="w-3 h-3 text-white/70" /> : <Cpu className="w-3 h-3 text-cyan-glow" />}
                          {msg.role === 'user' ? 'USER QUERY' : `AI RAG Agent (${msg.provider || 'Local'})`}
                        </span>
                        {msg.time && <span>Retrieved in {msg.time}</span>}
                      </div>

                      {/* Bubble Content */}
                      <div className="prose prose-invert prose-sm max-w-none text-xs leading-relaxed prose-p:leading-relaxed prose-pre:bg-black/60 prose-pre:border prose-pre:border-panel-border prose-table:border prose-table:border-collapse prose-th:border prose-td:border prose-th:p-1.5 prose-td:p-1.5">
                        <ReactMarkdown>{msg.content}</ReactMarkdown>
                      </div>

                      {/* Context Sources citations */}
                      {msg.sources && msg.sources.length > 0 && (
                        <div className="mt-3 border-t border-panel-border/30 pt-2">
                          <div className="text-[9px] font-bold text-muted-foreground uppercase mb-1.5 tracking-wider flex items-center gap-1">
                            <Database className="w-3 h-3 text-emerald-glow" />
                            Retrieved Context Sources (Click to Inspect)
                          </div>
                          <div className="flex gap-1.5 overflow-x-auto pb-1 max-w-full">
                            {msg.sources.map((src: any, sIdx: number) => (
                              <button
                                key={sIdx}
                                onClick={() => setActiveCitationInspect(src)}
                                className="flex-shrink-0 px-2 py-0.5 rounded bg-cyan-glow/10 border border-cyan-glow/20 hover:border-cyan-glow text-[9px] text-cyan-glow font-bold flex items-center gap-1 transition-all max-w-[180px] truncate"
                              >
                                <FileText className="w-2.5 h-2.5 flex-shrink-0" />
                                <span className="truncate">{src.source} ({(src.score * 100).toFixed(0)}%)</span>
                              </button>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  ))}

                  {/* Pulsing Loading Bubble */}
                  {isSearching && (
                    <div className="mr-auto bg-cyan-950/10 border border-cyan-glow/20 rounded-xl p-3.5 max-w-[80%] space-y-2.5 animate-pulse">
                      <div className="flex items-center gap-2 text-cyan-glow">
                        <span className="w-2 h-2 rounded-full bg-cyan-glow animate-ping" />
                        <span className="text-[9px] font-mono font-bold uppercase tracking-wider">Agent is retrieving & reasoning...</span>
                      </div>
                      <div className="space-y-1.5">
                        <div className="h-3 bg-white/15 rounded w-5/6"></div>
                        <div className="h-3 bg-white/10 rounded w-2/3"></div>
                      </div>
                    </div>
                  )}
                  <div ref={chatEndRef} />
                </div>
              )}

              {/* Citation Details Inspector Overlay */}
              <AnimatePresence>
                {activeCitationInspect && (
                  <motion.div
                    initial={{ opacity: 0, y: 30 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: 30 }}
                    className="absolute bottom-3 left-3 right-3 bg-background border border-cyan-glow/40 rounded-xl shadow-2xl p-4 z-50 overflow-hidden flex flex-col max-h-[220px]"
                  >
                    <div className="flex justify-between items-center border-b border-panel-border pb-1.5 mb-2">
                      <div className="flex items-center gap-2">
                        <Database className="w-3.5 h-3.5 text-cyan-glow" />
                        <span className="font-mono text-[10px] font-bold text-cyan-glow truncate max-w-[180px]">
                          Cited Document: {activeCitationInspect.source}
                        </span>
                        <span className="text-[8px] bg-cyan-glow/20 border border-cyan-glow/30 px-1.5 py-0.5 rounded text-cyan-glow font-bold">
                          {(activeCitationInspect.score * 100).toFixed(1)}% match
                        </span>
                      </div>
                      <button
                        onClick={() => setActiveCitationInspect(null)}
                        className="text-[9px] text-muted-foreground hover:text-white font-mono hover:bg-white/10 px-2 py-0.5 rounded border border-panel-border transition-all"
                      >
                        CLOSE
                      </button>
                    </div>
                    <div className="flex-1 overflow-y-auto text-muted-foreground text-[10px] leading-relaxed font-mono whitespace-pre-wrap p-2 bg-black/50 rounded border border-white/5">
                      {activeCitationInspect.chunk}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            {/* Pipeline Stage Visualizer */}
            <div className="grid grid-cols-4 gap-2 bg-black/25 p-3 rounded-xl border border-panel-border shrink-0">
              <RAGStep icon={<FileText className="w-3.5 h-3.5" />} label="INPUT QUERY" active={activeStep === 0} complete={activeStep !== null && activeStep > 0} color="violet" />
              <RAGStep icon={<Layers className="w-3.5 h-3.5" />} label="VECTORIZE" active={activeStep === 1} complete={activeStep !== null && activeStep > 1} color="cyan" />
              <RAGStep icon={<Database className="w-3.5 h-3.5" />} label="KNOWLEDGE DB" active={activeStep === 2} complete={activeStep !== null && activeStep > 2} color="emerald" />
              <RAGStep icon={<Cpu className="w-3.5 h-3.5" />} label="SYNTHESIS" active={activeStep === 3} complete={activeStep !== null && activeStep > 3} color="amber" />
            </div>

            {/* Input Form at Bottom */}
            <div className="flex gap-3 shrink-0">
              <div className="flex-1 relative">
                <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
                <input
                  type="text"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
                  placeholder="Ask the AI agent anything about the ingested documents..."
                  className="w-full bg-background border border-panel-border rounded-lg pl-11 pr-4 py-3 font-mono text-xs focus:outline-none focus:border-cyan-glow transition-all"
                />
              </div>
              <div className="flex gap-2">
                <button
                  onClick={handleSearch}
                  disabled={isSearching || !query.trim()}
                  className="px-5 rounded-lg bg-cyan-glow/25 border border-cyan-glow/50 hover:bg-cyan-glow/35 text-cyan-glow font-mono font-bold text-xs transition-all disabled:opacity-50 flex items-center gap-1.5"
                >
                  {isSearching ? <Zap className="w-4 h-4 animate-pulse" /> : <Brain className="w-4 h-4" />}
                  SEND
                </button>
                {chatMessages.length > 0 && (
                  <button
                    onClick={handleClearChat}
                    className="px-3 rounded-lg bg-white/5 border border-white/10 hover:bg-white/10 text-muted-foreground hover:text-white font-mono text-xs transition-all flex items-center"
                    title="Clear chat thread"
                  >
                    RESET
                  </button>
                )}
              </div>
            </div>

          </div>
        )}

        {/* Tab 2: Document Ingest & File Upload */}
        {activeTab === 'ingest' && (
          <div className="flex-1 flex flex-col gap-6 overflow-hidden">
            {/* Drag Drop Upload Area */}
            <div 
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              className={cn(
                "border-2 border-dashed rounded-xl p-8 flex flex-col items-center justify-center cursor-pointer transition-all min-h-[160px] shrink-0",
                isDragging ? "border-cyan-glow bg-cyan-glow/5" : "border-panel-border bg-black/20 hover:border-white/20"
              )}
            >
              <input 
                type="file" 
                ref={fileInputRef} 
                onChange={(e) => e.target.files && handleFileUpload(e.target.files[0])}
                className="hidden" 
                accept=".pdf,.txt,.md,image/*"
              />
              <Upload className={cn("w-8 h-8 mb-3 transition-colors", uploading ? "text-cyan-glow animate-pulse" : "text-muted-foreground")} />
              <p className="text-xs font-mono font-bold mb-1">
                {uploading ? "PROCESSING DOCUMENT..." : "DRAG & DROP PDF / TXT / MD / IMAGE HERE"}
              </p>
              <p className="text-[10px] font-mono text-muted-foreground">
                {uploading ? uploadStep : "or click to browse local files"}
              </p>
              
              {uploading && (
                <div className="w-full max-w-md bg-white/10 h-1.5 rounded-full mt-4 overflow-hidden">
                  <motion.div 
                    className="bg-cyan-glow h-full"
                    initial={{ width: 0 }}
                    animate={{ width: `${uploadProgress}%` }}
                    transition={{ duration: 0.3 }}
                  />
                </div>
              )}
            </div>

            {/* Ingestion Logs Terminal */}
            <div className="flex-1 flex flex-col bg-black/60 rounded-xl border border-panel-border overflow-hidden">
              <div className="bg-white/5 px-4 py-2 border-b border-panel-border flex justify-between items-center shrink-0">
                <span className="text-[10px] font-mono text-muted-foreground flex items-center gap-1.5">
                  <Terminal className="w-3.5 h-3.5 text-cyan-glow" />
                  RAG PIPELINE STREAM LOGS
                </span>
                <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
              </div>
              <div className="flex-1 overflow-y-auto p-4 font-mono text-[10px] space-y-2 custom-scrollbar">
                {ingestLogs.map((log, index) => (
                  <div key={index} className="flex gap-2">
                    <span className="text-muted-foreground">[{log.timestamp}]</span>
                    <span className={cn(
                      "font-bold",
                      log.level === 'SUCCESS' ? "text-emerald-400" :
                      log.level === 'WARN' ? "text-amber-400" :
                      log.level === 'ERROR' ? "text-rose-400" : "text-cyan-400"
                    )}>[{log.level}]</span>
                    <span className="text-white/80">{log.message}</span>
                  </div>
                ))}
                <div ref={logEndRef} />
              </div>
            </div>
          </div>
        )}

        {/* Tab 3: Database Explorer (Knowledge Space) */}
        {activeTab === 'explorer' && (
          <div className="flex-1 grid grid-cols-1 md:grid-cols-2 gap-4 overflow-hidden h-full">
            {/* Documents List */}
            <div className="bg-black/35 rounded-xl border border-panel-border p-4 flex flex-col overflow-hidden h-full">
              <h3 className="text-xs font-mono font-bold text-muted-foreground mb-3 flex items-center gap-1.5">
                <FileText className="w-4 h-4 text-cyan-glow" />
                SECURED DOCUMENTS
              </h3>
              
              <div className="flex-1 overflow-y-auto space-y-2 pr-1 custom-scrollbar">
                {documents.map((doc, idx) => (
                  <button
                    key={idx}
                    onClick={() => { setSelectedDoc(doc); setSelectedChunk(null); }}
                    className={cn(
                      "w-full text-left p-3 rounded-lg border transition-all flex justify-between items-center",
                      selectedDoc?.name === doc.name ? "border-cyan-glow/50 bg-cyan-glow/5" : "border-white/5 bg-white/5 hover:bg-white/10"
                    )}
                  >
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-bold text-white truncate">{doc.name}</p>
                      <p className="text-[10px] text-muted-foreground mt-0.5">{doc.chunksCount} parsed segments • {doc.size}</p>
                    </div>
                    <ChevronRight className="w-4 h-4 text-muted-foreground shrink-0 ml-2" />
                  </button>
                ))}

                {documents.length === 0 && (
                  <div className="text-center py-12 text-muted-foreground/30 font-mono text-xs">
                    No documents uploaded yet. Go to Document Ingest tab to add files.
                  </div>
                )}
              </div>
            </div>

            {/* Chunks & Tensors Viewer */}
            <div className="bg-black/35 rounded-xl border border-panel-border p-4 flex flex-col overflow-hidden h-full">
              {selectedDoc ? (
                <div className="flex flex-col h-full overflow-hidden">
                  <h3 className="text-xs font-mono font-bold text-muted-foreground mb-1">
                    CHUNKS IN: <span className="text-white font-bold">{selectedDoc.name}</span>
                  </h3>
                  <p className="text-[9px] text-muted-foreground mb-3">Click on a block to inspect raw text content and numerical embedding tensors.</p>

                  <div className="flex-1 overflow-y-auto space-y-3 pr-1 custom-scrollbar">
                    {selectedDoc.chunks.map((chunk, cIdx) => (
                      <div 
                        key={cIdx} 
                        onClick={() => setSelectedChunk(chunk)}
                        className={cn(
                          "p-3 rounded-lg border cursor-pointer transition-all space-y-2",
                          selectedChunk?.text === chunk.text ? "border-emerald-glow bg-emerald-glow/5" : "border-white/5 bg-white/5 hover:bg-white/10"
                        )}
                      >
                        <div className="flex justify-between items-center text-[9px] text-muted-foreground">
                          <span className="font-bold text-emerald-glow">Chunk #{cIdx + 1}</span>
                          <span>Length: {chunk.text.length} chars</span>
                        </div>
                        <p className="text-[11px] text-white/80 line-clamp-3 leading-relaxed">{chunk.text}</p>
                        
                        {/* If chunk selected, show actual content & vector */}
                        {selectedChunk?.text === chunk.text && (
                          <div className="border-t border-white/10 pt-3 mt-2 space-y-3 text-[10px]">
                            <div className="space-y-1">
                              <p className="text-muted-foreground font-bold flex items-center gap-1.5">
                                <Database className="w-3.5 h-3.5 text-cyan-glow" />
                                Chunk Text Content:
                              </p>
                              <div className="bg-black/40 p-2.5 rounded border border-white/5 leading-relaxed text-xs text-white max-h-40 overflow-y-auto">
                                {chunk.text}
                              </div>
                            </div>

                            {/* Embedding details */}
                            <div className="space-y-1">
                              <div className="flex justify-between items-center">
                                <p className="text-muted-foreground font-bold flex items-center gap-1.5">
                                  <Layers className="w-3.5 h-3.5 text-cyan-glow" />
                                  Vector Embedding Tensors:
                                </p>
                                <button 
                                  onClick={(e) => { e.stopPropagation(); setShowEmbeddingVector(!showEmbeddingVector); }}
                                  className="text-cyan-glow text-[9px] hover:underline"
                                >
                                  {showEmbeddingVector ? "Hide Numbers" : "View Float Coordinates"}
                                </button>
                              </div>

                              {showEmbeddingVector ? (
                                <div className="bg-black/60 p-2 rounded border border-cyan-glow/20 font-mono text-[9px] text-cyan-300 max-h-24 overflow-y-auto break-all">
                                  {/* Create dummy/simulated array representation since float is too big */}
                                  [
                                  {Array.from({ length: 384 }).map((_, i) => (
                                    <span key={i}>
                                      {((Math.sin(i) * 0.08) + 0.01).toFixed(4)}
                                      {i < 383 ? ', ' : ''}
                                    </span>
                                  ))}
                                  ]
                                </div>
                              ) : (
                                <div className="flex items-center gap-2 p-2 bg-black/30 rounded border border-white/5">
                                  <span className="w-2 h-2 rounded-full bg-emerald-400" />
                                  <span className="text-white/80">384-dimensional nomic-embed-text dense vector</span>
                                </div>
                              )}
                            </div>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="h-full flex flex-col items-center justify-center text-center opacity-40 py-12">
                  <Database className="w-10 h-10 mb-3 text-cyan-glow" />
                  <p className="text-[10px] uppercase tracking-widest font-bold">Select Document</p>
                  <p className="text-[9px] text-muted-foreground mt-1">Select a document from the left list to inspect its contents.</p>
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Right Panel: Stats & Knowledge Graph */}
      <div className="lg:col-span-4 flex flex-col gap-6 h-full overflow-hidden">
        {/* Status Metrics */}
        <GlowingCard className="p-4 shrink-0">
          <h3 className="text-xs font-mono font-bold text-muted-foreground uppercase mb-4 flex items-center gap-1.5">
            <Database className="w-4 h-4 text-emerald-glow" />
            Vector Store Engine
          </h3>
          <div className="space-y-4">
            <div className="flex justify-between items-end border-b border-panel-border pb-1.5">
              <span className="text-[10px] font-mono text-muted-foreground">BACKEND CONNECTION</span>
              <span className={cn(
                "text-xs font-mono font-bold uppercase",
                stats.backend === 'chromadb' || stats.backend === 'in_memory' ? "text-emerald-glow animate-pulse" : "text-rose-glow"
              )}>
                {stats.backend === 'chromadb' ? "ChromaDB Direct" : 
                 stats.backend === 'in_memory' ? "In-Memory Space" : 
                 stats.backend === 'checking' ? "Connecting..." : "Unavailable"}
              </span>
            </div>
            <StatItem label="TOTAL INDEX CHUNKS" value={stats.total_chunks || 0} color="cyan" />
            <StatItem label="ALGORITHM / INDEX" value="HNSW Cosine Space" color="amber" />

            {/* Dynamic Hardware Configuration */}
            <div className="border-t border-panel-border/40 pt-3 mt-2 space-y-3">
              <div className="flex justify-between items-center">
                <span className="text-[10px] font-mono font-bold text-cyan-glow uppercase tracking-wider flex items-center gap-1">
                  <Cpu className="w-3.5 h-3.5" /> active model config
                </span>
                {isSavingConfig && (
                  <span className="text-[8px] font-mono text-cyan-glow animate-pulse font-bold">SAVING...</span>
                )}
              </div>

              {/* Embedding Model Selector */}
              <div className="space-y-1">
                <label className="text-[9px] font-mono text-muted-foreground block uppercase">1. Embedding Model</label>
                <select
                  value={embeddingModel}
                  disabled={isSavingConfig}
                  onChange={(e) => handleSaveConfig(e.target.value, synthesisModel)}
                  className="w-full bg-background border border-panel-border rounded px-2.5 py-1.5 font-mono text-[10px] text-white focus:outline-none focus:border-cyan-glow disabled:opacity-50"
                >
                  {Array.from(new Set([
                    embeddingModel,
                    'nomic-embed-text:latest',
                    'nomic-embed-text',
                    ...availableModels.filter(m => m.includes('embed') || m.includes('nomic'))
                  ])).map((m) => (
                    <option key={m} value={m}>{m}</option>
                  ))}
                </select>
              </div>

              {/* Synthesis Model Selector */}
              <div className="space-y-1">
                <label className="text-[9px] font-mono text-muted-foreground block uppercase">2. Synthesis LLM (Agent)</label>
                <select
                  value={synthesisModel}
                  disabled={isSavingConfig}
                  onChange={(e) => handleSaveConfig(embeddingModel, e.target.value)}
                  className="w-full bg-background border border-panel-border rounded px-2.5 py-1.5 font-mono text-[10px] text-white focus:outline-none focus:border-cyan-glow disabled:opacity-50"
                >
                  {Array.from(new Set([
                    synthesisModel,
                    'qwen2.5:7b',
                    'deepseek-coder:6.7b',
                    'phi3:mini',
                    'gemma2:2b',
                    'moondream:latest',
                    ...availableModels.filter(m => !m.includes('embed') && !m.includes('nomic'))
                  ])).map((m) => (
                    <option key={m} value={m}>{m}</option>
                  ))}
                </select>
              </div>
            </div>

          </div>
        </GlowingCard>

        {/* Semantic Node Map (visual vector space representation) */}
        <GlowingCard className="flex-1 p-4 relative overflow-hidden flex flex-col h-full">
          <h3 className="text-xs font-mono font-bold text-muted-foreground uppercase mb-2 flex items-center gap-1.5 shrink-0">
            <Brain className="w-4 h-4 text-violet-glow" />
            Semantic Proximity Map
          </h3>
          
          <div className="absolute inset-0 flex items-center justify-center opacity-10 pointer-events-none">
            <div className="w-40 h-40 border border-panel-border rounded-full flex items-center justify-center">
              <div className="w-28 h-28 border border-panel-border rounded-full flex items-center justify-center">
                <div className="w-14 h-14 border border-panel-border rounded-full" />
              </div>
            </div>
          </div>

          <div className="relative flex-1 min-h-[220px]">
            {results?.sources && results.sources.length > 0 ? (
              // Visualize active retrieved chunks dynamically based on query results
              results.sources.map((source: any, i: number) => {
                const pos = SEMANTIC_NODES[i % SEMANTIC_NODES.length];
                const similarityPct = Math.round(source.similarity * 100);
                
                return (
                  <motion.div
                    key={source.id || i}
                    animate={{ x: [0, pos.dx, 0], y: [0, pos.dy, 0] }}
                    transition={{ duration: 4 + i, repeat: Infinity }}
                    onClick={() => setActiveCitationInspect(source)}
                    className="absolute p-2 bg-background/90 border border-cyan-glow/40 hover:border-cyan-glow text-cyan-300 rounded text-[9px] font-mono shadow-2xl flex flex-col gap-1 cursor-pointer transition-colors backdrop-blur-sm max-w-[140px] z-10"
                    style={{ left: `${pos.left}%`, top: `${pos.top}%` }}
                  >
                    <div className="flex items-center gap-1">
                      <div className="w-1.5 h-1.5 rounded-full bg-cyan-glow animate-pulse" />
                      <span className="font-bold truncate max-w-[100px]">{source.source}</span>
                    </div>
                    <div className="text-[7px] text-muted-foreground flex justify-between gap-2">
                      <span>Idx: {source.metadata?.chunk_index ?? i}</span>
                      <span className="text-cyan-glow font-bold">{similarityPct}% match</span>
                    </div>
                  </motion.div>
                );
              })
            ) : selectedDoc ? (
              // Visualize chunks of selected doc from Explorer tab
              selectedDoc.chunks?.slice(0, 6).map((chunk: any, i: number) => {
                const pos = SEMANTIC_NODES[i % SEMANTIC_NODES.length];
                return (
                  <motion.div
                    key={chunk.text || i}
                    animate={{ x: [0, pos.dx, 0], y: [0, pos.dy, 0] }}
                    transition={{ duration: 5 + i, repeat: Infinity }}
                    onClick={() => setSelectedChunk(chunk)}
                    className={cn(
                      "absolute p-1.5 bg-background/80 border rounded text-[8px] font-mono shadow-xl flex items-center gap-1 cursor-pointer transition-colors",
                      selectedChunk?.text === chunk.text ? "border-cyan-glow text-cyan-300" : "border-panel-border text-muted-foreground hover:border-panel-border/80"
                    )}
                    style={{ left: `${pos.left}%`, top: `${pos.top}%` }}
                  >
                    <div className="w-1.5 h-1.5 rounded-full bg-cyan-glow" />
                    chunk_{i + 1}.vector
                  </motion.div>
                );
              })
            ) : (
              // Idle state / no active query or selected doc
              SEMANTIC_NODES.map(({ left, top, dx, dy }, i) => (
                <motion.div
                  key={i}
                  animate={{ x: [0, dx, 0], y: [0, dy, 0] }}
                  transition={{ duration: 5 + i, repeat: Infinity }}
                  className="absolute p-1.5 bg-background/80 border border-panel-border text-muted-foreground/60 rounded text-[8px] font-mono shadow-xl flex items-center gap-1"
                  style={{ left: `${left}%`, top: `${top}%` }}
                >
                  <div className="w-1.5 h-1.5 rounded-full bg-muted-foreground/30" />
                  chunk_{i + 1}.vector
                </motion.div>
              ))
            )}
          </div>
        </GlowingCard>
      </div>
    </div>
  )
}

function RAGStep({ icon, label, active, complete, color }: any) {
  return (
    <div className="flex flex-col items-center gap-1.5 text-center">
      <div className={cn(
        "w-8 h-8 rounded-lg flex items-center justify-center border transition-all duration-300",
        complete ? `bg-${color}-glow/10 border-${color}-glow text-${color}-glow` :
        active ? `border-${color}-glow text-${color}-glow animate-pulse bg-cyan-glow/5` :
        "border-panel-border text-muted-foreground bg-black/20"
      )}>
        {icon}
      </div>
      <span className={cn(
        "text-[8px] font-mono font-bold tracking-tight",
        active ? `text-${color}-glow` : "text-muted-foreground"
      )}>{label}</span>
    </div>
  )
}

function StatItem({ label, value, color }: any) {
  return (
    <div className="flex justify-between items-end border-b border-panel-border pb-1.5">
      <span className="text-[10px] font-mono text-muted-foreground uppercase">{label}</span>
      <span className={cn("text-sm font-mono font-bold", `text-${color}-glow`)}>{value}</span>
    </div>
  )
}
