import type { JsonObject } from './types.js'

export async function* parseSseStream(stream: ReadableStream<Uint8Array>): AsyncGenerator<JsonObject> {
  const reader = stream.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  try {
    while (true) {
      const { done, value } = await reader.read()
      buffer += decoder.decode(value, { stream: !done })
      const frames = buffer.split(/\r?\n\r?\n/)
      buffer = frames.pop() ?? ''
      for (const frame of frames) {
        const event = parseFrame(frame)
        if (event === null) return
        if (event !== undefined) yield event
      }
      if (done) break
    }
    if (buffer) {
      const event = parseFrame(buffer)
      if (event !== null && event !== undefined) yield event
    }
  } finally {
    reader.releaseLock()
  }
}

function parseFrame(frame: string): JsonObject | null | undefined {
  const data = frame
    .split(/\r?\n/)
    .filter((line) => line.startsWith('data:'))
    .map((line) => line.slice(5).trimStart())
    .join('\n')
  if (!data) return undefined
  if (data === '[DONE]') return null
  return JSON.parse(data) as JsonObject
}