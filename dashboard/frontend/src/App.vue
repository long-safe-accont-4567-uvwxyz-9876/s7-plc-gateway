<template>
  <div class="app" :class="`nav-${navPosition}`">
    <!-- ===== 侧边导航(左侧模式)===== -->
    <aside v-if="navPosition === 'left'" class="sidebar">
      <div class="sidebar-logo">
        <span class="logo-icon">⚡</span>
        <span class="logo-text">PLC 控制台</span>
      </div>
      <nav class="sidebar-nav">
        <button v-for="tab in tabs" :key="tab.id"
                class="nav-item" :class="{ active: activeTab === tab.id }"
                @click="goTab(tab.id)">
          <span class="nav-icon">{{ tab.icon }}</span>
          <span class="nav-label">{{ tab.label }}</span>
          <span class="nav-badge" v-if="tab.badge">{{ tab.badge }}</span>
        </button>
      </nav>
      <div class="sidebar-footer">
        <button class="nav-item" :class="{ active: activeTab === 'settings' }" @click="goTab('settings')">
          <span class="nav-icon">⚙️</span>
          <span class="nav-label">设置</span>
        </button>
      </div>
    </aside>

    <!-- ===== 主内容区 ===== -->
    <main class="main-content">
      <!-- 顶部导航(顶部模式) -->
      <header v-if="navPosition === 'top'" class="top-header">
        <div class="title">
          <span class="logo-icon">⚡</span>
          <h1>PLC 控制台</h1>
        </div>
        <nav class="top-nav">
          <button v-for="tab in tabs" :key="tab.id"
                  class="nav-item top" :class="{ active: activeTab === tab.id }"
                  @click="goTab(tab.id)">
            <span class="nav-icon">{{ tab.icon }}</span>
            <span class="nav-label">{{ tab.label }}</span>
            <span class="nav-badge" v-if="tab.badge">{{ tab.badge }}</span>
          </button>
          <button class="nav-item top" :class="{ active: activeTab === 'settings' }" @click="goTab('settings')">
            <span class="nav-icon">⚙️</span>
          </button>
        </nav>
        <div class="ws-status" :class="plcStatusClass">
          <span class="dot"></span>{{ plcStatusText }}
        </div>
      </header>

      <!-- 左侧模式的小状态栏 -->
      <div v-if="navPosition === 'left'" class="mini-status" :class="plcStatusClass">
        <span class="dot"></span>{{ plcStatusText }}
      </div>

      <!-- ===== 内容区(带过渡动画) ===== -->
      <div class="content-area">
        <transition name="fade-slide" mode="out-in">
          <!-- Tab: 设备扫描 -->
          <section v-if="activeTab === 'scan'" key="scan" class="tab-content">
            <h2 class="page-title">🔍 设备扫描</h2>
            <div class="scan-bar">
              <button class="btn-primary" :disabled="scanning" @click="doScan">
                <span v-if="scanning" class="spinner"></span>
                {{ scanning ? '扫描中...' : '扫描全部网络' }}
              </button>
              <input v-model="manualCidr" placeholder="如 192.168.2.0/24" class="input" />
              <button class="btn-secondary" :disabled="scanning || !manualCidr" @click="doScanManual">扫描此网段</button>
            </div>
            <div class="info-line" v-if="lastScan">扫描 {{ lastScan.scan_ranges?.join(', ') }} · {{ lastScan.duration_sec }}s · 发现 {{ lastScan.found_count }} 台</div>

            <div class="hint-card" v-if="!lastScan && !scanning">
              点击「扫描全部网络」自动发现 S7(102) 和 Modbus(502) 设备
            </div>

            <div v-if="lastScan?.devices.length" class="list">
              <div v-for="dev in lastScan.devices" :key="dev.ip + dev.port" class="list-item" :class="dev.protocol">
                <div class="list-icon">{{ dev.protocol === 's7' ? '🔷' : '🟠' }}</div>
                <div class="list-info">
                  <div class="list-title">{{ dev.ip }}:{{ dev.port }}</div>
                  <div class="list-sub">{{ dev.protocol.toUpperCase() }} {{ dev.error ? '· ' + dev.error : '' }}</div>
                </div>
                <button class="btn-add" @click="addDevice(dev)">+ 加入监控</button>
              </div>
            </div>
          </section>

          <!-- Tab: 连接状态 -->
          <section v-else-if="activeTab === 'status'" key="status" class="tab-content">
            <h2 class="page-title">📊 连接状态</h2>
            <div class="cards-grid" v-if="devices.length">
              <div v-for="dev in devices" :key="dev.id"
                   class="device-card" :class="{ online: dev.connected, offline: !dev.connected, sample: dev.is_sample }"
                   @click="enterConsole(dev)">
                <div class="sample-tag" v-if="dev.is_sample">示例</div>
                <div class="protocol-tag" :class="dev.protocol">{{ dev.protocol.toUpperCase() }}</div>
                <div class="card-header">
                  <div class="status-light" :class="{ on: dev.connected }"><span></span></div>
                  <div class="dev-name">{{ dev.name }}</div>
                </div>
                <div class="dev-status" :class="dev.connected ? 'text-online' : 'text-offline'">
                  {{ dev.connected ? '已连接' : '未连接' }}
                </div>
                <div class="dev-meta">
                  <div class="meta-row"><span>地址</span><span>{{ dev.ip }}:{{ dev.port }}</span></div>
                  <div class="meta-row" v-if="dev.protocol === 's7'"><span>机架/槽位</span><span>{{ dev.rack }}/{{ dev.slot }}</span></div>
                  <div class="meta-row" v-if="dev.last_error && !dev.connected"><span>错误</span><span class="err">{{ dev.last_error }}</span></div>
                </div>
                <div class="card-hint">点击进入控制台 →</div>
              </div>
            </div>
            <div v-else class="empty-hint">尚未添加设备,请前往「设备扫描」或「手动添加」</div>
          </section>

          <!-- Tab: 手动添加 -->
          <section v-else-if="activeTab === 'add'" key="add" class="tab-content">
            <h2 class="page-title">➕ 手动添加 PLC</h2>
            <div class="form-card">
              <div class="form-group">
                <label>名称</label>
                <input v-model="addForm.name" placeholder="1#线主站" class="input" />
              </div>
              <div class="form-group">
                <label>IP 地址</label>
                <input v-model="addForm.ip" placeholder="192.168.2.1" class="input mono" />
              </div>
              <div class="form-row">
                <div class="form-group">
                  <label>协议</label>
                  <select v-model="addForm.protocol" class="input">
                    <option value="s7">S7 (西门子)</option>
                    <option value="modbus">Modbus TCP</option>
                  </select>
                </div>
                <div class="form-group"><label>端口</label><input v-model.number="addForm.port" type="number" class="input" /></div>
              </div>
              <div class="form-row" v-if="addForm.protocol === 's7'">
                <div class="form-group"><label>Rack</label><input v-model.number="addForm.rack" type="number" class="input" /></div>
                <div class="form-group"><label>Slot</label><input v-model.number="addForm.slot" type="number" class="input" /></div>
              </div>
              <label class="checkbox">
                <input type="checkbox" v-model="addForm.is_sample" /> 设为示例设备(模拟连接,可立即操作)
              </label>
              <button class="btn-primary full" @click="addManualDevice">+ 添加</button>
            </div>
          </section>

          <!-- Tab: 控制台(PLC 列表) -->
          <section v-else-if="activeTab === 'console'" key="console" class="tab-content">
            <h2 class="page-title">🎮 控制台</h2>
            <p class="page-desc">选择一台 PLC 查看具体操作</p>
            <div class="cards-grid" v-if="devices.length">
              <div v-for="dev in devices" :key="dev.id"
                   class="device-card console-entry" :class="{ online: dev.connected, offline: !dev.connected, sample: dev.is_sample }"
                   @click="enterConsole(dev)">
                <div class="sample-tag" v-if="dev.is_sample">示例</div>
                <div class="protocol-tag" :class="dev.protocol">{{ dev.protocol.toUpperCase() }}</div>
                <div class="card-header">
                  <div class="status-light" :class="{ on: dev.connected }"><span></span></div>
                  <div class="dev-name">{{ dev.name }}</div>
                </div>
                <div class="dev-status" :class="dev.connected ? 'text-online' : 'text-offline'">
                  {{ dev.connected ? '已连接' : '未连接' }}
                </div>
                <div class="card-hint">{{ dev.connected ? '点击进入操作 →' : '未连接' }}</div>
              </div>
            </div>
            <div v-else class="empty-hint">尚未添加设备</div>
          </section>

          <!-- Tab: 设置 -->
          <section v-else-if="activeTab === 'settings'" key="settings" class="tab-content">
            <h2 class="page-title">⚙️ 设置</h2>
            <div class="form-card">
              <div class="setting-group">
                <label class="setting-label">导航栏位置</label>
                <div class="radio-group">
                  <label class="radio">
                    <input type="radio" v-model="navPosition" value="left" /> 左侧
                  </label>
                  <label class="radio">
                    <input type="radio" v-model="navPosition" value="top" /> 顶部
                  </label>
                </div>
                <div class="setting-hint">切换后立即生效,设置会保存在本地</div>
              </div>
              <div class="setting-group">
                <label class="setting-label">轮询周期(自动刷新)</label>
                <div class="radio-group">
                  <label class="radio"><input type="radio" v-model="pollInterval" :value="500" /> 0.5s</label>
                  <label class="radio"><input type="radio" v-model="pollInterval" :value="1000" /> 1s</label>
                  <label class="radio"><input type="radio" v-model="pollInterval" :value="2000" /> 2s</label>
                </div>
                <div class="setting-hint">影响控制台内自动刷新的间隔</div>
              </div>
              <div class="setting-group">
                <button class="btn-secondary" @click="clearLocal">清除本地设置</button>
              </div>
            </div>
          </section>
        </transition>
      </div>
    </main>

    <!-- ===== PLC 操作面板(模态层)===== -->
    <transition name="slide-right">
      <div v-if="currentDevice" class="console-panel" :class="{ 'with-left-nav': navPosition === 'left' }">
        <div class="panel-header">
          <button class="btn-back" @click="exitConsole">← 返回</button>
          <div class="panel-title">
            <div class="status-light small" :class="{ on: currentDevice.connected }"><span></span></div>
            <span>{{ currentDevice.name }}</span>
            <span class="protocol-tag small" :class="currentDevice.protocol">{{ currentDevice.protocol.toUpperCase() }}</span>
            <span class="sample-tag small" v-if="currentDevice.is_sample">示例</span>
          </div>
          <div class="panel-info">{{ currentDevice.ip }}:{{ currentDevice.port }}</div>
        </div>

        <!-- 面板内的 Tab 切换 -->
        <div class="panel-tabs">
          <button v-for="t in panelTabs" :key="t.id"
                  class="panel-tab" :class="{ active: panelTab === t.id }"
                  @click="panelTab = t.id">
            <span>{{ t.icon }}</span>{{ t.label }}
          </button>
        </div>

        <div class="panel-body">
          <transition name="fade-slide" mode="out-in">
            <!-- ===== 快捷操作 ===== -->
            <div v-if="panelTab === 'quick'" key="quick" class="op-tab">
              <div class="op-section">
                <h3>🚀 一键读取</h3>
                <div class="quick-grid">
                  <button class="quick-btn" @click="quickRead(0,'float32')">
                    <span class="qb-icon">🌡️</span>
                    <span class="qb-label">温度</span>
                    <span class="qb-addr">DB1.0</span>
                  </button>
                  <button class="quick-btn" @click="quickRead(4,'float32')">
                    <span class="qb-icon">💨</span>
                    <span class="qb-label">压力</span>
                    <span class="qb-addr">DB1.4</span>
                  </button>
                  <button class="quick-btn" @click="quickRead(8,'uint16')">
                    <span class="qb-icon">⚙️</span>
                    <span class="qb-label">运行状态</span>
                    <span class="qb-addr">DB1.8</span>
                  </button>
                  <button class="quick-btn" @click="quickRead(10,'float32')">
                    <span class="qb-icon">调速</span>
                    <span class="qb-label">设定速度</span>
                    <span class="qb-addr">DB1.10</span>
                  </button>
                  <button class="quick-btn" @click="quickRead(14,'uint32')">
                    <span class="qb-icon">📦</span>
                    <span class="qb-label">产量计数</span>
                    <span class="qb-addr">DB1.14</span>
                  </button>
                  <button class="quick-btn" @click="quickRead(18,'uint16')">
                    <span class="qb-icon">⚠️</span>
                    <span class="qb-label">故障代码</span>
                    <span class="qb-addr">DB1.18</span>
                  </button>
                </div>
              </div>

              <div class="op-section">
                <h3>🎮 控制命令(触发器)</h3>
                <div class="trigger-grid">
                  <button class="trigger-btn start" @click="triggerCommand(8, 1, '启动')">
                    <span class="tg-icon">▶</span>启动
                  </button>
                  <button class="trigger-btn stop" @click="triggerCommand(8, 0, '停止')">
                    <span class="tg-icon">■</span>停止
                  </button>
                  <button class="trigger-btn reset" @click="triggerCommand(18, 0, '复位故障')">
                    <span class="tg-icon">↻</span>复位故障
                  </button>
                  <button class="trigger-btn clear" @click="triggerCommand(14, 0, '清零产量')">
                    <span class="tg-icon">∅</span>清零产量
                  </button>
                </div>
              </div>

              <div class="op-section">
                <h3>📊 实时仪表</h3>
                <div class="gauge-grid" v-if="quickValues.size">
                  <div class="gauge-card" v-for="[k, v] in quickValues" :key="k">
                    <div class="gauge-label">{{ k }}</div>
                    <div class="gauge-value">{{ formatVal(v.value) }}</div>
                    <div class="gauge-addr">@{{ v.address }} · {{ v.data_type }}</div>
                  </div>
                </div>
                <div v-else class="log-empty">点击上方按钮读取数据</div>
              </div>
            </div>

            <!-- ===== 单点读写 ===== -->
            <div v-else-if="panelTab === 'single'" key="single" class="op-tab">
              <div class="op-section">
                <h3>📖 单点读写</h3>
                <div class="op-form">
                  <div class="form-group inline">
                    <label>地址</label>
                    <input v-model.number="opForm.address" type="number" placeholder="0" class="input tiny" />
                  </div>
                  <div class="form-group inline">
                    <label>类型</label>
                    <select v-model="opForm.data_type" class="input small">
                      <option v-for="t in dataTypes" :key="t" :value="t">{{ t }}</option>
                    </select>
                  </div>
                  <div class="form-group inline">
                    <label>写入值</label>
                    <input v-model="opForm.value" placeholder="可选" class="input small" />
                  </div>
                </div>
                <div class="op-actions">
                  <button class="op-btn" @click="doRead">📖 读取</button>
                  <button class="op-btn write" @click="doWrite">✍️ 写入</button>
                  <button class="op-btn ghost" @click="autoRefresh = !autoRefresh" :class="{ on: autoRefresh }">
                    {{ autoRefresh ? '⏸ 停止轮询' : '▶ 自动刷新' }}
                  </button>
                </div>
                <div class="op-result" v-if="opResult">
                  <span class="result-label">结果:</span>
                  <span class="result-value" :class="opResult.ok ? 'ok' : 'err'">
                    {{ opResult.ok ? JSON.stringify(opResult.value) : opResult.error }}
                  </span>
                  <span class="result-meta" v-if="opResult.ok"> · {{ opResult.data_type }} @{{ opResult.address }}</span>
                </div>
              </div>
            </div>

            <!-- ===== 批量操作 ===== -->
            <div v-else-if="panelTab === 'batch'" key="batch" class="op-tab">
              <div class="op-section">
                <h3>📚 批量读取</h3>
                <div class="batch-list">
                  <div v-for="(item, i) in batchReadItems" :key="'r'+i" class="batch-row">
                    <input v-model.number="item.address" type="number" placeholder="地址" class="input tiny" />
                    <select v-model="item.data_type" class="input small">
                      <option v-for="t in dataTypes" :key="t" :value="t">{{ t }}</option>
                    </select>
                    <span class="batch-val" :class="item.result?.ok ? 'ok' : (item.result ? 'err' : '')">
                      {{ item.result ? (item.result.ok ? JSON.stringify(item.result.value) : item.result.error) : '—' }}
                    </span>
                    <button class="op-btn tiny" @click="batchReadItems.splice(i,1)">✕</button>
                  </div>
                  <div class="op-actions">
                    <button class="op-btn tiny" @click="batchReadItems.push({address:0,data_type:'uint16',result:null})">+ 添加</button>
                    <button class="op-btn primary tiny" @click="doBatchRead">批量读取</button>
                  </div>
                </div>
              </div>

              <div class="op-section">
                <h3>✍️ 批量写入</h3>
                <div class="batch-list">
                  <div v-for="(item, i) in batchWriteItems" :key="'w'+i" class="batch-row">
                    <input v-model.number="item.address" type="number" placeholder="地址" class="input tiny" />
                    <select v-model="item.data_type" class="input small">
                      <option v-for="t in dataTypes" :key="t" :value="t">{{ t }}</option>
                    </select>
                    <input v-model="item.value" placeholder="值" class="input small" />
                    <span class="batch-val" :class="item.result?.ok ? 'ok' : (item.result ? 'err' : '')">
                      {{ item.result ? (item.result.ok ? '✓' : item.result.error) : '—' }}
                    </span>
                    <button class="op-btn tiny" @click="batchWriteItems.splice(i,1)">✕</button>
                  </div>
                  <div class="op-actions">
                    <button class="op-btn tiny" @click="batchWriteItems.push({address:0,data_type:'uint16',value:0,result:null})">+ 添加</button>
                    <button class="op-btn primary tiny" @click="doBatchWrite">批量写入</button>
                  </div>
                </div>
              </div>
            </div>

            <!-- ===== 位操作 ===== -->
            <div v-else-if="panelTab === 'bit'" key="bit" class="op-tab">
              <div class="op-section">
                <h3>🔘 位操作</h3>
                <div class="op-form">
                  <div class="form-group inline">
                    <label>字节地址</label>
                    <input v-model.number="bitForm.address" type="number" placeholder="0" class="input tiny" />
                  </div>
                  <div class="form-group inline">
                    <label>位号(0-7)</label>
                    <input v-model.number="bitForm.bit" type="number" min="0" max="7" class="input tiny" />
                  </div>
                </div>
                <div class="op-actions">
                  <button class="op-btn" @click="doBitRead">🔍 读位</button>
                  <button class="op-btn write" @click="doBitWrite(true)">✓ 置 1</button>
                  <button class="op-btn write" @click="doBitWrite(false)">✗ 置 0</button>
                  <button class="op-btn ghost" @click="doBitToggle">↔ 翻转</button>
                </div>
                <div class="op-result" v-if="bitResult">
                  <span class="result-label">位值:</span>
                  <span class="result-value" :class="bitResult.ok ? 'ok' : 'err'">
                    {{ bitResult.ok ? (bitResult.value ? 'TRUE (1)' : 'FALSE (0)') : bitResult.error }}
                  </span>
                </div>
              </div>

              <div class="op-section">
                <h3>🔢 8 位可视化</h3>
                <div class="bit-visual">
                  <button v-for="b in 8" :key="b"
                          class="bit-cell"
                          :class="{ on: bitCells[8-b] }"
                          @click="toggleBitVisual(8-b)">
                    <span class="bit-num">{{ 8-b }}</span>
                    <span class="bit-val">{{ bitCells[8-b] ? 1 : 0 }}</span>
                  </button>
                </div>
                <div class="setting-hint">点击位单元可翻转该位(地址 {{ bitForm.address }})</div>
                <button class="op-btn" @click="refreshBitVisual">🔄 刷新</button>
              </div>
            </div>

            <!-- ===== 内存地图 ===== -->
            <div v-else-if="panelTab === 'memory'" key="memory" class="op-tab">
              <div class="op-section">
                <h3>🗺️ 内存地图</h3>
                <div class="op-form">
                  <div class="form-group inline">
                    <label>起始地址</label>
                    <input v-model.number="memForm.start" type="number" class="input tiny" />
                  </div>
                  <div class="form-group inline">
                    <label>长度</label>
                    <select v-model="memForm.length" class="input small">
                      <option :value="32">32 字节</option>
                      <option :value="64">64 字节</option>
                      <option :value="128">128 字节</option>
                      <option :value="256">256 字节</option>
                    </select>
                  </div>
                  <button class="op-btn primary" @click="loadMemoryMap">🔄 加载</button>
                  <button class="op-btn ghost" @click="memAutoRefresh = !memAutoRefresh" :class="{ on: memAutoRefresh }">
                    {{ memAutoRefresh ? '⏸ 停止' : '▶ 自动' }}
                  </button>
                </div>

                <div class="memory-view" v-if="memoryMap">
                  <div class="mem-toolbar">
                    <span class="mem-info">0x{{ memoryMap.start.toString(16).toUpperCase().padStart(4,'0') }} ~ 0x{{ (memoryMap.start + memoryMap.length - 1).toString(16).toUpperCase().padStart(4,'0') }}</span>
                    <span class="mem-info">{{ memoryMap.length }} bytes</span>
                  </div>
                  <div class="mem-grid">
                    <div class="mem-row mem-head">
                      <span class="mem-offset">OFFSET</span>
                      <span v-for="c in 16" :key="c" class="mem-cell head">+{{ (c-1).toString(16).toUpperCase() }}</span>
                      <span class="mem-ascii">ASCII</span>
                    </div>
                    <div v-for="row in memRows" :key="row.offset" class="mem-row">
                      <span class="mem-offset">0x{{ row.offset.toString(16).toUpperCase().padStart(4,'0') }}</span>
                      <span v-for="(b, i) in row.bytes" :key="i"
                            class="mem-cell"
                            :class="{ nonzero: b !== 0 }">{{ b.toString(16).toUpperCase().padStart(2,'0') }}</span>
                      <span class="mem-ascii">{{ row.ascii }}</span>
                    </div>
                  </div>
                </div>
                <div v-else class="log-empty">点击「加载」查看 PLC 内存</div>
              </div>
            </div>

            <!-- ===== 操作日志 ===== -->
            <div v-else-if="panelTab === 'log'" key="log" class="op-tab">
              <div class="op-section">
                <h3>
                  📝 操作日志
                  <button class="op-btn tiny" @click="logList = []" v-if="logList.length">清空</button>
                </h3>
                <div class="log-box" v-if="logList.length">
                  <div v-for="(log, i) in logList" :key="i" class="log-line" :class="log.type">
                    <span class="log-time">{{ log.time }}</span>
                    <span class="log-msg">{{ log.msg }}</span>
                  </div>
                </div>
                <div v-else class="log-empty">暂无操作记录</div>
              </div>
            </div>
          </transition>
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onUnmounted, watch } from 'vue'

