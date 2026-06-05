import { NextRequest, NextResponse } from 'next/server'

export async function POST(
  req: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id } = await params
  const backendUrl = `http://localhost:8080/mission/${id}/cancel`

  try {
    const backendRes = await fetch(backendUrl, {
      method: 'POST',
    })

    if (!backendRes.ok) {
      return NextResponse.json(
        { error: 'Failed to cancel mission in backend' },
        { status: backendRes.status }
      )
    }

    const data = await backendRes.json()
    return NextResponse.json(data)
  } catch (err) {
    return NextResponse.json(
      { error: 'Backend connection failed' },
      { status: 500 }
    )
  }
}
