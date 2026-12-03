/** 教室 WebSocket 连接：自动重连，统一 JSON 协议。 */
export function createClassroomSocket(roomId, token, onMessage, onStateChange) {
  const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
  const base = import.meta.env.VITE_WS_BASE_URL || `${protocol}//${location.host}`
  const url = `${base}/ws/classrooms/${roomId}?token=${encodeURIComponent(token)}`

  let socket = null
  let retry = null
  let closed = false
  let reconnected = false

  function connect() {
    if (closed) return
    onStateChange?.('connecting')
    socket = new WebSocket(url)

    socket.onopen = () => {
      onStateChange?.('open')
      if (reconnected) onMessage({ type: 'client.reconnected' })
      reconnected = true
    }
    socket.onmessage = (event) => {
      try {
        onMessage(JSON.parse(event.data))
      } catch {
        // 忽略非法消息
      }
    }
    socket.onclose = (event) => {
      onStateChange?.('closed')
      if (event.code === 4401) {
        // token 失效：复用全局过期机制跳登录
        window.dispatchEvent(new Event('auth:expired'))
        return
      }
      // 4409 = 同账号新连接已接管（另一标签页/新页面），不自动重连，否则互踢循环
      if (!closed && event.code !== 4409 && event.code !== 4403) {
        retry = setTimeout(connect, 2000)
      }
    }
    socket.onerror = () => {
      onStateChange?.('error')
    }
  }

  connect()

  return {
    send(type, data = {}) {
      if (socket && socket.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ type, data }))
        return true
      }
      return false
    },
    close() {
      closed = true
      if (retry) clearTimeout(retry)
      if (socket) socket.close()
    },
  }
}