const navPosition = ref(localStorage.getItem('navPosition') || 'left')
const pollInterval = ref(parseInt(localStorage.getItem('pollInterval') || '1000'))
const activeTab = ref('scan')
const panelTab = ref('quick')
const scanning = ref(false)
const lastScan = ref(null)
const devices = ref([])
const manualCidr = ref('')
const currentDevice = ref(null)
const autoRefresh = ref(false)
const memAutoRefresh = ref(false)
const opResult = ref(null)
const bitResult = ref(null)
const memoryMap = ref(null)
const logList = ref([])
const quickValues = reactive(new Map())
const bitCells = reactive([0,0,0,0,0,0,0,0])
const dataTypes = ['bool', 'uint16', 'int16', 'uint32', 'float32', 'string', 'hex']

const opForm = reactive({ address: 0, data_type: 'uint16', value: '' })
const bitForm = reactive({ address: 0, bit: 0 })
const memForm = reactive({ start: 0, length: 64 })
const batchReadItems = ref([{ address: 0, data_type: 'uint16', result: null }])
const batchWriteItems = ref([{ address: 0, data_type: 'uint16', value: 0, result: null }])
const addForm = reactive({ name: '', ip: '', port: 102, rack: 0, slot: 1, protocol: 's7', is_sample: false })

