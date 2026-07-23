// API 调用封装
const BASE = ''

export async function getStatus() {
  const r = await fetch(`${BASE}/api/status`)
  if (!r.ok) throw new Error(`状态查询失败: ${r.status}`)
  return r.json()
}

export async function writePoint(name, value) {
  const r = await fetch(`${BASE}/api/points/${encodeURIComponent(name)}/write`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ value })
  })
  const data = await r.json()
  if (!r.ok) throw new Error(data.detail || '写入失败')
  return data
}

export async function writeRaw(plc, db, offset, dataHex) {
  const r = await fetch(`${BASE}/api/write_raw`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ plc, db, offset, data_hex: dataHex })
  })
  const data = await r.json()
  if (!r.ok) throw new Error(data.detail || '写入失败')
  return data
}

// WebSocket 实时连接(带自动重连)
export function connectRealtime(onMessage, onStatus) {
  let ws = null
  let retryTimer = null
  let manualClose = false

  function connect() {
    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    ws = new WebSocket(`${proto}://${location.host}/ws/realtime`)
    onStatus('connecting')

    ws.onopen = () => onStatus('connected')
    ws.onmessage = (e) => {
      try { onMessage(JSON.parse(e.data)) } catch (err) { console.error('解析消息失败', err) }
    }
    ws.onclose = () => {
      onStatus('disconnected')
      if (!manualClose) {
        retryTimer = setTimeout(connect, 3000)  // 3秒后重连
      }
    }
    ws.onerror = () => ws.close()
  }

  connect()
  return () => {  // 返回关闭函数
    manualClose = true
    if (retryTimer) clearTimeout(retryTimer)
    if (ws) ws.close()
  }
}
