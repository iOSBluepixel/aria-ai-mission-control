import { NextResponse } from 'next/server'
import { fetchBackend } from '@/services/backend'

export async function POST(request: Request) {
  try {
    const { searchParams } = new URL(request.url)
    const scene = searchParams.get('scene')

    if (!scene) {
      return NextResponse.json({ error: 'Scene is required' }, { status: 400 })
    }

    // Proxy the request to the Python backend
    const backendResponse = await fetchBackend(`/system/switch-scene?scene=${scene}`, {
      method: 'POST'
    })

    if (backendResponse && backendResponse.ok) {
      const data = await backendResponse.json()
      return NextResponse.json(data)
    }

    return NextResponse.json({ success: false, fallback: true })
  } catch (error) {
    console.error('Failed to switch scene:', error)
    return NextResponse.json({ success: false, error: 'Internal Server Error' }, { status: 500 })
  }
}