watch(navPosition, (v) => localStorage.setItem('navPosition', v))
watch(pollInterval, (v) => localStorage.setItem('pollInterval', String(v)))

const tabs = computed(() => [
  { id: 'scan', icon: '🔍', label: '设备扫描', badge: '' },
  { id: 'status', icon: '📊', label: '连接状态', badge: devices.value.length || '' },
  { id: 'console', icon: '🎮', label: '控制台', badge: '' },
  { id: 'add', icon: '➕', label: '手动添加', badge: '' },
])

const panelTabs = [
  { id: 'quick', icon: '🚀', label: '快捷' },
  { id: 'single', icon: '📖', label: '单点' },
  { id: 'batch', icon: '📚', label: '批量' },
  { id: 'bit', icon: '🔘', label: '位操作' },
  { id: 'memory', icon: '🗺️', label: '内存' },
  { id: 'log', icon: '📝', label: '日志' },
]

const onlineCount = computed(() => devices.value.filter(d => d.connected).length)
const plcStatusClass = computed(() => onlineCount.value > 0 ? 'online' : (devices.value.length > 0 ? 'offline' : 'none'))
const plcStatusText = computed(() => onlineCount.value > 0 ? `${onlineCount.value} 台已连接` : (devices.value.length > 0 ? '全部未连接' : '无设备'))

