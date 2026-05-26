import { NextRequest, NextResponse } from 'next/server'
import { fetchBackend } from '@/services/backend'

export async function POST(req: NextRequest) {
  try {
    const body = await req.json()
    const { prompt, config1, config2 } = body

    if (!prompt) {
      return NextResponse.json({ error: 'Prompt is required' }, { status: 400 })
    }

    // ── 1. Try Python backend (real Ollama inference) ─────────────────────
    const backendResponse = await fetchBackend('/demo/compare', {
      method: 'POST',
      body: JSON.stringify({ prompt, config1, config2 }),
    })

    if (backendResponse && backendResponse.ok) {
      try {
        const data = await backendResponse.json()
        return NextResponse.json({ ...data, source: 'python-backend' })
      } catch (_e) {
        // Fall through
      }
    }

    // ── 2. Simulate parameter effects (educational fallback) ──────────────
    // Shows realistically different outputs based on temperature settings
    const t1 = config1?.temperature ?? 0.1
    const t2 = config2?.temperature ?? 0.9
    const ctx1 = config1?.num_ctx ?? 2048
    const ctx2 = config2?.num_ctx ?? 2048

    const result1 = simulateResponse(prompt, t1, config1?.top_k ?? 40, config1?.top_p ?? 0.9, ctx1)
    const result2 = simulateResponse(prompt, t2, config2?.top_k ?? 40, config2?.top_p ?? 0.9, ctx2)

    return NextResponse.json({
      result1,
      result2,
      source: 'simulated',
      note: 'Python backend unavailable — showing simulated parameter effects',
    })
  } catch (_e) {
    return NextResponse.json({ error: 'Comparison failed' }, { status: 500 })
  }
}

// ---------------------------------------------------------------------------
// Simulation — shows how parameters visibly affect output character
// ---------------------------------------------------------------------------

function simulateResponse(
  prompt: string,
  temperature: number,
  topK: number,
  topP: number,
  numCtx: number,
): { text: string; tokens: number; latency: number } {
  const p = prompt.toLowerCase()
  const startMs = Date.now()

  let text: string

  if (temperature <= 0.3) {
    // Very deterministic — precise, factual, short
    text = deterministicResponse(prompt, p)
  } else if (temperature <= 0.7) {
    // Balanced — some creativity, mostly coherent
    text = balancedResponse(prompt, p, topK, topP)
  } else if (temperature <= 1.2) {
    // Creative — divergent, more colourful language
    text = creativeResponse(prompt, p)
  } else {
    // Chaotic — high temp breaks coherence, shows hallucination risk
    text = chaoticResponse(prompt, p)
  }

  // Context window annotation
  if (numCtx < 1024) {
    text += `\n\n[⚠ Context window is ${numCtx} tokens — response may be cut short mid-thought if the conversation history is long.]`
  }

  const tokens = Math.floor(text.split(/\s+/).length * 1.3)
  const latency = parseFloat((0.4 + temperature * 0.6 + Math.random() * 0.3).toFixed(2))

  return { text, tokens, latency }
}

function deterministicResponse(prompt: string, p: string): string {
  if (p.includes('capital') || p.includes('france') || p.includes('paris')) {
    return 'Paris is the capital of France. It is located in northern France on the River Seine. Population: approximately 2.1 million in the city proper.'
  }
  if (p.includes('python') || p.includes('code') || p.includes('program')) {
    return 'Python is a high-level, interpreted programming language. It uses indentation for block structure. Key features: dynamic typing, garbage collection, and an extensive standard library.'
  }
  if (p.includes('ai') || p.includes('machine learning') || p.includes('neural')) {
    return 'Machine learning is a subset of AI where systems learn from data to make predictions or decisions without being explicitly programmed. Core types: supervised, unsupervised, and reinforcement learning.'
  }
  return `[Low temperature = deterministic] ${prompt.charAt(0).toUpperCase() + prompt.slice(1)} is a well-defined concept. The answer follows logically from established facts. No ambiguity or creativity is introduced. Output is consistent across multiple runs.`
}

function balancedResponse(prompt: string, p: string, topK: number, topP: number): string {
  const topKNote = topK < 20 ? ' (low Top-K limits vocabulary diversity)' : ''
  const topPNote = topP < 0.7 ? ' (low Top-P focuses on high-probability tokens)' : ''

  if (p.includes('capital') || p.includes('france') || p.includes('paris')) {
    return `Paris, the "City of Light," serves as the cultural and political heart of France. Beyond its role as capital, it's a global centre for art, fashion, gastronomy, and ideas${topKNote}${topPNote}.`
  }
  if (p.includes('python') || p.includes('code') || p.includes('program')) {
    return `Python strikes a rare balance: beginner-friendly yet powerful enough for AI research, web backends, and data science. Its readable syntax makes it one of the most popular languages worldwide${topKNote}${topPNote}.`
  }
  return `[Balanced temperature] The question of "${prompt}" invites both analytical and intuitive thinking. A moderate temperature lets the model explore adjacent concepts while maintaining coherence${topKNote}${topPNote}.`
}

function creativeResponse(prompt: string, p: string): string {
  if (p.includes('capital') || p.includes('france') || p.includes('paris')) {
    return `Paris isn't just a city — it's a feeling. Imagine croissants at dawn by the Seine, the Eiffel Tower piercing a violet sky, and centuries of revolution, romance, and reinvention woven into every cobblestone. Capital? Yes. But also a living poem.`
  }
  if (p.includes('python') || p.includes('code') || p.includes('program')) {
    return `Python is the Swiss Army knife of the digital age — elegant where C is brutal, expressive where Java is verbose. Whether you're training a neural network at 3am or scraping the web for fun, Python whispers: "There's a library for that."`
  }
  return `[High temperature] "${prompt}" unfolds like a story without a fixed ending. The model reaches for unexpected metaphors, adjacent ideas, and creative framings. Sometimes insightful — sometimes wonderfully wrong.`
}

function chaoticResponse(prompt: string, p: string): string {
  // Demonstrates hallucination risk at very high temps
  const hallucinations = [
    `${prompt}? Fascinating — did you know that in 1987, the International Institute of ${prompt.split(' ')[0]} Studies published a landmark 400-page report concluding that ${prompt} is fundamentally linked to tidal patterns on Jupiter's moon Europa? The lead researcher, Dr. Helmut Voss (who also invented the recursive pretzel algorithm), later retracted the study — but the ideas persist in academic circles!`,
    `HIGH TEMPERATURE WARNING ⚡ At temperature=1.5+, the model "samples" wildly from its probability distribution. The result? "${prompt}" gets reimagined as: a forgotten movement in 17th-century Baroque music, the name of a protein discovered in tardigrades, AND a philosophical treatise by a fictional Romanian monk. All simultaneously. Welcome to hallucination territory.`,
    `✨ CHAOS MODE: "${prompt}" → The answer is simultaneously correct and a vivid lie. Temperature above 1.2 means the model randomly amplifies low-probability tokens — producing creative genius or confident nonsense. In a real deployment, this setting would cause your AI to invent citations, fabricate statistics, and write poetry instead of answering your question.`,
  ]
  return hallucinations[Math.floor(Math.random() * hallucinations.length)]
}
