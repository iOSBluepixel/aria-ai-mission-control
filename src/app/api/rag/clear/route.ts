import { NextResponse } from 'next/server'
import { fetchBackend } from '@/services/backend'

export async function DELETE() {
  try {
    const backendResponse = await fetchBackend('/rag/clear', {
      method: 'DELETE',
    })

    if (!backendResponse || !backendResponse.ok) {
      throw new Error('Failed to clear knowledge base')
    }

    const result = await backendResponse.json()
    return NextResponse.json(result)
  } catch (e: any) {
    return NextResponse.json({ error: e.message || 'Clear failed' }, { status: 500 })
  }
}
