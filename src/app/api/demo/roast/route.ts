import { NextRequest, NextResponse } from 'next/server'
import { fetchBackend, BACKEND_PATHS } from '@/services/backend'

const ROASTS_HINGLISH: string[] = [
  "Tera code itna messy hai ki garbage collector bhi rula deta hai! 🗑️",
  "Debugging your code is like finding a needle in a haystack... where the haystack is also on fire. 🔥",
  "Tere variable names dekh ke compiler bhi confused hai — 'yeh kya bawal hai?' 🤯",
  "Your code runs? On whose blessings? Definitely not the CPU's. 🙏",
  "Itne bugs hai tere code mein ki entomology department research karne aayega! 🐛",
  "Tera logic itna twisted hai ki pretzel bhi straight lagta hai comparison mein. 🥨",
  "Your deployment strategy: Pray to 47 different gods and hit deploy. 🛐",
  "Tere code ka time complexity? O(my_god_why). ⏰",
  "Production mein deploy karna? That's not DevOps, that's DevOops. 💥",
  "Your git commit messages: 'fix stuff', 'more fixes', 'please work' — real professional. 📝",
]

// Fallback when SDK is not available
function generateFallbackRoast(name: string, topic: string): string {
  const target = name || topic || 'this code'
  const selected: string[] = []
  const indices = new Set<number>()
  while (indices.size < 3) {
    indices.add(Math.floor(Math.random() * ROASTS_HINGLISH.length))
  }
  indices.forEach(i => selected.push(ROASTS_HINGLISH[i]))
  return `🔥 HINGLISH ROAST for "${target}" 🔥\n\n${selected.join('\n\n')}\n\n💀 Roast complete. No AI agents were harmed in the making of this roast.`
}

export async function POST(req: NextRequest) {
  try {
    const body = await req.json()
    const { name, topic } = body
    const target = name || topic || 'this code'

    // Try Python backend first
    const backendResponse = await fetchBackend(BACKEND_PATHS.DEMO_ROAST, {
      method: 'POST',
      body: JSON.stringify({ name, topic }),
    })

    if (backendResponse && backendResponse.ok) {
      try {
        const data = await backendResponse.json()
        return NextResponse.json({ ...data, source: 'python-backend' })
      } catch (_e) {
        // Fall through to fallback
      }
    }

    // Try to use z-ai-web-dev-sdk for real AI roast
    try {
      const ZAI = (await import('z-ai-web-dev-sdk')).default
      const zai = await ZAI.create()
      
      const completion = await zai.chat.completions.create({
        messages: [
          {
            role: 'assistant',
            content: 'You are a hilarious Hinglish-speaking roast master. You roast people and things in a mix of Hindi and English (Hinglish). Use emoji, be creative, be funny but not mean-spirited. Keep each roast to 2-3 lines max. Generate 3 different roasts separated by blank lines.',
          },
          {
            role: 'user',
            content: `Roast this: ${target}. Give me 3 hilarious Hinglish roasts.`,
          },
        ],
        thinking: { type: 'disabled' },
      })

      const roast = completion.choices[0]?.message?.content
      if (roast) {
        return NextResponse.json({ 
          roast: `🔥 HINGLISH ROAST for "${target}" 🔥\n\n${roast}\n\n💀 Roast complete. Powered by Local AI.` 
        })
      }
    } catch (_e) {
      // SDK not available, use fallback
    }

    return NextResponse.json({ roast: generateFallbackRoast(name, topic) })
  } catch (_e) {
    return NextResponse.json({ error: 'Roast generation failed' }, { status: 500 })
  }
}
