import { create } from 'zustand'

// Agent types
export type AgentStatus = 'idle' | 'thinking' | 'working' | 'complete' | 'error'
export type AgentRole = 
  | 'ceo_strategy' | 'cto_arch' | 'iot_design' | 'hardware_eng' | 'firmware' 
  | 'ai_ml' | 'gpu_infra' | 'cloud_infra' | 'iot_data' | 'cybersecurity' 
  | 'delivery_pmo' | 'customer_solution' | 'web_eng' | 'mobile_app' 
  | 'compliance' | 'talent'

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
  missionType?: 'problem_solver' | 'code_gen'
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

export type SceneType = 'welcome' | 'problem-solver' | 'understand-ai' | 'models-demo' | 'code-generator' | 'rag'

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
  backendStatus: Record<string, any> | null
  setBackendStatus: (status: Record<string, any> | null) => void
  
  // Mission tracking
  currentMission: any | null
  setCurrentMission: (mission: any) => void

  // Problem Solver tracking
  problemSolverState: {
    prompt: string
    isOrchestrating: boolean
    synthesis: string
    activeView: 'swarm' | 'synthesis'
    history: { role: 'user' | 'assistant'; content: string }[]
  }
  setProblemSolverState: (updates: Partial<MissionState['problemSolverState']>) => void

  // Code Gen file tree
  codeGenFiles: Record<string, string>
  addCodeGenFile: (path: string, content: string) => void
  clearCodeGenFiles: () => void
  activeMissionId: string | null
  setActiveMissionId: (id: string | null) => void

  // Code Gen persistent build logs (survives scene switches)
  codeGenLogs: ActivityItem[]
  addCodeGenLog: (item: ActivityItem) => void
  clearCodeGenLogs: () => void
  codeGenLogSessionId: string | null
  setCodeGenLogSessionId: (id: string | null) => void
}

const defaultAgents: Agent[] = [
  { id: 'ceo_strategy', name: 'CEO Strategy', role: 'ceo_strategy', status: 'idle', model: 'Gemma 2B', task: 'Business Strategy', progress: 0, lastOutput: 'Ready.', color: 'cyan', icon: '👔', tokensUsed: 0, startTime: null },
  { id: 'cto_arch', name: 'CTO Architecture', role: 'cto_arch', status: 'idle', model: 'Gemma 2B', task: 'System Design', progress: 0, lastOutput: 'Ready.', color: 'violet', icon: '🏗️', tokensUsed: 0, startTime: null },
  { id: 'iot_design', name: 'IoT Design', role: 'iot_design', status: 'idle', model: 'Gemma 2B', task: 'Solution Design', progress: 0, lastOutput: 'Ready.', color: 'emerald', icon: '📡', tokensUsed: 0, startTime: null },
  { id: 'hardware_eng', name: 'Hardware Eng', role: 'hardware_eng', status: 'idle', model: 'Gemma 2B', task: 'Hardware Design', progress: 0, lastOutput: 'Ready.', color: 'amber', icon: '🔌', tokensUsed: 0, startTime: null },
  { id: 'firmware', name: 'Firmware', role: 'firmware', status: 'idle', model: 'Gemma 2B', task: 'Embedded Systems', progress: 0, lastOutput: 'Ready.', color: 'rose', icon: '⚡', tokensUsed: 0, startTime: null },
  { id: 'ai_ml', name: 'AI/ML Research', role: 'ai_ml', status: 'idle', model: 'Gemma 2B', task: 'AI Innovation', progress: 0, lastOutput: 'Ready.', color: 'violet', icon: '🧠', tokensUsed: 0, startTime: null },
  { id: 'gpu_infra', name: 'GPU Infra', role: 'gpu_infra', status: 'idle', model: 'Gemma 2B', task: 'Compute Resources', progress: 0, lastOutput: 'Ready.', color: 'cyan', icon: '🖥️', tokensUsed: 0, startTime: null },
  { id: 'cloud_infra', name: 'Cloud Infra', role: 'cloud_infra', status: 'idle', model: 'Gemma 2B', task: 'Cloud Architecture', progress: 0, lastOutput: 'Ready.', color: 'emerald', icon: '☁️', tokensUsed: 0, startTime: null },
  { id: 'iot_data', name: 'IoT Data', role: 'iot_data', status: 'idle', model: 'Gemma 2B', task: 'Data Platform', progress: 0, lastOutput: 'Ready.', color: 'amber', icon: '📊', tokensUsed: 0, startTime: null },
  { id: 'cybersecurity', name: 'Cybersecurity', role: 'cybersecurity', status: 'idle', model: 'Gemma 2B', task: 'Security & Audit', progress: 0, lastOutput: 'Ready.', color: 'rose', icon: '🛡️', tokensUsed: 0, startTime: null },
  { id: 'delivery_pmo', name: 'Delivery & PMO', role: 'delivery_pmo', status: 'idle', model: 'Gemma 2B', task: 'Project Management', progress: 0, lastOutput: 'Ready.', color: 'violet', icon: '📋', tokensUsed: 0, startTime: null },
  { id: 'customer_solution', name: 'Solutions', role: 'customer_solution', status: 'idle', model: 'Gemma 2B', task: 'Customer Success', progress: 0, lastOutput: 'Ready.', color: 'cyan', icon: '🤝', tokensUsed: 0, startTime: null },
  { id: 'web_eng', name: 'Web Eng', role: 'web_eng', status: 'idle', model: 'Gemma 2B', task: 'Web Platforms', progress: 0, lastOutput: 'Ready.', color: 'emerald', icon: '🌐', tokensUsed: 0, startTime: null },
  { id: 'mobile_app', name: 'Mobile App', role: 'mobile_app', status: 'idle', model: 'Gemma 2B', task: 'Mobile Products', progress: 0, lastOutput: 'Ready.', color: 'amber', icon: '📱', tokensUsed: 0, startTime: null },
  { id: 'compliance', name: 'Compliance', role: 'compliance', status: 'idle', model: 'Gemma 2B', task: 'Global Regulations', progress: 0, lastOutput: 'Ready.', color: 'rose', icon: '⚖️', tokensUsed: 0, startTime: null },
  { id: 'talent', name: 'Talent', role: 'talent', status: 'idle', model: 'Gemma 2B', task: 'Hiring & Culture', progress: 0, lastOutput: 'Ready.', color: 'violet', icon: '👥', tokensUsed: 0, startTime: null },
]

