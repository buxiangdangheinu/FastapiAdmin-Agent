const API = '/api/ai'

async function ensureOk(response) {
  if (response.ok) return response
  const error = await response.json().catch(() => null)
  const detail = typeof error?.detail === 'string' ? error.detail : '请求失败，请检查后端是否已启动。'
  throw new Error(detail)
}

async function get(path) {
  const response = await ensureOk(await fetch(API + path))
  return response.json()
}

export const getAgentInfo = () => get('/info')
export const listConversations = () => get('/conversations')
export const getConversation = (id) => get('/conversations/' + encodeURIComponent(id))

export async function streamChat(question, conversationId, onEvent) {
  const response = await ensureOk(await fetch(API + '/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message: question, conversation_id: conversationId }),
  }))
  if (!response.body) throw new Error('浏览器无法读取流式响应。')

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let result

  function handleLine(line) {
    if (!line.trim()) return
    const event = JSON.parse(line)
    if (event.type === 'error') throw new Error(event.data)
    if (event.type === 'done') result = event.data
    else onEvent(event)
  }

  try {
    while (true) {
      const { value, done } = await reader.read()
      buffer += done ? decoder.decode() : decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop()
      lines.forEach(handleLine)
      if (done) break
    }
    handleLine(buffer)
  } finally {
    if (!result) await reader.cancel().catch(() => {})
    reader.releaseLock()
  }

  if (!result) throw new Error('回答没有完整返回，请重试。')
  return result
}
