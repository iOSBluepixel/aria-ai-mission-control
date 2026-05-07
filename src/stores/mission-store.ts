import { create } from 'zustand'

// Agent types
export type AgentStatus = 'idle' | 'thinking' | 'working' | 'complete' | 'error'
export type AgentRole = 'architect' | 'security' | 'qa' | 'devops' | 'researcher' | 'product' | 'uiux' | 'summarizer'

export interface Agent {
  id: string
  name: string
  role: AgentRole
  status: AgentStatus
  model: string
  task: string
  progress: number
  lastOutput: string
  color: string
  icon: string
  tokensUsed: number
  startTime: number | null
}

export interface ActivityItem {
  id: string
  timestamp: number
  agent: string
  type: 'thought' | 'action' | 'communication' | 'result' | 'system'
  message: string
  color?: string
}

export interface MetricPoint {
  time: number
  value: number
}

export interface SystemMetrics {
  gpuUsage: MetricPoint[]
  memoryUsage: MetricPoint[]
  tokenSpeed: MetricPoint[]
  activeModels: number
  totalTokens: number
  inferenceQueue: number
  cpuUsage: number
  ramUsage: number
}

export type SceneType = 'mission-control' | 'agents' | 'monitoring' | 'rag' | 'demos' | 'reveal'

interface MissionState {
  // Scene management
  currentScene: SceneType
  setCurrentScene: (scene: SceneType) => void
  
  // System status
  systemOnline: boolean
  setSystemOnline: (online: boolean) => void
  presentationActive: boolean
  setPresentationActive: (active: boolean) => void
  elapsedTime: number
  setElapsedTime: (time: number) => void
  
  // Agents
  agents: Agent[]
  updateAgent: (id: string, updates: Partial<Agent>) => void
  addAgent: (agent: Agent) => void
  
  // Activity feed
  activities: ActivityItem[]
  addActivity: (activity: ActivityItem) => void
  clearActivities: () => void
  
  // Metrics
  metrics: SystemMetrics
  updateMetrics: (updates: Partial<SystemMetrics>) => void
  addMetricPoint: (key: 'gpuUsage' | 'memoryUsage' | 'tokenSpeed', point: MetricPoint) => void
  
  // Demo state
  activeDemo: string | null
  setActiveDemo: (demo: string | null) => void
  demoOutput: Record<string, string>
  setDemoOutput: (demo: string, output: string) => void
  
  // RAG state
  ragQuery: string
  setRagQuery: (query: string) => void
  ragResults: Array<{ chunk: string; score: number; source: string }>
  setRagResults: (results: Array<{ chunk: string; score: number; source: string }>) => void
  
  // Reveal state
  revealPhase: number
  setRevealPhase: (phase: number) => void
  
  // Connection
  wsConnected: boolean
  setWsConnected: (connected: boolean) => void
  backendConnected: boolean
  setBackendConnected: (connected: boolean) => void
  backendStatus: Record<string, unknown> | null
  setBackendStatus: (status: Record<string, unknown> | null) => void
}