export const useMissionStore = create<MissionState>((set) => ({
  // Scene
  currentScene: 'welcome',
  setCurrentScene: async (scene) => {
    set({ currentScene: scene })
    try {
      await fetch(`/api/system/switch-scene?scene=${scene}`, { method: 'POST' })
    } catch (err) {
      console.warn('Failed to notify backend of scene switch:', err)
    }
  },
  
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
      activities: [activity, ...state.activities].slice(0, 500),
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
  
  // Mission
  currentMission: null,
  setCurrentMission: (mission) =>
    set((state) => {
      const current = state.currentMission
      const shouldMerge =
        current?.mission_id &&
        mission?.mission_id &&
        current.mission_id === mission.mission_id

      return { currentMission: shouldMerge ? { ...current, ...mission } : mission }
    }),

  // Problem Solver
  problemSolverState: {
    prompt: '',
    isOrchestrating: false,
    synthesis: '',
    activeView: 'swarm',
    history: [],
  },
  setProblemSolverState: (updates) =>
    set((state) => ({
      problemSolverState: { ...state.problemSolverState, ...updates },
    })),

  // Code Gen files
  codeGenFiles: {},
  addCodeGenFile: (path, content) =>
    set((state) => ({ codeGenFiles: { ...state.codeGenFiles, [path]: content } })),
  clearCodeGenFiles: () => set({ codeGenFiles: {} }),
  activeMissionId: null,
  setActiveMissionId: (id) => set({ activeMissionId: id }),

  // Code Gen persistent build logs
  codeGenLogs: [],
  addCodeGenLog: (item) =>
    set((state) => ({ codeGenLogs: [...state.codeGenLogs, item] })),
  clearCodeGenLogs: () => set({ codeGenLogs: [] }),
  codeGenLogSessionId: null,
  setCodeGenLogSessionId: (id) => set({ codeGenLogSessionId: id }),
}))
