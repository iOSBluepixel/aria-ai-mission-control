import { NextRequest, NextResponse } from 'next/server'
import { fetchBackend } from '@/services/backend'

export async function GET() {
  try {
    const backendResponse = await fetchBackend('/rag/config', {
      method: 'GET',
    })

    if (!backendResponse || !backendResponse.ok) {
      throw new Error('Failed to retrieve RAG configuration from backend')
    }

    const data = await backendResponse.json()
    return NextResponse.json(data)
  } catch (e: any) {
    console.error('RAG config fetch error:', e)
    return NextResponse.json({ error: e.message || 'Failed to fetch config' }, { status: 500 })
  }
}

export async function POST(req: NextRequest) {
  try {
    const body = await req.json()
    const backendResponse = await fetchBackend('/rag/config', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(body),
    })

    if (!backendResponse || !backendResponse.ok) {
      const errorText = await backendResponse?.text() || 'Failed to update RAG configuration'
      throw new Error(errorText)
    }

    const result = await backendResponse.json()
    return NextResponse.json(result)
  } catch (e: any) {
    console.error('RAG config update error:', e)
    return NextResponse.json({ error: e.message || 'Failed to update config' }, { status: 500 })
  }
}
