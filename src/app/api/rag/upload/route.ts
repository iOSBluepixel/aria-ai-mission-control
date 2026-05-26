import { NextRequest, NextResponse } from 'next/server'
import { getBackendUrl } from '@/services/backend'

export async function POST(req: NextRequest) {
  try {
    const formData = await req.formData()
    const file = formData.get('file') as File
    
    if (!file) {
      return NextResponse.json({ error: 'No file provided' }, { status: 400 })
    }

    // Forward the file directly to the Python backend as FormData
    const backendFormData = new FormData()
    backendFormData.append('file', file, file.name)

    const backendResponse = await fetch(getBackendUrl('/rag/upload-file'), {
      method: 'POST',
      body: backendFormData,
      // Do NOT set Content-Type header so fetch handles boundaries automatically
    })

    if (!backendResponse || !backendResponse.ok) {
      const errorText = await backendResponse?.text() || 'Failed to ingest file into python backend'
      throw new Error(errorText)
    }

    const result = await backendResponse.json()
    return NextResponse.json(result)
  } catch (e: any) {
    console.error('RAG upload error:', e)
    return NextResponse.json({ error: e.message || 'Upload failed' }, { status: 500 })
  }
}
