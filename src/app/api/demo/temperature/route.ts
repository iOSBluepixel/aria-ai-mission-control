import { NextRequest, NextResponse } from 'next/server'
import { fetchBackend, BACKEND_PATHS } from '@/services/backend'

export async function POST(req: NextRequest) {
  try {
    const body = await req.json()
    const { prompt, temperatures } = body

    if (!prompt) {
      return NextResponse.json({ error: 'Prompt is required' }, { status: 400 })
    }

    const temps = temperatures || [0.2, 1.0, 1.8]

    // Try Python backend first
    const backendResponse = await fetchBackend(BACKEND_PATHS.DEMO_TEMPERATURE, {
      method: 'POST',
      body: JSON.stringify({ prompt, temperatures: temps }),
    })

    if (backendResponse && backendResponse.ok) {
      try {
        const data = await backendResponse.json()
        return NextResponse.json({ ...data, source: 'python-backend' })
      } catch (_e) {
        // Fall through to fallback
      }
    }

    // Try to use z-ai-web-dev-sdk for real AI responses
    try {
      const ZAI = (await import('z-ai-web-dev-sdk')).default
      const zai = await ZAI.create()
      
      const results = await Promise.all(
        temps.map(async (temp: number) => {
          const tempInstruction = temp <= 0.5 
            ? 'Be very concise, factual, and deterministic. Use simple precise language.'
            : temp <= 1.2 
            ? 'Be moderately creative. Balance precision with some flair.'
            : 'Be extremely creative, vivid, and enthusiastic! Use exclamation marks, metaphors, and dramatic language!'
          
          const completion = await zai.chat.completions.create({
            messages: [
              {
                role: 'assistant',
                content: `You are an AI assistant. ${tempInstruction} Respond to the user's prompt in 1-2 sentences.`,
              },
              {
                role: 'user',
                content: prompt,
              },
            ],
            thinking: { type: 'disabled' },
          })

          return { 
            temperature: temp, 
            response: completion.choices[0]?.message?.content || 'No response generated.' 
          }
        })
      )

      return NextResponse.json({ results })
    } catch (_e) {
      // SDK not available, use fallback
    }

    // Fallback simulated responses
    const results = temps.map((temp: number) => {
      let response: string
      if (temp <= 0.5) {
        response = `The system processes the input efficiently. The ${prompt} operates within expected parameters. Standard protocol applied. Result: nominal execution with deterministic output.`
      } else if (temp <= 1.2) {
        response = `Exploring the concept of ${prompt} reveals interesting possibilities. The approach balances precision with creativity, finding a middle ground that produces reliable yet innovative results.`
      } else {
        response = `${prompt} transcends ordinary boundaries! Imagine a quantum butterfly whose wings encode the very essence of ${prompt}, dancing through multidimensional space! ✨ Reality bends, possibilities EXPLODE!`
      }
      return { temperature: temp, response }
    })

    return NextResponse.json({ results })
  } catch (_e) {
    return NextResponse.json({ error: 'Temperature demo failed' }, { status: 500 })
  }
}
