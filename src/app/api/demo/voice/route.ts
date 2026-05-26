import { NextRequest, NextResponse } from 'next/server'
import { fetchBackend } from '@/services/backend'
import { writeFile, mkdir, copyFile } from 'fs/promises'
import path from 'path'

export async function POST(req: NextRequest) {
  try {
    const body = await req.json()
    const { text } = body 

    if (!text) {
      return NextResponse.json({ error: 'Topic is required' }, { status: 400 })
    }

    // Step 1: Generate the Hinglish Roast text
    const roastResponse = await fetchBackend('/demo/roast', {
      method: 'POST',
      body: JSON.stringify({ topic: text }),
    })

    // FALLBACK ENGINE (in case backend is unreachable)
    const fallbacks: Record<string, string> = {
      "software engineer": "Bhai, do line ka code likhne ke liye... char ghante StackOverflow pe bitate ho! Aur fir bolte ho... 'I am building the future'!",
      "it engineer": "Arre IT engineer saab... router restart karne ke alawa bhi kuch aata hai? Pure din bas 'ticket raise karo' bol ke nikal jaate ho!",
      "manager": "Meeting pe meeting, but output zero! Inka bas chale toh... 'meeting to discuss the next meeting' ka bhi calendar invite bhej dein.",
      "hr": "Bhai, 'we will get back to you' bol ke toh gayab hi ho jate ho. Corporate ghosting ka asli master toh aap hi ho!",
      "developer": "Coding kam... coffee break zyada! Pura din bas bugs ko features bol ke... clients ko ullu banate rehte ho!",
      "tester": "Dev ne code likha nahi ki aapne bug dhund liya... Itna negativity laate kahan se ho bhai?",
    }

    let roastText = text
    if (roastResponse && roastResponse.ok) {
      const data = await roastResponse.json()
      roastText = data.roast
    } else {
      // Try to find a fallback if backend failed
      const topicLower = text.toLowerCase().trim()
      const fallback = fallbacks[topicLower] || Object.entries(fallbacks).find(([key]) => topicLower.includes(key))?.[1]
      if (fallback) {
        roastText = fallback
      } else {
        roastText = `Arre ${text} saab, aapka kaam dekh ke toh logic bhi suicide kar le! Itna talent laate kahan se ho?`
      }
    }

    // Step 2: Convert the roast text to voice (Kokoro)
    const voiceResponse = await fetchBackend('/demo/voice', {
      method: 'POST',
      body: JSON.stringify({ text: roastText }),
    })

    if (voiceResponse && voiceResponse.ok) {
      const data = await voiceResponse.json()
      
      // Move from /tmp to public/generated
      const outputDir = path.join(process.cwd(), 'public', 'generated')
      await mkdir(outputDir, { recursive: true })
      
      const filename = `voice_${Date.now()}.wav`
      const publicPath = path.join(outputDir, filename)
      
      try {
        await copyFile(data.file, publicPath)
        return NextResponse.json({
          ...data,
          file: `/generated/${filename}`,
          roast: roastText,
          status: 'success'
        })
      } catch (e) {
        console.error('Voice file move failed:', e)
        return NextResponse.json({ ...data, roast: roastText, status: 'success' })
      }
    }

    return NextResponse.json({ 
      error: 'Voice synthesis failed',
      roast: roastText 
    }, { status: 500 })
  } catch (error) {
    console.error('Voice API Error:', error)
    return NextResponse.json({ error: 'Internal Server Error' }, { status: 500 })
  }
}
