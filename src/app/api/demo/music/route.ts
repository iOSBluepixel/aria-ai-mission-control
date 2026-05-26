import { NextRequest, NextResponse } from 'next/server'
import { fetchBackend } from '@/services/backend'
import { mkdir, copyFile } from 'fs/promises'
import path from 'path'

export async function POST(req: NextRequest) {
  try {
    const body = await req.json()
    const { prompt } = body

    if (!prompt) {
      return NextResponse.json({ error: 'Prompt is required' }, { status: 400 })
    }

    // Call Python backend
    const backendResponse = await fetchBackend('/demo/music', {
      method: 'POST',
      body: JSON.stringify({ prompt }),
    })

    if (backendResponse && backendResponse.ok) {
      const data = await backendResponse.json()
      
      // Move from /tmp to public/generated
      const outputDir = path.join(process.cwd(), 'public', 'generated')
      await mkdir(outputDir, { recursive: true })
      
      const filename = `music_${Date.now()}.wav`
      const publicPath = path.join(outputDir, filename)
      
      try {
        await copyFile(data.file, publicPath)
        return NextResponse.json({
          ...data,
          file: `/generated/${filename}`,
          status: 'success'
        })
      } catch (e) {
        console.error('Music file move failed:', e)
        return NextResponse.json(data)
      }
    }

    return NextResponse.json({ error: 'Music generation failed in backend' }, { status: 500 })
  } catch (error) {
    console.error('Music API Error:', error)
    return NextResponse.json({ error: 'Internal Server Error' }, { status: 500 })
  }
}
