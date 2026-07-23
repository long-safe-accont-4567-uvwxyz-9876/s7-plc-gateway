<template>
  <div class="app">
    <!-- ===== Header ===== -->
    <header class="header">
      <div class="title">
        <span class="logo">⚡</span>
        <h1>S7 PLC 控制台</h1>
      </div>
      <div class="header-right">
        <!-- 修复问题2:状态灯反映真实PLC连接状态,不是WebSocket -->
        <div class="ws-status" :class="plcStatusClass">
          <span class="dot"></span>
          {{ plcStatusText }}
        </div>
      </div>
    </header>

    <!-- ===== 修复问题4:功能分类导航栏 ===== -->
    <nav class="nav-bar">
      <button v-for="tab in tabs" :key="tab.id"
              class="nav-item" :class="{ active: activeTab === tab.id }"
              @click="activeTab = tab.id">
        <span class="nav-icon">{{ tab.icon }}</span>
        <span class="nav-label">{{ tab.label }}</span>
        <span class="nav-badge" v-if="tab.badge">{{ tab.badge }}</span>
      </button>
    </nav>

    <!-- ===== 修复问题1:扫描按钮逻辑修复 ===== -->
    <!-- ===== Tab 1: 设备扫描 ===== -->
    <section v-show="activeTab === 'scan'" class="tab-content">
      <div class="scan-bar">
        <button class="btn-scan" :disabled="scanning" @click="doScan">
          <span v-if="scanning" class="spinner"></span>
          {{ scanning ? '扫描中...' : '🔍 扫描全部网络' }}
        </button>
        <input v-model="manualCidr" placeholder="如 192.168.2.0/24(留空扫全部)" class="cidr-input" />
        <button class="btn-scan-small" :disabled="scanning || !manualCidr" @click="doScanManual">
          扫描此网段
        </button>
      </div>
      <div class="scan-info" v-if="lastScan">
        扫描 {{ lastScan.scan_ranges?.join(', ') }} · 耗时 {{ lastScan.duration_sec }}s · 发现 {{ lastScan.found_count }} 台
      </div>

      <div class="hint-box" v-if="!lastScan && !scanning">
        <strong>使用说明:</strong>
        点击「扫描全部网络」自动发现局域网内的 S7 PLC(开放 TCP 102 端口)。
        扫描范围包括本机所有网段(WiFi + 有线)。
      </div>

      <div class="scan-results" v-if="lastScan && lastScan.devices.length">
        <h3 class="sub-title">发现设备 ({{ lastScan.found_count }})</h3>
        <div v-for="dev in lastScan.devices" :key="dev.ip"
             class="scan-item" :class="{ s7: dev.s7 }">
          <div class="scan-icon">{{ dev.s7 ? '✓' : '?' }}</div>
          <div class="scan-info-box">
            <div class="scan-ip">{{ dev.ip }}:{{ dev.port }}</div>
            <div class="scan-type">
              {{ dev.s7 ? 'S7 PLC' : '未知设备' }}
              <span v-if="dev.error" class="scan-error">· {{ dev.error }}</span>
            </div>
          </div>
          <button class="btn-add" @click="addDevice(dev)">+ 加入监控</button>
        </div>
      </div>

      <div class="empty" v-if="lastScan && lastScan.found_count === 0">
        <div class="empty-icon">📡</div>
        <p>未发现任何设备</p>
        <p class="empty-hint">请确认 PLC 已上电、网线/WiFi 已连接、PUT/GET 已启用</p>
      </div>
    </section>

    <!-- ===== Tab 2: PLC 连接状态 ===== -->
    <section v-show="activeTab === 'status'" class="tab-content">
      <h3 class="sub-title">
        PLC 连接状态
        <span class="count">{{ devices.length }}</span>
      </h3>

      <div class="devices-grid" v-if="devices.length">
        <div v-for="dev in devices" :key="dev.id"
             class="device-card" :class="{ online: dev.connected, offline: !dev.connected, sample: dev.is_sample }">
          <!-- 修复问题3:示例标记 -->
          <div class="sample-tag" v-if="dev.is_sample">示例</div>
          <div class="card-top">
            <div class="status-light" :class="{ on: dev.connected }">
              <span class="light-inner"></span>
            </div>
            <div class="dev-name">{{ dev.name }}</div>
            <button class="btn-probe" @click="probeDevice(dev.id)" title="重新检测">↻</button>
          </div>

          <div class="dev-status" :class="dev.connected ? 'text-online' : 'text-offline'">
            {{ dev.connected ? '已连接' : '未连接' }}
          </div>

          <div class="dev-info">
            <div class="info-row">
              <span class="info-label">IP 地址</span>
              <span class="info-value">{{ dev.ip }}:{{ dev.port }}</span>
            </div>
            <div class="info-row">
              <span class="info-label">机架/槽位</span>
              <span class="info-value">{{ dev.rack }} / {{ dev.slot }}</span>
            </div>
            <div class="info-row" v-if="dev.last_seen">
              <span class="info-label">最后在线</span>
              <span class="info-value">{{ timeAgo(dev.last_seen) }}</span>
            </div>
            <div class="info-row" v-if="dev.last_error && !dev.connected">
              <span class="info-label">错误</span>
              <span class="info-value error">{{ dev.last_error }}</span>
            </div>
          </div>

          <div class="card-progress" v-if="dev.connected">
            <div class="progress-bar"></div>
          </div>
        </div>
      </div>

      <div v-else class="empty">
        <div class="empty-icon">📡</div>
        <p>暂无 PLC 设备</p>
        <p class="empty-hint">去「设备扫描」页发现 PLC,或在「手动添加」页添加</p>
      </div>
    </section>

    <!-- ===== Tab 3: 手动添加 ===== -->
    <section v-show="activeTab === 'add'" class="tab-content">
      <h3 class="sub-title">手动添加 PLC</h3>
      <!-- 修复问题4:分步表单,不再混乱 -->
      <div class="add-form-card">
        <div class="form-group">
          <label>名称 <span class="required">*</span></label>
          <input v-model="addForm.name" placeholder="如:1#线主站 PLC" class="form-input" />
        </div>
        <div class="form-group">
          <label>IP 地址 <span class="required">*</span></label>
          <input v-model="addForm.ip" placeholder="如:192.168.2.1" class="form-input ip" />
        </div>
        <div class="form-row">
          <div class="form-group">
            <label>端口</label>
            <input v-model.number="addForm.port" type="number" class="form-input" />
          </div>
          <div class="form-group">
            <label>机架 (rack)</label>
            <input v-model.number="addForm.rack" type="number" class="form-input" />
          </div>
          <div class="form-group">
            <label>槽位 (slot)</label>
            <input v-model.number="addForm.slot" type="number" class="form-input" />
          </div>
        </div>
        <div class="form-hint-box">
          <strong>机型对照:</strong>
          <ul>
            <li>S7-200 SMART → rack=0, slot=1</li>
            <li>S7-1200/1500 → rack=0, slot=0</li>
          </ul>
        </div>
        <button class="btn-add-form" @click="addManualDevice">+ 添加 PLC</button>
      </div>
    </section>

    <!-- ===== Tab 4: 控制台 ===== -->
    <section v-show="activeTab === 'console'" class="tab-content">
      <h3 class="sub-title">PLC 控制台</h3>
      <div class="console-panel">
        <div class="console-hint" v-if="!onlineDevices.length">
          <div class="empty-icon">🔌</div>
          <p>暂无已连接的 PLC</p>
          <p class="empty-hint">请先在「设备扫描」或「手动添加」中连接 PLC,连接成功后即可在此控制</p>
        </div>
        <div v-else>
          <div class="console-select">
            <label>选择 PLC:</label>
            <select v-model="selectedDevice" class="form-input">
              <option v-for="d in onlineDevices" :key="d.id" :value="d.id">
                {{ d.name }} ({{ d.ip }})
              </option>
            </select>
          </div>
          <div class="console-actions">
            <button class="btn-console" @click="readData">📖 读取数据</button>
            <button class="btn-console" @click="writeData">✍️ 写入数据</button>
          </div>
          <div class="console-log" v-if="consoleLog.length">
            <div v-for="(log, i) in consoleLog" :key="i" class="log-line" :class="log.type">
              <span class="log-time">{{ log.time }}</span>
              <span class="log-msg">{{ log.msg }}</span>
            </div>
          </div>
        </div>
      </div>
    </section>

    <footer class="footer">
      S7 PLC 控制台 · {{ new Date().getFullYear() }} ·
      <a href="https://github.com/" target="_blank" class="gh-link">GitHub</a>
    </footer>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onUnmounted } from 'vue'