const memRows = computed(() => {
  if (!memoryMap.value) return []
  const hex = memoryMap.value.hex
  const bytes = []
  for (let i = 0; i < hex.length; i += 2) {
    bytes.push(parseInt(hex.substr(i, 2), 16))
  }
  const rows = []
  for (let i = 0; i < bytes.length; i += 16) {
    const slice = bytes.slice(i, i + 16)
    rows.push({
      offset: memoryMap.value.start + i,
      bytes: slice.concat(Array(16).fill(0)).slice(0, 16),
      ascii: slice.map(b => (b >= 32 && b < 127) ? String.fromCharCode(b) : '.').join('')
    })
  }
  return rows
})

let closeWs = null, refreshTimer = null, memTimer = null

onMounted(() => { refreshStatus(); closeWs = connectWs() })
onUnmounted(() => {
  if (closeWs) closeWs()
  if (refreshTimer) clearInterval(refreshTimer)
  if (memTimer) clearInterval(memTimer)
})

function goTab(t) { activeTab.value = t }

function clearLocal() {
  localStorage.removeItem('navPosition')
  localStorage.removeItem('pollInterval')
  navPosition.value = 'left'
  pollInterval.value = 1000
}

function connectWs() {
  let ws = null, retry = null, closed = false
  function connect() {
    const p = location.protocol === 'https:' ? 'wss' : 'ws'
    ws = new WebSocket(`${p}://${location.host}/ws/realtime`)
    ws.onmessage = (e) => {
      try {
        const m = JSON.parse(e.data)
        if (m.type === 'initial') devices.value = m.data.devices || []
        else if (m.type === 'status_change') {
          const i = devices.value.findIndex(d => d.id === m.device.id)
          if (i >= 0) devices.value[i] = { ...devices.value[i], ...m.device }
          if (currentDevice.value?.id === m.device.id) currentDevice.value = { ...currentDevice.value, ...m.device }
        }
      } catch (err) {}
    }
    ws.onclose = () => { if (!closed) retry = setTimeout(connect, 3000) }
    ws.onerror = () => ws.close()
  }
  connect()
  return () => { closed = true; if (retry) clearTimeout(retry); if (ws) ws.close() }
}

async function refreshStatus() {
  try {
    const r = await fetch('/api/status')
    devices.value = (await r.json()).devices || []
  } catch (e) {}
}

async function doScan() {
  if (scanning.value) return
  scanning.value = true; lastScan.value = null
  try {
    const r = await fetch('/api/scan', { method: 'POST', headers: {'Content-Type':'application/json'}, body: '{}' })
    lastScan.value = await r.json()
  } catch (e) {} finally { scanning.value = false }
}

async function doScanManual() {
  if (scanning.value || !manualCidr.value) return
  scanning.value = true; lastScan.value = null
  try {
    const r = await fetch('/api/scan', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({cidr: manualCidr.value}) })
    lastScan.value = await r.json()
  } catch (e) {} finally { scanning.value = false }
}

async function addDevice(scanDev) {
  const id = 'plc_' + scanDev.ip.replace(/\./g, '_')
  await fetch('/api/devices', { method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ id, name: `PLC ${scanDev.ip}`, ip: scanDev.ip, port: scanDev.port, protocol: scanDev.protocol, rack: 0, slot: scanDev.protocol === 's7' ? 1 : 0 }) })
  await refreshStatus(); activeTab.value = 'status'
}