const defaultAgents: Agent[] = [
  {
    id: 'architect-1',
    name: 'ARIA',
    role: 'architect',
    status: 'idle',
    model: 'Qwen2.5 7B',
    task: 'System Architecture Design',
    progress: 0,
    lastOutput: 'Awaiting task assignment...',
    color: 'cyan',
    icon: '🏗️',
    tokensUsed: 0,
    startTime: null,
  },
  {
    id: 'security-1',
    name: 'SHIELD',
    role: 'security',
    status: 'idle',
    model: 'Phi-3 Mini',
    task: 'Security Audit & Compliance',
    progress: 0,
    lastOutput: 'Awaiting task assignment...',
    color: 'rose',
    icon: '🛡️',
    tokensUsed: 0,
    startTime: null,
  },
  {
    id: 'qa-1',
    name: 'VERIFY',
    role: 'qa',
    status: 'idle',
    model: 'DeepSeek Coder 6.7B',
    task: 'Quality Assurance & Testing',
    progress: 0,
    lastOutput: 'Awaiting task assignment...',
    color: 'emerald',
    icon: '✅',
    tokensUsed: 0,
    startTime: null,
  },
  {
    id: 'devops-1',
    name: 'DEPLOY',
    role: 'devops',
    status: 'idle',
    model: 'Qwen2.5 7B',
    task: 'Infrastructure & Deployment',
    progress: 0,
    lastOutput: 'Awaiting task assignment...',
    color: 'amber',
    icon: '🚀',
    tokensUsed: 0,
    startTime: null,
  },
  {
    id: 'researcher-1',
    name: 'SCOUT',
    role: 'researcher',
    model: 'Gemma 2B',
    status: 'idle',
    task: 'Research & Knowledge Retrieval',
    progress: 0,
    lastOutput: 'Awaiting task assignment...',
    color: 'violet',
    icon: '🔍',
    tokensUsed: 0,
    startTime: null,
  },
  {
    id: 'product-1',
    name: 'NEXUS',
    role: 'product',
    model: 'Qwen2.5 7B',
    status: 'idle',
    task: 'Product Strategy & Requirements',
    progress: 0,
    lastOutput: 'Awaiting task assignment...',
    color: 'cyan',
    icon: '📋',
    tokensUsed: 0,
    startTime: null,
  },
  {
    id: 'uiux-1',
    name: 'PIXEL',
    role: 'uiux',
    model: 'Llava 7B',
    status: 'idle',
    task: 'UI/UX Design & Experience',
    progress: 0,
    lastOutput: 'Awaiting task assignment...',
    color: 'violet',
    icon: '🎨',
    tokensUsed: 0,
    startTime: null,
  },
  {
    id: 'summarizer-1',
    name: 'DIGEST',
    role: 'summarizer',
    model: 'Gemma 2B',
    status: 'idle',
    task: 'Summarization & Reporting',
    progress: 0,
    lastOutput: 'Awaiting task assignment...',
    color: 'emerald',
    icon: '📝',
    tokensUsed: 0,
    startTime: null,
  },
]

export const useMissionStore = create<MissionState>((set) => ({
  // Scene
  currentScene: 'mission-control',
  setCurrentScene: (scene) => set({ currentScene: scene }),
  
  // System
  systemOnline: true,
  setSystemOnline: (online) => set({ systemOnline: online }),
  presentationActive: false,
  setPresentationActive: (active) => set({ presentationActive: active }),
  elapsedTime: 0,
  setElapsedTime: (time) => set({ elapsedTime: time }),
  
  // Agents
  agents: defaultAgents,
  updateAgent: (id, updates) =>
    set((state) => ({
      agents: state.agents.map((a) => (a.id === id ? { ...a, ...updates } : a)),
    })),
  addAgent: (agent) => set((state) => ({ agents: [...state.agents, agent] })),
  
  // Activities
  activities: [],
  addActivity: (activity) =>
    set((state) => ({
      activities: [activity, ...state.activities].slice(0, 100),
    })),
  clearActivities: () => set({ activities: [] }),
  
  // Metrics
  metrics: {
    gpuUsage: [],
    memoryUsage: [],
    tokenSpeed: [],
    activeModels: 0,
    totalTokens: 0,
    inferenceQueue: 0,
    cpuUsage: 0,
    ramUsage: 0,
  },
  updateMetrics: (updates) =>
    set((state) => ({ metrics: { ...state.metrics, ...updates } })),
  addMetricPoint: (key, point) =>
    set((state) => ({
      metrics: {
        ...state.metrics,
        [key]: [...state.metrics[key], point].slice(-60),
      },
    })),
  
  // Demos
  activeDemo: null,
  setActiveDemo: (demo) => set({ activeDemo: demo }),
  demoOutput: {},
  setDemoOutput: (demo, output) =>
    set((state) => ({ demoOutput: { ...state.demoOutput, [demo]: output } })),
  
  // RAG
  ragQuery: '',
  setRagQuery: (query) => set({ ragQuery: query }),
  ragResults: [],
  setRagResults: (results) => set({ ragResults: results }),
  
  // Reveal
  revealPhase: 0,
  setRevealPhase: (phase) => set({ revealPhase: phase }),
  
  // Connection
  wsConnected: false,
  setWsConnected: (connected) => set({ wsConnected: connected }),
  backendConnected: false,
  setBackendConnected: (connected) => set({ backendConnected: connected }),
  backendStatus: null,
  setBackendStatus: (status) => set({ backendStatus: status }),
}))