const activeTab = ref('scan')
const tabs = computed(() => [
  { id: 'scan', icon: '🔍', label: '设备扫描', badge: '' },
  { id: 'status', icon: '📊', label: '连接状态', badge: devices.value.length || '' },
  { id: 'add', icon: '➕', label: '手动添加', badge: '' },
  { id: 'console', icon: '🎮', label: '控制台', badge: onlineDevices.value.length || '' },
])

const scanning = ref(false)
const lastScan = ref(null)
const devices = ref([])
const manualCidr = ref('')
const selectedDevice = ref('')
const consoleLog = ref([])

const addForm = reactive({
  name: '',
  ip: '',
  port: 102,
  rack: 0,
  slot: 1
})

let closeWs = null

// 修复问题2:状态灯反映PLC真实连接状态
const onlineCount = computed(() => devices.value.filter(d => d.connected).length)
const plcStatusClass = computed(() => {
  if (onlineCount.value > 0) return 'connected'
  if (devices.value.length > 0) return 'offline'
  return 'disconnected'
})
const plcStatusText = computed(() => {
  if (onlineCount.value > 0) return `${onlineCount.value} 台已连接`
  if (devices.value.length > 0) return '全部未连接'
  return '无设备'
})
const onlineDevices = computed(() => devices.value.filter(d => d.connected))