async function addManualDevice() {
  if (!addForm.ip) return
  const id = 'plc_' + addForm.ip.replace(/\./g, '_')
  await fetch('/api/devices', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ id, ...addForm }) })
  addForm.name = ''; addForm.ip = ''; await refreshStatus(); activeTab.value = 'status'
}

function enterConsole(dev) {
  if (!dev.connected) return
  currentDevice.value = dev
  panelTab.value = 'quick'
  quickValues.clear()
  addLog('info', `进入 ${dev.name} 控制台`)
}

function exitConsole() {
  currentDevice.value = null
  autoRefresh.value = false
  memAutoRefresh.value = false
  quickValues.clear()
}

function addLog(type, msg) {
  const n = new Date()
  logList.value.unshift({ type, msg, time: `${String(n.getHours()).padStart(2,'0')}:${String(n.getMinutes()).padStart(2,'0')}:${String(n.getSeconds()).padStart(2,'0')}` })
  if (logList.value.length > 80) logList.value.pop()
}

function formatVal(v) {
  if (typeof v === 'number') return Number.isInteger(v) ? v : v.toFixed(3)
  return v
}

async function doRead() {
  if (!currentDevice.value) return
  addLog('info', `读取 @${opForm.address} (${opForm.data_type})`)
  try {
    const r = await fetch(`/api/plc/${currentDevice.value.id}/read`, { method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ address: opForm.address, data_type: opForm.data_type, count: 1 }) })
    opResult.value = await r.json()
    if (opResult.value.ok) addLog('success', `读取成功: ${JSON.stringify(opResult.value.value)}`)
    else addLog('error', `读取失败: ${opResult.value.error}`)
  } catch (e) { addLog('error', e.message) }
}

async function doWrite() {
  if (!currentDevice.value) return
  let val = opForm.value
  if (opForm.data_type === 'bool') val = val === 'true' || val === '1'
  else if (['uint16','int16','uint32'].includes(opForm.data_type)) val = parseInt(val) || 0
  else if (opForm.data_type === 'float32') val = parseFloat(val) || 0
  addLog('info', `写入 @${opForm.address} = ${val} (${opForm.data_type})`)
  try {
    const r = await fetch(`/api/plc/${currentDevice.value.id}/write`, { method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ address: opForm.address, value: val, data_type: opForm.data_type }) })
    const d = await r.json()
    if (d.ok) { addLog('success', '写入成功'); await doRead() }
    else addLog('error', `写入失败: ${d.error}`)
  } catch (e) { addLog('error', e.message) }
}

async function quickRead(addr, type) {
  if (!currentDevice.value) return
  opForm.address = addr; opForm.data_type = type
  addLog('info', `快捷读取 @${addr} (${type})`)
  try {
    const r = await fetch(`/api/plc/${currentDevice.value.id}/read`, { method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ address: addr, data_type: type, count: 1 }) })
    const d = await r.json()
    if (d.ok) {
      const label = addr === 0 ? '温度' : addr === 4 ? '压力' : addr === 8 ? '运行状态' : addr === 10 ? '设定速度' : addr === 14 ? '产量' : addr === 18 ? '故障' : `@${addr}`
      quickValues.set(label, { value: d.value, address: addr, data_type: type })
      addLog('success', `${label} = ${JSON.stringify(d.value)}`)
    } else addLog('error', `读取失败: ${d.error}`)
  } catch (e) { addLog('error', e.message) }
}

async function triggerCommand(addr, val, name) {
  if (!currentDevice.value) return
  addLog('info', `触发命令: ${name} (@${addr} = ${val})`)
  try {
    const r = await fetch(`/api/plc/${currentDevice.value.id}/write`, { method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ address: addr, value: val, data_type: addr === 8 ? 'uint16' : (addr === 14 ? 'uint32' : 'uint16') }) })
    const d = await r.json()
    if (d.ok) addLog('success', `${name} 已执行`)
    else addLog('error', `${name} 失败: ${d.error}`)
  } catch (e) { addLog('error', e.message) }
}

async function doBatchRead() {
  if (!currentDevice.value) return
  addLog('info', `批量读取 ${batchReadItems.value.length} 项`)
  try {
    const r = await fetch(`/api/plc/${currentDevice.value.id}/batch_read`, { method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ items: batchReadItems.value.map(i => ({address: i.address, data_type: i.data_type})) }) })
    const d = await r.json()
    if (d.ok) {
      d.results.forEach((r, i) => { batchReadItems.value[i].result = r.result })
      addLog('success', '批量读取完成')
    }
  } catch (e) { addLog('error', e.message) }
}

async function doBatchWrite() {
  if (!currentDevice.value) return
  addLog('info', `批量写入 ${batchWriteItems.value.length} 项`)
  try {
    const r = await fetch(`/api/plc/${currentDevice.value.id}/batch_write`, { method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ items: batchWriteItems.value.map(i => ({address: i.address, value: i.value, data_type: i.data_type})) }) })
    const d = await r.json()
    if (d.ok) {
      d.results.forEach((r, i) => { batchWriteItems.value[i].result = r.result })
      addLog('success', '批量写入完成')
    }
  } catch (e) { addLog('error', e.message) }
}

async function doBitRead() {
  if (!currentDevice.value) return
  addLog('info', `读位 @${bitForm.address}.${bitForm.bit}`)
  try {
    const r = await fetch(`/api/plc/${currentDevice.value.id}/bit`, { method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ address: bitForm.address, bit: bitForm.bit, value: null }) })
    bitResult.value = await r.json()
    if (bitResult.value.ok) {
      addLog('success', `位值 = ${bitResult.value.value ? 1 : 0}`)
      bitCells[bitForm.bit] = bitResult.value.value ? 1 : 0
    } else addLog('error', bitResult.value.error)
  } catch (e) { addLog('error', e.message) }
}

async function doBitWrite(val) {
  if (!currentDevice.value) return
  addLog('info', `写位 @${bitForm.address}.${bitForm.bit} = ${val ? 1 : 0}`)
  try {
    const r = await fetch(`/api/plc/${currentDevice.value.id}/bit`, { method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ address: bitForm.address, bit: bitForm.bit, value: val }) })
    const d = await r.json()
    if (d.ok) { addLog('success', '位写入成功'); bitCells[bitForm.bit] = val ? 1 : 0; await doBitRead() }
    else addLog('error', d.error)
  } catch (e) { addLog('error', e.message) }
}

async function doBitToggle() {
  if (!currentDevice.value) return
  await doBitRead()
  if (bitResult.value?.ok) {
    await doBitWrite(!bitResult.value.value)
  }
}

async function toggleBitVisual(idx) {
  bitForm.bit = idx
  await doBitToggle()
}

async function refreshBitVisual() {
  // 读取整个字节并展开为 8 位
  if (!currentDevice.value) return
  try {
    const r = await fetch(`/api/plc/${currentDevice.value.id}/read`, { method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ address: bitForm.address, data_type: 'uint16', count: 1 }) })
    const d = await r.json()
    if (d.ok) {
      const v = d.value || 0
      for (let i = 0; i < 8; i++) {
        bitCells[i] = (v >> i) & 1
      }
      addLog('info', `刷新位图 @${bitForm.address} = 0x${v.toString(16).padStart(2,'0')}`)
    }
  } catch (e) {}
}

