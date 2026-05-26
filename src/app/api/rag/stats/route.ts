import { NextResponse } from 'next/server'
import { fetchBackend } from '@/services/backend'

export async function GET() {
  try {
    const backendResponse = await fetchBackend('/rag/stats')

    if (!backendResponse || !backendResponse.ok) {
      return NextResponse.json({ backend: 'unavailable' })
    }

    const result = await backendResponse.json()
    return NextResponse.json(result)
  } catch (e: any) {
    return NextResponse.json({ error: 'Stats failed' }, { status: 500 })
  }
}