onMounted(() => {
  refreshStatus()
  closeWs = connectWs()
})
onUnmounted(() => { if (closeWs) closeWs() })

// ===== WebSocket =====
function connectWs() {
  let ws = null, retryTimer = null, manualClose = false
  function connect() {
    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    ws = new WebSocket(`${proto}://${location.host}/ws/realtime`)
    ws.onmessage = (e) => {
      try {
        const msg = JSON.parse(e.data)
        if (msg.type === 'initial' && msg.data) {
          devices.value = (msg.data.devices || []).map(d => ({ ...d, is_sample: d.ip === '192.168.2.1' && !d.connected }))
        } else if (msg.type === 'status_change' && msg.device) {
          const idx = devices.value.findIndex(d => d.id === msg.device.id)
          if (idx >= 0) devices.value[idx] = { ...devices.value[idx], ...msg.device }
        }
      } catch (err) { console.error('解析失败', err) }
    }
    ws.onclose = () => { if (!manualClose) retryTimer = setTimeout(connect, 3000) }
    ws.onerror = () => ws.close()
  }
  connect()
  return () => {
    manualClose = true
    if (retryTimer) clearTimeout(retryTimer)
    if (ws) ws.close()
  }
}

// ===== 扫描 =====
async function doScan() {
  if (scanning.value) return
  scanning.value = true; lastScan.value = null
  try {
    const r = await fetch('/api/scan', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({})
    })
    lastScan.value = await r.json()
  } catch (e) { console.error('扫描失败', e) }
  finally { scanning.value = false }
}

async function doScanManual() {
  // 修复问题1:验证输入
  if (scanning.value || !manualCidr.value) return
  scanning.value = true; lastScan.value = null
  try {
    const r = await fetch('/api/scan', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ cidr: manualCidr.value })
    })
    lastScan.value = await r.json()
  } catch (e) { console.error('扫描失败', e) }
  finally { scanning.value = false }
}

async function probeDevice(id) {
  try {
    await fetch('/api/probe', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ device_id: id })
    })
  } catch (e) { console.error('探测失败', e) }
}

async function addDevice(scanDev) {
  const id = 'plc_' + scanDev.ip.replace(/\./g, '_')
  try {
    await fetch('/api/devices', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        id, name: `PLC ${scanDev.ip}`, ip: scanDev.ip, port: scanDev.port,
        rack: scanDev.rack, slot: scanDev.slot
      })
    })
    await refreshStatus()
    activeTab.value = 'status'
  } catch (e) { console.error('添加失败', e) }
}

async function addManualDevice() {
  if (!addForm.ip) return
  const id = 'plc_' + addForm.ip.replace(/\./g, '_')
  try {
    await fetch('/api/devices', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id, ...addForm })
    })
    addForm.name = ''; addForm.ip = ''
    await refreshStatus()
    activeTab.value = 'status'
  } catch (e) { console.error('添加失败', e) }
}

async function refreshStatus() {
  try {
    const r = await fetch('/api/status')
    const d = await r.json()
    devices.value = (d.devices || []).map(d => ({ ...d, is_sample: d.ip === '192.168.2.1' && !d.connected }))
  } catch (e) { console.error(e) }
}

