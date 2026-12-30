/**
 * Client-side sample media generators for offline testing of Audio, Video, and Image endpoints.
 */

export function buildSampleWavFile(
  filename = 'central_mess_dinner_complaint.wav',
): File {
  const sampleRate = 16000
  const durationSec = 1
  const numSamples = sampleRate * durationSec
  const buffer = new ArrayBuffer(44 + numSamples * 2)
  const view = new DataView(buffer)

  const writeString = (offset: number, str: string) => {
    for (let i = 0; i < str.length; i++) {
      view.setUint8(offset + i, str.charCodeAt(i))
    }
  }

  writeString(0, 'RIFF')
  view.setUint32(4, 36 + numSamples * 2, true)
  writeString(8, 'WAVE')
  writeString(12, 'fmt ')
  view.setUint32(16, 16, true)
  view.setUint16(20, 1, true)
  view.setUint16(22, 1, true)
  view.setUint32(24, sampleRate, true)
  view.setUint32(28, sampleRate * 2, true)
  view.setUint16(32, 2, true)
  view.setUint16(34, 16, true)
  writeString(36, 'data')
  view.setUint32(40, numSamples * 2, true)

  for (let i = 0; i < numSamples; i++) {
    const sample = Math.sin((2 * Math.PI * 440 * i) / sampleRate) * 0.12
    view.setInt16(44 + i * 2, Math.floor(sample * 32767), true)
  }

  return new File([buffer], filename, { type: 'audio/wav' })
}

export function buildSampleMp4File(
  filename = 'hostel_curfew_rules_briefing.mp4',
): File {
  const ftyp = new Uint8Array([
    0x00, 0x00, 0x00, 0x18, 0x66, 0x74, 0x79, 0x70,
    0x6d, 0x70, 0x34, 0x32, 0x00, 0x00, 0x00, 0x00,
    0x6d, 0x70, 0x34, 0x32, 0x69, 0x73, 0x6f, 0x6d,
  ])
  const pad = new Uint8Array(512)
  const blob = new Blob([ftyp, pad], { type: 'video/mp4' })
  return new File([blob], filename, { type: 'video/mp4' })
}

export async function buildSampleDefectImageFile(
  variant: 'mess_food' | 'electrical' = 'mess_food',
): Promise<File> {
  const canvas = document.createElement('canvas')
  canvas.width = 480
  canvas.height = 300
  const ctx = canvas.getContext('2d')
  if (ctx) {
    if (variant === 'mess_food') {
      ctx.fillStyle = '#18202c'
      ctx.fillRect(0, 0, 480, 300)
      ctx.strokeStyle = '#f59e0b'
      ctx.lineWidth = 3
      ctx.strokeRect(70, 65, 340, 170)
      ctx.fillStyle = '#f8fafc'
      ctx.font = 'bold 16px monospace'
      ctx.fillText('CENTRAL MESS • DINNER TRAY CHECK', 76, 155)
    } else {
      ctx.fillStyle = '#090b10'
      ctx.fillRect(0, 0, 480, 300)
      ctx.fillStyle = '#f59e0b'
      ctx.fillRect(190, 90, 100, 120)
      ctx.fillStyle = '#111827'
      ctx.fillRect(205, 105, 70, 90)
      ctx.fillStyle = '#fbbf24'
      ctx.font = 'bold 15px monospace'
      ctx.fillText('CORRIDOR PANEL • DARK OUTAGE', 92, 48)
    }
  }

  const blob = await new Promise<Blob>((resolve) =>
    canvas.toBlob((b) => resolve(b || new Blob()), 'image/png'),
  )
  const name =
    variant === 'mess_food'
      ? 'central_mess_dinner_hygiene.png'
      : 'corridor_spark_panel_outage.png'
  return new File([blob], name, { type: 'image/png' })
}
