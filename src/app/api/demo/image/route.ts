import { NextRequest, NextResponse } from 'next/server'
import { writeFile, mkdir } from 'fs/promises'
import path from 'path'
import { fetchBackend, BACKEND_PATHS } from '@/services/backend'

export async function POST(req: NextRequest) {
  try {
    const body = await req.json()
    const { prompt } = body

    if (!prompt) {
      return NextResponse.json({ error: 'Prompt is required' }, { status: 400 })
    }

    // Try Python backend first
    const backendResponse = await fetchBackend(BACKEND_PATHS.DEMO_IMAGE, {
      method: 'POST',
      body: JSON.stringify({ prompt }),
    })

    if (backendResponse && backendResponse.ok) {
      try {
        const data = await backendResponse.json()
        // If backend returns a base64 image, save it and return the URL
        if (data.image && data.image.startsWith('data:')) {
          return NextResponse.json({ ...data, source: 'python-backend' })
        }
        if (data.image) {
          return NextResponse.json({ ...data, source: 'python-backend' })
        }
      } catch (_e) {
        // Fall through to fallback
      }
    }

    // Try to use z-ai-web-dev-sdk for real image generation
    try {
      const ZAI = (await import('z-ai-web-dev-sdk')).default
      const zai = await ZAI.create()
      
      const response = await zai.images.generations.create({
        prompt: `Futuristic, cyberpunk style: ${prompt}. Dark theme, neon accents, high tech aesthetic.`,
        size: '1024x1024',
      })

      const imageBase64 = response.data[0].base64
      if (imageBase64) {
        // Save to public directory
        const outputDir = path.join(process.cwd(), 'public', 'generated')
        await mkdir(outputDir, { recursive: true })
        const filename = `img_${Date.now()}.png`
        const filepath = path.join(outputDir, filename)
        const buffer = Buffer.from(imageBase64, 'base64')
        await writeFile(filepath, buffer)

        return NextResponse.json({ 
          image: `/generated/${filename}`,
          prompt,
          model: 'Local Diffusion (z-ai)',
          realGeneration: true,
        })
      }
    } catch (_e) {
      // SDK not available, use fallback SVG
    }

    // Fallback: Generate a placeholder SVG image
    const colors = ['#06b6d4', '#10b981', '#f59e0b', '#8b5cf6', '#f43f5e']
    const color1 = colors[Math.floor(Math.random() * colors.length)]
    const color2 = colors[Math.floor(Math.random() * colors.length)]
    
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">
      <defs>
        <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" style="stop-color:${color1};stop-opacity:0.8" />
          <stop offset="100%" style="stop-color:${color2};stop-opacity:0.8" />
        </linearGradient>
        <filter id="glow">
          <feGaussianBlur stdDeviation="4" result="coloredBlur"/>
          <feMerge><feMergeNode in="coloredBlur"/><feMergeNode in="SourceGraphic"/></feMerge>
        </filter>
      </defs>
      <rect width="512" height="512" fill="#0a0a1a" rx="16"/>
      <rect width="512" height="512" fill="url(#bg)" rx="16" opacity="0.3"/>
      <circle cx="256" cy="200" r="60" fill="none" stroke="${color1}" stroke-width="2" filter="url(#glow)"/>
      <circle cx="180" cy="320" r="40" fill="none" stroke="${color2}" stroke-width="2" filter="url(#glow)"/>
      <circle cx="340" cy="300" r="50" fill="none" stroke="${color1}" stroke-width="2" filter="url(#glow)"/>
      <line x1="256" y1="260" x2="180" y2="280" stroke="${color1}" stroke-width="1" opacity="0.5"/>
      <line x1="256" y1="260" x2="340" y2="250" stroke="${color2}" stroke-width="1" opacity="0.5"/>
      <text x="256" y="430" text-anchor="middle" fill="white" font-family="monospace" font-size="14" opacity="0.7">AI GENERATED: ${prompt.substring(0, 30)}</text>
      <text x="256" y="460" text-anchor="middle" fill="white" font-family="monospace" font-size="10" opacity="0.4">Local Inference • Mission Control</text>
    </svg>`

    const base64 = Buffer.from(svg).toString('base64')
    const dataUrl = `data:image/svg+xml;base64,${base64}`

    return NextResponse.json({ 
      image: dataUrl,
      prompt,
      model: 'Local Diffusion (Simulated)',
      realGeneration: false,
    })
  } catch (_e) {
    return NextResponse.json({ error: 'Image generation failed' }, { status: 500 })
  }
}