// ===== 控制台操作 =====
function addLog(type, msg) {
  const now = new Date()
  consoleLog.value.unshift({
    type, msg,
    time: `${String(now.getHours()).padStart(2,'0')}:${String(now.getMinutes()).padStart(2,'0')}:${String(now.getSeconds()).padStart(2,'0')}`
  })
  if (consoleLog.value.length > 50) consoleLog.value.pop()
}

async function readData() {
  if (!selectedDevice.value) return
  addLog('info', `读取 ${selectedDevice.value} ...`)
  try {
    const r = await fetch(`/api/plc/${selectedDevice.value}/read?db=1&offset=0&size=32`)
    const d = await r.json()
    if (d.ok) addLog('success', `读取成功: ${d.hex}`)
    else addLog('error', `读取失败: ${d.error}`)
  } catch (e) { addLog('error', `请求失败: ${e.message}`) }
}

async function writeData() {
  if (!selectedDevice.value) return
  // 简单写入示例:写 DB1.0 = 0x1234
  addLog('info', `写入 ${selectedDevice.value} DB1.0 = 0x1234 ...`)
  try {
    const r = await fetch(`/api/plc/${selectedDevice.value}/write`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ db: 1, offset: 0, hex: '1234' })
    })
    const d = await r.json()
    if (d.ok) addLog('success', '写入成功')
    else addLog('error', `写入失败: ${d.error}`)
  } catch (e) { addLog('error', `请求失败: ${e.message}`) }
}

function timeAgo(ts) {
  if (!ts) return '—'
  const sec = Math.floor(Date.now() / 1000 - ts)
  if (sec < 2) return '刚刚'
  if (sec < 60) return `${sec}秒前`
  return `${Math.floor(sec / 60)}分前`
}
</script>

<style scoped>
.app { max-width: 1200px; margin: 0 auto; padding: 0 24px 48px; }

/* Header */
.header {
  display: flex; justify-content: space-between; align-items: center;
  padding: 24px 0 20px; border-bottom: 1px solid var(--border); margin-bottom: 0;
}
.title { display: flex; align-items: center; gap: 12px; }
.logo { font-size: 28px; }
.header h1 { font-size: 22px; font-weight: 600; }
.ws-status {
  display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--text-dim);
  padding: 6px 14px; border-radius: 20px; background: var(--bg-card); border: 1px solid var(--border);
}
.ws-status .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--accent-red); }
.ws-status.connected .dot { background: var(--accent); animation: pulse 2s infinite; }
.ws-status.offline .dot { background: var(--accent-red); animation: pulse 2s infinite; }
.ws-status.disconnected .dot { background: var(--text-dim); }

