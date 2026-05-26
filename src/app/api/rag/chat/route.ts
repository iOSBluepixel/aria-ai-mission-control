import { NextRequest, NextResponse } from 'next/server'
import { fetchBackend } from '@/services/backend'

export async function POST(req: NextRequest) {
  try {
    const body = await req.json()
    const { query, history, max_results } = body

    if (!query) {
      return NextResponse.json({ error: 'Query is required' }, { status: 400 })
    }

    // Call python backend for search + conversational synthesis
    const backendResponse = await fetchBackend('/rag/chat', {
      method: 'POST',
      body: JSON.stringify({ query, history, max_results: max_results || 5 }),
    })

    if (backendResponse && backendResponse.ok) {
      try {
        const data = await backendResponse.json()
        
        // If Python synthesis is empty, run Gemini fallback for conversation context
        if (!data.ai_synthesis) {
          try {
            const ZAI = (await import('z-ai-web-dev-sdk')).default
            const zai = await ZAI.create()
            
            const contextChunks = (data.results || [])
              .map((r: any, i: number) => `[Source ${i + 1}: ${r.source}]\n${r.chunk}`)
              .join('\n\n')
            
            // Map history format to SDK format: [{role, content}]
            const sdkMessages: any[] = [
              {
                role: 'system',
                content: `You are an elite RAG Knowledge Agent. Synthesize an answer to the query using the provided context chunks. Citations should refer to the sources as [Source X].\n\n--- RETRIEVED CONTEXT ---\n${contextChunks}`,
              }
            ]

            // Append conversational history
            if (history && history.length > 0) {
              history.forEach((msg: any) => {
                sdkMessages.push({
                  role: msg.role,
                  content: msg.content
                })
              })
            }

            // Append current query if not already in history
            const lastMsg = history?.[history.length - 1]
            if (!lastMsg || lastMsg.content !== query) {
              sdkMessages.push({
                role: 'user',
                content: query
              })
            }

            const completion = await zai.chat.completions.create({
              messages: sdkMessages,
              thinking: { type: 'enabled' },
            })

            data.ai_synthesis = completion.choices[0]?.message?.content
            data.synthesis_provider = 'gemini'
          } catch (sdkError) {
            console.error("Conversational Gemini fallback failed", sdkError)
          }
        } else {
          data.synthesis_provider = 'ollama'
        }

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

    return NextResponse.json({ 
      error: 'Backend unavailable. Cannot perform conversational search.'
    }, { status: 503 })
  } catch (error: any) {
    console.error('RAG chat route error:', error)
    return NextResponse.json({ error: error.message || 'RAG conversational search failed' }, { status: 500 })
  }
}
