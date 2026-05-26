import { NextResponse } from 'next/server'
import { fetchBackend } from '@/services/backend'

export async function GET() {
  try {
    const backendResponse = await fetchBackend('/rag/chunks')

    if (!backendResponse || !backendResponse.ok) {
      return NextResponse.json({ error: 'Backend chunks endpoint unavailable' }, { status: 503 })
    }

    const result = await backendResponse.json()
    return NextResponse.json(result)
  } catch (e: any) {
    return NextResponse.json({ error: 'Chunks fetch failed' }, { status: 500 })
  }
}