/* 修复问题4:导航栏 */
.nav-bar {
  display: flex; gap: 4px; padding: 12px 0; border-bottom: 1px solid var(--border);
  margin-bottom: 24px; overflow-x: auto;
}
.nav-item {
  display: flex; align-items: center; gap: 8px;
  padding: 10px 18px; background: transparent; border: none;
  color: var(--text-dim); cursor: pointer; font-size: 14px; border-radius: 8px;
  transition: all 0.2s; white-space: nowrap;
}
.nav-item:hover { background: var(--bg-card); color: var(--text); }
.nav-item.active { background: var(--bg-card); color: var(--accent); font-weight: 600; }
.nav-icon { font-size: 16px; }
.nav-badge {
  font-size: 11px; background: var(--accent-blue); color: #0f1419;
  padding: 1px 7px; border-radius: 10px; font-weight: 600; min-width: 18px; text-align: center;
}
.nav-item.active .nav-badge { background: var(--accent); color: #0f1419; }

/* Tab 内容 */
.tab-content { animation: fadeIn 0.2s ease; }
@keyframes fadeIn { from { opacity: 0; } to { opacity: 1; } }

/* 扫描栏 */
.scan-bar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 16px; }
.btn-scan {
  display: flex; align-items: center; gap: 8px; padding: 12px 24px;
  background: var(--accent); color: #0f1419; border: none; border-radius: 8px;
  cursor: pointer; font-weight: 600; font-size: 14px; transition: all 0.2s;
}
.btn-scan:hover:not(:disabled) { background: #4ae89d; transform: translateY(-1px); }
.btn-scan:disabled { opacity: 0.6; cursor: not-allowed; }
.btn-scan-small {
  padding: 12px 18px; background: var(--bg-card); color: var(--text);
  border: 1px solid var(--border); border-radius: 8px; cursor: pointer; font-size: 13px;
  transition: all 0.2s;
}
.btn-scan-small:hover:not(:disabled) { background: var(--bg-card-hover); border-color: var(--accent); }
.btn-scan-small:disabled { opacity: 0.4; cursor: not-allowed; }
.cidr-input {
  padding: 12px 14px; background: var(--bg-card); border: 1px solid var(--border);
  border-radius: 8px; color: var(--text); font-size: 13px; width: 260px; outline: none;
}
.cidr-input:focus { border-color: var(--accent); }
.scan-info { font-size: 12px; color: var(--text-dim); margin-bottom: 16px; }
.spinner {
  width: 14px; height: 14px; border: 2px solid rgba(15,20,25,0.3);
  border-top-color: #0f1419; border-radius: 50%; animation: spin 0.8s linear infinite;
}

.hint-box {
  padding: 16px 20px; background: rgba(74,158,255,0.08); border: 1px solid rgba(74,158,255,0.2);
  border-radius: 8px; font-size: 13px; color: var(--text-dim); line-height: 1.6;
}

/* 区块标题 */
.sub-title {
  font-size: 15px; font-weight: 600; color: var(--text); margin-bottom: 14px;
  display: flex; align-items: center; gap: 8px;
}
.count {
  font-size: 11px; background: var(--bg-card); color: var(--accent-blue);
  padding: 2px 8px; border-radius: 10px; font-weight: 600;
}

/* 设备卡片 */
.devices-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 14px; }
.device-card {
  background: var(--bg-card); border: 1px solid var(--border); border-radius: var(--radius);
  padding: 20px; transition: all 0.3s ease; position: relative; overflow: hidden;
}
.device-card.online {
  border-color: rgba(61,214,140,0.4);
  box-shadow: 0 0 0 1px rgba(61,214,140,0.1), 0 4px 12px rgba(61,214,140,0.08);
}
.device-card.offline { border-color: rgba(255,91,91,0.2); opacity: 0.85; }
.device-card.sample { border-style: dashed; }

/* 修复问题3:示例标记 */
.sample-tag {
  position: absolute; top: 10px; right: 10px;
  font-size: 10px; padding: 2px 8px; border-radius: 10px;
  background: rgba(255,159,67,0.2); color: var(--accent-orange);
  border: 1px solid rgba(255,159,67,0.3); font-weight: 600;
}
.card-top { display: flex; align-items: center; gap: 12px; margin-bottom: 14px; }
.status-light {
  width: 14px; height: 14px; border-radius: 50%; background: var(--accent-red);
  box-shadow: 0 0 0 3px rgba(255,91,91,0.15); display: flex; align-items: center; justify-content: center;
  transition: all 0.3s;
}
.status-light.on { background: var(--accent); box-shadow: 0 0 0 3px rgba(61,214,140,0.2); }
.status-light.on .light-inner {
  width: 6px; height: 6px; border-radius: 50%; background: #fff; animation: pulse 2s infinite;
}
.dev-name { flex: 1; font-size: 15px; font-weight: 600; }
.btn-probe {
  width: 28px; height: 28px; border: 1px solid var(--border); background: transparent;
  color: var(--text-dim); border-radius: 6px; cursor: pointer; font-size: 14px; transition: all 0.2s;
}
.btn-probe:hover { background: var(--bg-card-hover); color: var(--text); transform: rotate(180deg); }

.dev-status { font-size: 24px; font-weight: 700; margin-bottom: 14px; font-family: 'SF Mono', monospace; }
.text-online { color: var(--accent); }
.text-offline { color: var(--accent-red); }

.dev-info { font-size: 12px; }
.info-row { display: flex; justify-content: space-between; padding: 4px 0; }
.info-label { color: var(--text-dim); }
.info-value { color: var(--text); font-family: 'SF Mono', monospace; }
.info-value.error { color: var(--accent-red); }

.card-progress { position: absolute; bottom: 0; left: 0; right: 0; height: 2px; background: rgba(61,214,140,0.1); overflow: hidden; }
.progress-bar { height: 100%; background: var(--accent); animation: slide 2s ease-in-out infinite; }
@keyframes slide { 0% { transform: translateX(-100%); } 100% { transform: translateX(100%); } }