async function loadMemoryMap() {
  if (!currentDevice.value) return
  addLog('info', `加载内存 @${memForm.start} (${memForm.length}B)`)
  try {
    const r = await fetch(`/api/plc/${currentDevice.value.id}/memory_map?start=${memForm.start}&length=${memForm.length}`)
    memoryMap.value = await r.json()
    if (memoryMap.value.ok) addLog('success', `内存加载成功,${memoryMap.value.length} 字节`)
    else addLog('error', memoryMap.value.error)
  } catch (e) { addLog('error', e.message) }
}

// 自动刷新单点
watch(autoRefresh, (v) => {
  if (refreshTimer) clearInterval(refreshTimer)
  if (v) {
    refreshTimer = setInterval(async () => {
      if (currentDevice.value) await doRead()
    }, pollInterval.value)
  }
})

// 自动刷新内存
watch(memAutoRefresh, (v) => {
  if (memTimer) clearInterval(memTimer)
  if (v) {
    memTimer = setInterval(async () => {
      if (currentDevice.value) await loadMemoryMap()
    }, pollInterval.value)
  }
})

watch(pollInterval, () => {
  if (autoRefresh.value) {
    if (refreshTimer) clearInterval(refreshTimer)
    refreshTimer = setInterval(async () => {
      if (currentDevice.value) await doRead()
    }, pollInterval.value)
  }
  if (memAutoRefresh.value) {
    if (memTimer) clearInterval(memTimer)
    memTimer = setInterval(async () => {
      if (currentDevice.value) await loadMemoryMap()
    }, pollInterval.value)
  }
})
</script>

<style scoped>
/* ===== 基础布局 ===== */
.app { display: flex; min-height: 100vh; }
.app.nav-top { flex-direction: column; }

/* ===== 侧边导航 ===== */
.sidebar {
  width: 210px; background: var(--bg-card); border-right: 1px solid var(--border);
  display: flex; flex-direction: column; position: fixed; top: 0; bottom: 0; left: 0; z-index: 10;
}
.sidebar-logo {
  display: flex; align-items: center; gap: 10px; padding: 20px;
  border-bottom: 1px solid var(--border);
}
.logo-icon { font-size: 22px; }
.logo-text { font-size: 15px; font-weight: 700; }
.sidebar-nav { flex: 1; padding: 12px 8px; display: flex; flex-direction: column; gap: 2px; }
.sidebar-footer { padding: 8px; border-top: 1px solid var(--border); }

.nav-item {
  display: flex; align-items: center; gap: 10px; width: 100%;
  padding: 11px 14px; background: transparent; border: none;
  color: var(--text-dim); cursor: pointer; font-size: 14px; border-radius: 8px;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1); text-align: left;
}
.nav-item:hover { background: var(--bg-card-hover); color: var(--text); transform: translateX(2px); }
.nav-item.active { background: rgba(61,214,140,0.12); color: var(--accent); font-weight: 600; }
.nav-icon { font-size: 16px; }
.nav-label { flex: 1; }
.nav-badge {
  font-size: 10px; background: var(--accent-blue); color: #0f1419;
  padding: 1px 7px; border-radius: 10px; font-weight: 700; min-width: 18px; text-align: center;
}
.nav-item.active .nav-badge { background: var(--accent); }

/* ===== 主内容 ===== */
.main-content { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.app.nav-left .main-content { margin-left: 210px; }

.top-header {
  display: flex; align-items: center; gap: 20px; padding: 16px 24px;
  border-bottom: 1px solid var(--border); background: var(--bg-card);
}
.title { display: flex; align-items: center; gap: 10px; }
.title h1 { font-size: 18px; font-weight: 700; }
.top-nav { display: flex; gap: 4px; flex: 1; }
.nav-item.top { width: auto; }
.ws-status, .mini-status {
  display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--text-dim);
  padding: 6px 14px; border-radius: 20px; background: var(--bg-card); border: 1px solid var(--border);
}
.mini-status { margin: 12px 24px 0; width: fit-content; }
.ws-status .dot, .mini-status .dot, .status-light .dot { width: 8px; height: 8px; border-radius: 50%; }
.ws-status.online .dot, .mini-status.online .dot { background: var(--accent); animation: pulse 2s infinite; }
.ws-status.offline .dot, .mini-status.offline .dot { background: var(--accent-red); animation: pulse 2s infinite; }
.ws-status.none .dot, .mini-status.none .dot { background: var(--text-dim); }

/* ===== 内容区 ===== */
.content-area { flex: 1; padding: 24px; overflow-y: auto; }
.page-title { font-size: 20px; font-weight: 700; margin-bottom: 16px; }
.page-desc { color: var(--text-dim); font-size: 13px; margin-bottom: 16px; }
.empty-hint {
  padding: 40px; text-align: center; color: var(--text-dim); font-size: 13px;
  background: var(--bg-card); border: 1px dashed var(--border); border-radius: 12px;
}

/* 过渡动画 */
.fade-slide-enter-active, .fade-slide-leave-active { transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1); }
.fade-slide-enter-from { opacity: 0; transform: translateY(8px); }
.fade-slide-leave-to { opacity: 0; transform: translateY(-8px); }

/* ===== 扫描 ===== */
.scan-bar { display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }
.btn-primary {
  padding: 11px 22px; background: var(--accent); color: #0f1419; border: none;
  border-radius: 8px; cursor: pointer; font-weight: 600; font-size: 14px;
  transition: all 0.2s; display: flex; align-items: center; gap: 8px;
}
.btn-primary:hover:not(:disabled) { background: #4ae89d; transform: translateY(-1px); box-shadow: 0 4px 12px rgba(61,214,140,0.3); }
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-primary.full { width: 100%; justify-content: center; }
.btn-secondary {
  padding: 11px 18px; background: var(--bg-card); color: var(--text);
  border: 1px solid var(--border); border-radius: 8px; cursor: pointer; font-size: 13px; transition: all 0.2s;
}
.btn-secondary:hover:not(:disabled) { border-color: var(--accent); }
.btn-secondary:disabled { opacity: 0.4; cursor: not-allowed; }
.input {
  padding: 11px 14px; background: var(--bg-card); border: 1px solid var(--border);
  border-radius: 8px; color: var(--text); font-size: 13px; outline: none; transition: border-color 0.2s;
}
.input:focus { border-color: var(--accent); }
.input.mono { font-family: 'SF Mono', monospace; }
.input.tiny { width: 80px; }
.input.small { width: 130px; }
.info-line { font-size: 12px; color: var(--text-dim); margin-bottom: 16px; }
.spinner {
  width: 14px; height: 14px; border: 2px solid rgba(15,20,25,0.3);
  border-top-color: #0f1419; border-radius: 50%; animation: spin 0.8s linear infinite;
}
.hint-card {
  padding: 16px 20px; background: rgba(74,158,255,0.08); border: 1px solid rgba(74,158,255,0.2);
  border-radius: 8px; font-size: 13px; color: var(--text-dim);
}

/* ===== 列表 ===== */
.list { display: flex; flex-direction: column; gap: 8px; }
.list-item {
  display: flex; align-items: center; gap: 12px; background: var(--bg-card);
  border: 1px solid var(--border); border-radius: 8px; padding: 12px 16px;
  transition: all 0.2s;
}
.list-item:hover { border-color: var(--accent); transform: translateX(2px); }
.list-item.s7 { border-left: 3px solid var(--accent-blue); }
.list-item.modbus { border-left: 3px solid var(--accent-orange); }
.list-icon { font-size: 20px; }
.list-info { flex: 1; }
.list-title { font-size: 14px; font-weight: 600; font-family: 'SF Mono', monospace; }
.list-sub { font-size: 11px; color: var(--text-dim); }
.btn-add {
  padding: 6px 14px; background: rgba(74,158,255,0.15); color: var(--accent-blue);
  border: 1px solid rgba(74,158,255,0.3); border-radius: 6px; cursor: pointer; font-size: 12px; transition: all 0.2s;
}
.btn-add:hover { background: rgba(74,158,255,0.25); }

/* ===== 设备卡片 ===== */
.cards-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 14px; }
.device-card {
  background: var(--bg-card); border: 1px solid var(--border); border-radius: 12px;
  padding: 20px; cursor: pointer; position: relative; overflow: hidden;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}
