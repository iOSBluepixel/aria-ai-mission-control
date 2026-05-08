import { NextRequest, NextResponse } from 'next/server'
import { fetchBackend, BACKEND_PATHS } from '@/services/backend'

const agentResponses: Record<string, string> = {
  architect: `System architecture analysis complete. Recommended: Microservices with event-driven communication. Key components: API Gateway, Service Mesh, Event Bus, and distributed cache layer.`,
  security: `Security audit initiated. Found 3 medium-severity issues: (1) Missing input validation on API endpoints, (2) TLS configuration needs hardening, (3) Secret management requires rotation policy.`,
  qa: `Test suite execution: 47 tests passed, 2 failed, 1 skipped. Coverage: 87.3%. Failed tests in authentication module — edge case with expired tokens.`,
  devops: `Infrastructure assessment: Current deployment can handle 10K concurrent users. Recommended: Add horizontal pod autoscaler with min=3, max=15 replicas based on CPU threshold.`,
  researcher: `Research complete. Found 12 relevant papers on the topic. Key insight: Recent advances in local inference (Q4 quantization) enable enterprise workloads on consumer hardware.`,
  product: `Product requirements analysis: 23 user stories identified, 8 critical priority. MVP timeline: 6 weeks with current team. Recommended phased rollout strategy.`,
  uiux: `Design system audit: Component library has 34 components, 89% accessibility compliance. Recommended: Add dark mode support, improve keyboard navigation, and update color contrast ratios.`,
  summarizer: `Summary generated: The team has identified key architecture decisions, security considerations, and deployment strategies. Overall risk assessment: MEDIUM. Recommended next steps: security hardening sprint, followed by load testing.`,
}

export async function POST(req: NextRequest) {
  try {
    const body = await req.json()
    const { agentId, task } = body

    // Try Python backend first
    const backendResponse = await fetchBackend(BACKEND_PATHS.AGENTS_EXECUTE, {
      method: 'POST',
      body: JSON.stringify({ agentId, task }),
    })

    if (backendResponse && backendResponse.ok) {
      const data = await backendResponse.json()
      return NextResponse.json({ ...data, source: 'python-backend' })
    }

    // Try to use z-ai-web-dev-sdk for real agent response
    try {
      const ZAI = (await import('z-ai-web-dev-sdk')).default
      const zai = await ZAI.create()
      
      const roleMap: Record<string, string> = {
        architect: 'You are a senior system architect. Analyze the task and provide architecture recommendations.',
        security: 'You are a security engineer. Perform a security analysis and identify risks.',
        qa: 'You are a QA engineer. Analyze testing requirements and quality concerns.',
        devops: 'You are a DevOps engineer. Assess infrastructure and deployment requirements.',
        researcher: 'You are a research analyst. Conduct research and provide key insights.',
        product: 'You are a product manager. Analyze product requirements and strategy.',
        uiux: 'You are a UI/UX designer. Assess design and user experience considerations.',
        summarizer: 'You are a technical summarizer. Provide a concise summary of the situation.',
      }

      const completion = await zai.chat.completions.create({
        messages: [
          {
            role: 'assistant',
            content: roleMap[agentId] || roleMap.summarizer,
          },
          {
            role: 'user',
            content: task || 'Analyze the current system state and provide your assessment.',
          },
        ],
        thinking: { type: 'disabled' },
      })

      const result = completion.choices[0]?.message?.content
      if (result) {
        return NextResponse.json({ 
          result,
          agentId,
          tokensUsed: result.length * 2,
          executionTime: `${(Math.random() * 3 + 1).toFixed(1)}s`,
          realAI: true,
        })
      }
    } catch (_e) {
      // SDK not available, use fallback
    }

    // Fallback
    const response = agentResponses[agentId] || agentResponses.summarizer

    return NextResponse.json({ 
      result: response,
      agentId,
      tokensUsed: Math.floor(Math.random() * 500) + 100,
      executionTime: `${(Math.random() * 3 + 1).toFixed(1)}s`,
      realAI: false,
    })
  } catch (_e) {
    return NextResponse.json({ error: 'Agent execution failed' }, { status: 500 })
  }
}

export async function GET() {
  // Try Python backend first
  const backendResponse = await fetchBackend(BACKEND_PATHS.AGENTS)

  if (backendResponse && backendResponse.ok) {
    try {
      const data = await backendResponse.json()
      return NextResponse.json({ ...data, source: 'python-backend' })
    } catch (_e) {
      // Fall through to fallback
    }
  }

  // Fallback
  return NextResponse.json({ 
    agents: ['architect', 'security', 'qa', 'devops', 'researcher', 'product', 'uiux', 'summarizer'],
    status: 'ready',
    models: ['Qwen2.5 7B', 'Phi-3 Mini', 'DeepSeek Coder 6.7B', 'Llava 7B', 'Gemma 2B'],
  })
}