/* 扫描结果 */
.scan-results { margin-top: 20px; }
.scan-item {
  display: flex; align-items: center; gap: 12px; background: var(--bg-card);
  border: 1px solid var(--border); border-radius: 8px; padding: 12px 16px; margin-bottom: 8px;
}
.scan-item.s7 { border-left: 3px solid var(--accent); }
.scan-icon {
  width: 32px; height: 32px; border-radius: 50%; background: rgba(61,214,140,0.15);
  color: var(--accent); display: flex; align-items: center; justify-content: center; font-weight: 700;
}
.scan-info-box { flex: 1; }
.scan-ip { font-size: 14px; font-weight: 600; font-family: 'SF Mono', monospace; }
.scan-type { font-size: 11px; color: var(--text-dim); }
.scan-error { color: var(--accent-orange); }
.btn-add {
  padding: 6px 14px; background: rgba(74,158,255,0.15); color: var(--accent-blue);
  border: 1px solid rgba(74,158,255,0.3); border-radius: 6px; cursor: pointer; font-size: 12px;
}
.btn-add:hover { background: rgba(74,158,255,0.25); }

/* 空状态 */
.empty { text-align: center; padding: 60px 20px; color: var(--text-dim); }
.empty-icon { font-size: 48px; margin-bottom: 16px; opacity: 0.5; }
.empty-hint { font-size: 12px; margin-top: 8px; }

/* 手动添加表单 - 修复问题4 */
.add-form-card {
  max-width: 560px; background: var(--bg-card); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 24px;
}
.form-group { margin-bottom: 16px; }
.form-group label {
  display: block; font-size: 13px; color: var(--text-dim); margin-bottom: 6px; font-weight: 500;
}
.required { color: var(--accent-red); }
.form-input {
  width: 100%; padding: 10px 14px; background: var(--app-bg); border: 1px solid var(--border);
  border-radius: 8px; color: var(--text); font-size: 14px; outline: none; box-sizing: border-box;
}
.form-input:focus { border-color: var(--accent); }
.form-input.ip { font-family: 'SF Mono', monospace; }
.form-row { display: flex; gap: 12px; }
.form-row .form-group { flex: 1; }
.form-hint-box {
  padding: 12px 16px; background: rgba(255,159,67,0.08); border: 1px solid rgba(255,159,67,0.2);
  border-radius: 8px; font-size: 12px; color: var(--text-dim); margin-bottom: 20px;
}
.form-hint-box ul { margin: 6px 0 0; padding-left: 20px; }
.form-hint-box li { margin: 2px 0; }
.btn-add-form {
  width: 100%; padding: 12px; background: var(--accent-blue); color: #0f1419;
  border: none; border-radius: 8px; cursor: pointer; font-weight: 600; font-size: 14px; transition: all 0.2s;
}
.btn-add-form:hover { background: #5db0ff; }

/* 控制台 */
.console-panel {
  background: var(--bg-card); border: 1px solid var(--border); border-radius: var(--radius); padding: 24px;
}
.console-hint { text-align: center; padding: 40px 20px; color: var(--text-dim); }
.console-select { display: flex; align-items: center; gap: 12px; margin-bottom: 20px; }
.console-select label { font-size: 13px; color: var(--text-dim); white-space: nowrap; }
.console-select .form-input { max-width: 300px; }
.console-actions { display: flex; gap: 12px; margin-bottom: 20px; }
.btn-console {
  padding: 10px 20px; background: var(--bg-card); border: 1px solid var(--border);
  color: var(--text); border-radius: 8px; cursor: pointer; font-size: 13px; transition: all 0.2s;
}
.btn-console:hover { background: var(--bg-card-hover); border-color: var(--accent); }
.console-log {
  background: var(--app-bg); border: 1px solid var(--border); border-radius: 8px;
  padding: 12px; max-height: 400px; overflow-y: auto; font-family: 'SF Mono', monospace; font-size: 12px;
}
.log-line { display: flex; gap: 12px; padding: 4px 0; border-bottom: 1px solid rgba(255,255,255,0.03); }
.log-line.info { color: var(--accent-blue); }
.log-line.success { color: var(--accent); }
.log-line.error { color: var(--accent-red); }
.log-time { color: var(--text-dim); min-width: 60px; }

/* Footer */
.footer {
  text-align: center; color: var(--text-dim); font-size: 12px;
  padding: 24px 0; border-top: 1px solid var(--border); margin-top: 32px;
}
.gh-link { color: var(--accent-blue); text-decoration: none; }
.gh-link:hover { text-decoration: underline; }
</style>