.device-card:hover { transform: translateY(-3px); box-shadow: 0 8px 24px rgba(0,0,0,0.2); }
.device-card.online { border-color: rgba(61,214,140,0.4); }
.device-card.online:hover { box-shadow: 0 8px 24px rgba(61,214,140,0.15); }
.device-card.offline { opacity: 0.6; cursor: not-allowed; }
.device-card.sample { border-style: dashed; }
.sample-tag {
  position: absolute; top: 10px; right: 10px; font-size: 10px;
  padding: 2px 8px; border-radius: 10px; background: rgba(255,159,67,0.2);
  color: var(--accent-orange); border: 1px solid rgba(255,159,67,0.3); font-weight: 600;
}
.sample-tag.small { position: static; margin-left: 8px; }
.protocol-tag {
  position: absolute; top: 10px; right: 10px; font-size: 10px;
  padding: 2px 8px; border-radius: 10px; font-weight: 700;
}
.protocol-tag.small { position: static; margin-left: 8px; }
.protocol-tag.s7 { background: rgba(74,158,255,0.2); color: var(--accent-blue); }
.protocol-tag.modbus { background: rgba(255,159,67,0.2); color: var(--accent-orange); }
.device-card.sample .protocol-tag { top: 34px; }
.card-header { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; }
.status-light {
  width: 12px; height: 12px; border-radius: 50%; background: var(--accent-red);
  box-shadow: 0 0 0 3px rgba(255,91,91,0.15); transition: all 0.3s;
}
.status-light.small { width: 10px; height: 10px; }
.status-light.on { background: var(--accent); box-shadow: 0 0 0 3px rgba(61,214,140,0.2); animation: pulse 2s infinite; }
.dev-name { font-size: 15px; font-weight: 600; flex: 1; }
.dev-status { font-size: 22px; font-weight: 700; margin-bottom: 12px; font-family: 'SF Mono', monospace; }
.text-online { color: var(--accent); }
.text-offline { color: var(--accent-red); }
.dev-meta { font-size: 12px; }
.meta-row { display: flex; justify-content: space-between; padding: 3px 0; }
.meta-row span:first-child { color: var(--text-dim); }
.meta-row span:last-child { font-family: 'SF Mono', monospace; }
.meta-row .err { color: var(--accent-red); }
.card-hint { font-size: 11px; color: var(--text-dim); margin-top: 10px; text-align: right; }

/* ===== 表单 ===== */
.form-card { max-width: 520px; background: var(--bg-card); border: 1px solid var(--border); border-radius: 12px; padding: 24px; }
.form-group { margin-bottom: 16px; }
.form-group.inline { margin-bottom: 0; display: flex; flex-direction: column; gap: 4px; }
.form-group.inline label { font-size: 11px; }
.form-group label { display: block; font-size: 13px; color: var(--text-dim); margin-bottom: 6px; }
.form-row { display: flex; gap: 12px; }
.form-row .form-group { flex: 1; }
.checkbox { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--text-dim); margin-bottom: 16px; cursor: pointer; }

/* ===== 设置 ===== */
.setting-group { margin-bottom: 20px; }
.setting-label { display: block; font-size: 13px; color: var(--text-dim); margin-bottom: 10px; }
.radio-group { display: flex; gap: 16px; }
.radio { display: flex; align-items: center; gap: 6px; font-size: 14px; cursor: pointer; }
.setting-hint { font-size: 12px; color: var(--text-dim); margin-top: 6px; }

/* ===== 控制台面板(滑出)===== */
.console-panel {
  position: fixed; top: 0; right: 0; bottom: 0; width: 620px;
  background: var(--app-bg); border-left: 1px solid var(--border);
  z-index: 100; display: flex; flex-direction: column; box-shadow: -8px 0 32px rgba(0,0,0,0.3);
}
.console-panel.with-left-nav { left: 210px; width: auto; }
.panel-header {
  display: flex; align-items: center; gap: 16px; padding: 16px 20px;
  border-bottom: 1px solid var(--border); background: var(--bg-card);
}
.btn-back {
  padding: 8px 14px; background: transparent; border: 1px solid var(--border);
  color: var(--text); border-radius: 8px; cursor: pointer; font-size: 13px; transition: all 0.2s;
}
.btn-back:hover { background: var(--bg-card-hover); }
.panel-title { display: flex; align-items: center; gap: 8px; font-size: 15px; font-weight: 600; flex: 1; }
.panel-info { font-size: 12px; color: var(--text-dim); font-family: 'SF Mono', monospace; }

.panel-tabs {
  display: flex; gap: 4px; padding: 8px 16px; background: var(--bg-card);
  border-bottom: 1px solid var(--border); overflow-x: auto;
}
.panel-tab {
  padding: 8px 14px; background: transparent; border: 1px solid transparent;
  color: var(--text-dim); border-radius: 6px; cursor: pointer; font-size: 12px;
  transition: all 0.2s; display: flex; align-items: center; gap: 6px; white-space: nowrap;
}
.panel-tab:hover { background: var(--bg-card-hover); color: var(--text); }
.panel-tab.active { background: rgba(61,214,140,0.12); color: var(--accent); border-color: rgba(61,214,140,0.3); }

.panel-body { flex: 1; overflow-y: auto; padding: 20px; }

/* ===== 操作区通用 ===== */
.op-section { margin-bottom: 24px; padding-bottom: 20px; border-bottom: 1px solid var(--border); }
.op-section:last-child { border-bottom: none; }
.op-section h3 {
  font-size: 14px; font-weight: 600; margin-bottom: 14px;
  display: flex; align-items: center; gap: 12px;
}
.op-form { display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 12px; align-items: flex-end; }
.op-actions { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }

