import { NextRequest, NextResponse } from 'next/server'
import { fetchBackend, BACKEND_PATHS } from '@/services/backend'

export async function POST(req: NextRequest) {
  try {
    const body = await req.json()
    const { query } = body

    if (!query) {
      return NextResponse.json({ error: 'Query is required' }, { status: 400 })
    }

    // Try Python backend first for search + synthesis
    const backendResponse = await fetchBackend('/rag/search-synthesize', {
      method: 'POST',
      body: JSON.stringify({ query, max_results: 5 }),
    })

    if (backendResponse && backendResponse.ok) {
      try {
        const data = await backendResponse.json()
        
        // If Python synthesis is empty (Ollama might be down), use Gemini fallback
        if (!data.ai_synthesis) {
           try {
             const ZAI = (await import('z-ai-web-dev-sdk')).default
             const zai = await ZAI.create()
             
             const contextChunks = (data.results || [])
               .map((r: any, i: number) => `[Source ${i + 1}: ${r.source}]\n${r.chunk}`)
               .join('\n\n')
             
             const completion = await zai.chat.completions.create({
               messages: [
                 {
                   role: 'assistant',
                   content: 'You are an enterprise knowledge retrieval system. Given a query and context chunks, generate a relevant response that synthesizes the information. Cite sources using [Source X].',
                 },
                 {
                   role: 'user',
                   content: `Query: ${query}\n\nContext:\n${contextChunks}\n\nProvide a synthesized answer.`,
                 },
               ],
               thinking: { type: 'enabled' },
             })

             data.ai_synthesis = completion.choices[0]?.message?.content
             data.synthesis_provider = 'gemini'
           } catch (sdkError) {
             console.error("Gemini fallback failed", sdkError)
           }
        } else {
           data.synthesis_provider = 'ollama'
        }

        // Remap to match frontend expectations
        return NextResponse.json({
          results: data.results,
          query: data.query,
          totalChunks: data.total_chunks,
          searchTime: `${data.search_time_ms}ms`,
          aiSynthesis: data.ai_synthesis || 'No synthesis available.',
          provider: data.synthesis_provider
        })
      } catch (e) {
        console.error("Error parsing backend response", e)
      }
    }

    // Ultimate fallback if backend is down
    return NextResponse.json({ 
      error: 'Backend unavailable. Cannot perform vector search.'
    }, { status: 503 })
  } catch (_e) {
    return NextResponse.json({ error: 'RAG search failed' }, { status: 500 })
  }
}