.op-btn {
  padding: 8px 16px; background: var(--bg-card); border: 1px solid var(--border);
  color: var(--text); border-radius: 6px; cursor: pointer; font-size: 12px; transition: all 0.2s;
}
.op-btn:hover { border-color: var(--accent); background: rgba(61,214,140,0.08); transform: translateY(-1px); }
.op-btn:active { transform: translateY(0); }
.op-btn.write:hover { border-color: var(--accent-orange); background: rgba(255,159,67,0.08); }
.op-btn.primary { background: var(--accent); color: #0f1419; border: none; }
.op-btn.primary:hover { background: #4ae89d; }
.op-btn.ghost { background: transparent; }
.op-btn.ghost.on { background: rgba(61,214,140,0.15); border-color: var(--accent); color: var(--accent); }
.op-btn.tiny { padding: 4px 10px; font-size: 11px; }

.op-result {
  font-size: 13px; padding: 10px 14px; background: var(--bg-card); border-radius: 6px;
  border-left: 3px solid var(--accent-blue);
}
.result-label { color: var(--text-dim); }
.result-value.ok { color: var(--accent); font-family: 'SF Mono', monospace; font-weight: 600; }
.result-value.err { color: var(--accent-red); }
.result-meta { color: var(--text-dim); font-size: 11px; }

/* ===== 快捷操作 ===== */
.quick-grid {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(120px, 1fr)); gap: 10px;
}
.quick-btn {
  display: flex; flex-direction: column; align-items: center; gap: 4px;
  padding: 14px 10px; background: var(--bg-card); border: 1px solid var(--border);
  border-radius: 10px; cursor: pointer; transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
}
.quick-btn:hover { transform: translateY(-3px); border-color: var(--accent); box-shadow: 0 6px 16px rgba(61,214,140,0.15); }
.qb-icon { font-size: 22px; }
.qb-label { font-size: 13px; font-weight: 600; }
.qb-addr { font-size: 10px; color: var(--text-dim); font-family: 'SF Mono', monospace; }

/* ===== 触发器 ===== */
.trigger-grid {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(130px, 1fr)); gap: 10px;
}
.trigger-btn {
  display: flex; align-items: center; justify-content: center; gap: 8px;
  padding: 14px; background: var(--bg-card); border: 1px solid var(--border);
  border-radius: 10px; cursor: pointer; font-size: 13px; font-weight: 600;
  transition: all 0.2s;
}
.trigger-btn:hover { transform: translateY(-2px); }
.trigger-btn.start { color: var(--accent); border-color: rgba(61,214,140,0.3); }
.trigger-btn.start:hover { background: rgba(61,214,140,0.12); }
.trigger-btn.stop { color: var(--accent-red); border-color: rgba(255,91,91,0.3); }
.trigger-btn.stop:hover { background: rgba(255,91,91,0.1); }
.trigger-btn.reset { color: var(--accent-blue); border-color: rgba(74,158,255,0.3); }
.trigger-btn.reset:hover { background: rgba(74,158,255,0.1); }
.trigger-btn.clear { color: var(--accent-orange); border-color: rgba(255,159,67,0.3); }
.trigger-btn.clear:hover { background: rgba(255,159,67,0.1); }
.tg-icon { font-size: 18px; }

/* ===== 仪表 ===== */
.gauge-grid {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 10px;
}
.gauge-card {
  padding: 14px; background: var(--bg-card); border: 1px solid var(--border);
  border-radius: 10px; transition: all 0.2s;
}
.gauge-card:hover { border-color: var(--accent); }
.gauge-label { font-size: 12px; color: var(--text-dim); margin-bottom: 6px; }
.gauge-value { font-size: 22px; font-weight: 700; color: var(--accent); font-family: 'SF Mono', monospace; }
.gauge-addr { font-size: 10px; color: var(--text-dim); margin-top: 4px; font-family: 'SF Mono', monospace; }

/* ===== 批量 ===== */
.batch-list { display: flex; flex-direction: column; gap: 6px; }
.batch-row { display: flex; gap: 8px; align-items: center; }
.batch-val { flex: 1; font-size: 12px; font-family: 'SF Mono', monospace; }
.batch-val.ok { color: var(--accent); }
.batch-val.err { color: var(--accent-red); }

/* ===== 位操作 ===== */
.bit-visual {
  display: grid; grid-template-columns: repeat(8, 1fr); gap: 6px; margin-bottom: 12px;
}
.bit-cell {
  display: flex; flex-direction: column; align-items: center; gap: 4px;
  padding: 10px 4px; background: var(--bg-card); border: 1px solid var(--border);
  border-radius: 6px; cursor: pointer; transition: all 0.2s;
}
.bit-cell:hover { border-color: var(--accent); transform: scale(1.05); }
.bit-cell.on { background: rgba(61,214,140,0.2); border-color: var(--accent); }
.bit-num { font-size: 10px; color: var(--text-dim); }
.bit-val { font-size: 16px; font-weight: 700; font-family: 'SF Mono', monospace; }
.bit-cell.on .bit-val { color: var(--accent); }

/* ===== 内存地图 ===== */
.memory-view { margin-top: 12px; }
.mem-toolbar { display: flex; gap: 16px; margin-bottom: 8px; padding: 0 4px; }
.mem-info { font-size: 11px; color: var(--text-dim); font-family: 'SF Mono', monospace; }
.mem-grid {
  background: var(--bg-card); border: 1px solid var(--border); border-radius: 6px;
  padding: 8px; font-family: 'SF Mono', monospace; font-size: 12px; overflow-x: auto;
}
.mem-row { display: flex; gap: 2px; padding: 2px 0; align-items: center; }
.mem-row.mem-head { color: var(--text-dim); border-bottom: 1px solid var(--border); padding-bottom: 4px; margin-bottom: 4px; }
.mem-offset { width: 70px; color: var(--accent-blue); flex-shrink: 0; }
.mem-cell {
  width: 24px; text-align: center; padding: 2px 0; border-radius: 2px; color: var(--text-dim);
}
.mem-cell.head { color: var(--text-dim); font-weight: 600; }
.mem-cell.nonzero { color: var(--accent); background: rgba(61,214,140,0.06); }
.mem-ascii { width: 130px; margin-left: 8px; color: var(--text-dim); padding-left: 8px; border-left: 1px solid var(--border); }

/* ===== 日志 ===== */
.log-box {
  background: var(--bg-card); border: 1px solid var(--border); border-radius: 8px;
  padding: 10px; max-height: 480px; overflow-y: auto; font-family: 'SF Mono', monospace; font-size: 12px;
}
.log-line { display: flex; gap: 10px; padding: 3px 0; animation: logIn 0.2s ease; }
.log-line.info { color: var(--accent-blue); }
.log-line.success { color: var(--accent); }
.log-line.error { color: var(--accent-red); }
.log-time { color: var(--text-dim); min-width: 56px; }
.log-msg { flex: 1; }
.log-empty { color: var(--text-dim); font-size: 12px; text-align: center; padding: 20px; }

/* 滑出动画 */
.slide-right-enter-active, .slide-right-leave-active { transition: transform 0.35s cubic-bezier(0.4, 0, 0.2, 1), opacity 0.3s; }
.slide-right-enter-from { transform: translateX(100%); opacity: 0; }
.slide-right-leave-to { transform: translateX(100%); opacity: 0; }

@keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.5; } }
@keyframes spin { to { transform: rotate(360deg); } }
@keyframes logIn { from { opacity: 0; transform: translateX(-4px); } to { opacity: 1; transform: translateX(0); } }
</style>
