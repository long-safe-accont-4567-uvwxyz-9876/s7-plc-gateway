<template>
  <div class="app" :class="`nav-${navPosition}`">
    <!-- ===== 侧边导航(左侧模式)===== -->
    <aside v-if="navPosition === 'left'" class="sidebar">
      <div class="sidebar-logo">
        <div class="logo-mark">
          <span class="logo-glyph">⚡</span>
          <span class="logo-pulse"></span>
        </div>
        <div class="logo-text">
          <div class="logo-title">PLC 控制室</div>
          <div class="logo-sub">S7 · MODBUS GATEWAY</div>
        </div>
      </div>

      <div class="sidebar-section-label">监控</div>
      <nav class="sidebar-nav">
        <button v-for="tab in tabs" :key="tab.id"
                class="nav-item" :class="{ active: activeTab === tab.id }"
                @click="goTab(tab.id)">
          <span class="nav-icon">{{ tab.icon }}</span>
          <span class="nav-label">{{ tab.label }}</span>
          <span class="nav-badge" v-if="tab.badge">{{ tab.badge }}</span>
          <span class="nav-indicator"></span>
        </button>
      </nav>

      <div class="sidebar-footer">
        <div class="sidebar-section-label">系统</div>
        <button class="nav-item" :class="{ active: activeTab === 'settings' }" @click="goTab('settings')">
          <span class="nav-icon">⚙</span>
          <span class="nav-label">设置</span>
          <span class="nav-indicator"></span>
        </button>
        <div class="sidebar-meta">
          <div class="meta-line"><span>BUILD</span><span>{{ buildVersion }}</span></div>
          <div class="meta-line"><span>SYS</span><span :class="plcStatusClass">● {{ plcStatusText }}</span></div>
        </div>
      </div>
    </aside>

    <!-- ===== 主内容区 ===== -->
    <main class="main-content">
      <!-- 顶部导航(顶部模式) -->
      <header v-if="navPosition === 'top'" class="top-header">
        <div class="title">
          <span class="logo-glyph">⚡</span>
          <h1>PLC 控制室</h1>
          <span class="title-sub">S7 · MODBUS GATEWAY</span>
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
            <span class="nav-icon">⚙</span>
          </button>
        </nav>
        <div class="ws-status" :class="plcStatusClass">
          <span class="dot"></span>{{ plcStatusText }}
        </div>
      </header>

      <!-- 左侧模式的小状态栏 -->
      <div v-if="navPosition === 'left'" class="mini-status" :class="plcStatusClass">
        <span class="status-led"></span>
        <span class="status-text">{{ plcStatusText }}</span>
        <span class="status-time">{{ clock }}</span>
      </div>

      <!-- ===== 内容区(带过渡动画) ===== -->
      <div class="content-area">
        <transition name="fade-slide" mode="out-in">
          <!-- Tab: 设备扫描 -->
          <section v-if="activeTab === 'scan'" key="scan" class="tab-content">
            <div class="page-head">
              <h2 class="page-title"><span class="title-num">01</span>设备扫描</h2>
              <p class="page-desc">并发探测 S7 (102) 与 Modbus (502) 设备</p>
            </div>
            <div class="scan-bar">
              <button class="btn-primary" :disabled="scanning" @click="doScan">
                <span v-if="scanning" class="spinner"></span>
                {{ scanning ? '扫描中…' : '扫描全部网络' }}
              </button>
              <input v-model="manualCidr" placeholder="192.168.2.0/24" class="input mono" />
              <button class="btn-secondary" :disabled="scanning || !manualCidr" @click="doScanManual">扫描此网段</button>
            </div>
            <div class="info-line mono" v-if="lastScan">
              <span>RANGE: {{ lastScan.scan_ranges?.join(', ') }}</span>
              <span class="sep">·</span>
              <span>{{ lastScan.duration_sec }}s</span>
              <span class="sep">·</span>
              <span class="hi">FOUND {{ lastScan.found_count }}</span>
            </div>

            <div class="hint-card" v-if="!lastScan && !scanning">
              <span class="hint-glyph">▸</span>
              <span>点击「扫描全部网络」自动发现 S7(102) 与 Modbus(502) 设备</span>
            </div>

            <div v-if="lastScan?.devices.length" class="list">
              <div v-for="dev in lastScan.devices" :key="dev.ip + dev.port" class="list-item" :class="dev.protocol">
                <div class="list-icon" :class="dev.protocol">{{ dev.protocol === 's7' ? 'S7' : 'MB' }}</div>
                <div class="list-info">
                  <div class="list-title mono">{{ dev.ip }}<span class="dim">:{{ dev.port }}</span></div>
                  <div class="list-sub">{{ dev.protocol.toUpperCase() }} <span v-if="dev.error"> · {{ dev.error }}</span></div>
                </div>
                <button class="btn-add" @click="addDevice(dev)">+ 加入</button>
              </div>
            </div>
          </section>

          <!-- Tab: 连接状态 -->
          <section v-else-if="activeTab === 'status'" key="status" class="tab-content">
            <div class="page-head">
              <h2 class="page-title"><span class="title-num">02</span>连接状态</h2>
              <p class="page-desc">点击任意卡片进入控制台</p>
            </div>
            <div class="cards-grid" v-if="devices.length">
              <div v-for="dev in devices" :key="dev.id"
                   class="device-card" :class="{ online: dev.connected, offline: !dev.connected, sample: dev.is_sample }"
                   @click="enterConsole(dev)">
                <div class="card-grid-bg"></div>
                <div class="sample-tag" v-if="dev.is_sample">SAMPLE</div>
                <div class="protocol-tag" :class="dev.protocol">{{ dev.protocol === 's7' ? 'S7' : 'MODBUS' }}</div>
                <div class="card-top">
                  <div class="led-indicator" :class="{ on: dev.connected }">
                    <span class="led-core"></span>
                    <span class="led-ring"></span>
                  </div>
                  <div class="dev-name">{{ dev.name }}</div>
                </div>
                <div class="dev-status" :class="dev.connected ? 'text-online' : 'text-offline'">
                  {{ dev.connected ? 'ONLINE' : 'OFFLINE' }}
                </div>
                <div class="dev-meta mono">
                  <div class="meta-row"><span class="k">ADDR</span><span class="v">{{ dev.ip }}:{{ dev.port }}</span></div>
                  <div class="meta-row" v-if="dev.protocol === 's7'"><span class="k">RACK/SLT</span><span class="v">{{ dev.rack }}/{{ dev.slot }}</span></div>
                  <div class="meta-row" v-if="dev.last_error && !dev.connected"><span class="k">ERR</span><span class="v err">{{ dev.last_error }}</span></div>
                </div>
                <div class="card-hint">▶ ENTER CONSOLE</div>
              </div>
            </div>
            <div v-else class="empty-hint">尚未添加设备,请前往「设备扫描」或「手动添加」</div>
          </section>

          <!-- Tab: 手动添加 -->
          <section v-else-if="activeTab === 'add'" key="add" class="tab-content">
            <div class="page-head">
              <h2 class="page-title"><span class="title-num">03</span>手动添加 PLC</h2>
              <p class="page-desc">填写设备参数后加入监控列表</p>
            </div>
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
                <div class="form-group"><label>端口</label><input v-model.number="addForm.port" type="number" class="input mono" /></div>
              </div>
              <div class="form-row" v-if="addForm.protocol === 's7'">
                <div class="form-group"><label>Rack</label><input v-model.number="addForm.rack" type="number" class="input mono" /></div>
                <div class="form-group"><label>Slot</label><input v-model.number="addForm.slot" type="number" class="input mono" /></div>
              </div>
              <label class="checkbox">
                <input type="checkbox" v-model="addForm.is_sample" />
                <span>设为示例设备(模拟连接,可立即操作)</span>
              </label>
              <button class="btn-primary full" @click="addManualDevice">+ 添加设备</button>
            </div>
          </section>

          <!-- Tab: 控制台(PLC 列表) -->
          <section v-else-if="activeTab === 'console'" key="console" class="tab-content">
            <div class="page-head">
              <h2 class="page-title"><span class="title-num">04</span>控制台</h2>
              <p class="page-desc">选择一台 PLC 查看具体操作</p>
            </div>
            <div class="cards-grid" v-if="devices.length">
              <div v-for="dev in devices" :key="dev.id"
                   class="device-card console-entry" :class="{ online: dev.connected, offline: !dev.connected, sample: dev.is_sample }"
                   @click="enterConsole(dev)">
                <div class="card-grid-bg"></div>
                <div class="sample-tag" v-if="dev.is_sample">SAMPLE</div>
                <div class="protocol-tag" :class="dev.protocol">{{ dev.protocol === 's7' ? 'S7' : 'MODBUS' }}</div>
                <div class="card-top">
                  <div class="led-indicator" :class="{ on: dev.connected }">
                    <span class="led-core"></span>
                    <span class="led-ring"></span>
                  </div>
                  <div class="dev-name">{{ dev.name }}</div>
                </div>
                <div class="dev-status" :class="dev.connected ? 'text-online' : 'text-offline'">
                  {{ dev.connected ? 'READY' : 'OFFLINE' }}
                </div>
                <div class="card-hint">{{ dev.connected ? '▶ ENTER' : '— OFFLINE' }}</div>
              </div>
            </div>
            <div v-else class="empty-hint">尚未添加设备</div>
          </section>

          <!-- Tab: 设置 -->
          <section v-else-if="activeTab === 'settings'" key="settings" class="tab-content">
            <div class="page-head">
              <h2 class="page-title"><span class="title-num">05</span>设置</h2>
              <p class="page-desc">偏好保存在浏览器本地</p>
            </div>
            <div class="form-card">
              <div class="setting-group">
                <label class="setting-label">导航栏位置</label>
                <div class="radio-group">
                  <label class="radio">
                    <input type="radio" v-model="navPosition" value="left" />
                    <span class="radio-mark"></span>左侧
                  </label>
                  <label class="radio">
                    <input type="radio" v-model="navPosition" value="top" />
                    <span class="radio-mark"></span>顶部
                  </label>
                </div>
                <div class="setting-hint">切换后立即生效</div>
              </div>
              <div class="setting-group">
                <label class="setting-label">轮询周期(自动刷新)</label>
                <div class="radio-group">
                  <label class="radio"><input type="radio" v-model="pollInterval" :value="500" /><span class="radio-mark"></span>0.5s</label>
                  <label class="radio"><input type="radio" v-model="pollInterval" :value="1000" /><span class="radio-mark"></span>1s</label>
                  <label class="radio"><input type="radio" v-model="pollInterval" :value="2000" /><span class="radio-mark"></span>2s</label>
                </div>
                <div class="setting-hint">影响控制台内自动刷新间隔</div>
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
            <div class="led-indicator small" :class="{ on: currentDevice.connected }">
              <span class="led-core"></span>
            </div>
            <span class="panel-name">{{ currentDevice.name }}</span>
            <span class="protocol-tag small" :class="currentDevice.protocol">{{ currentDevice.protocol === 's7' ? 'S7' : 'MODBUS' }}</span>
            <span class="sample-tag small" v-if="currentDevice.is_sample">SAMPLE</span>
          </div>
          <div class="panel-info mono">{{ currentDevice.ip }}<span class="dim">:{{ currentDevice.port }}</span></div>
        </div>

        <!-- 面板内的 Tab 切换 -->
        <div class="panel-tabs">
          <button v-for="t in panelTabs" :key="t.id"
                  class="panel-tab" :class="{ active: panelTab === t.id }"
                  @click="panelTab = t.id">
            <span class="tab-glyph">{{ t.icon }}</span>
            <span class="tab-label">{{ t.label }}</span>
          </button>
        </div>

        <div class="panel-body">
          <transition name="fade-slide" mode="out-in">
            <!-- ===== 快捷操作 ===== -->
            <div v-if="panelTab === 'quick'" key="quick" class="op-tab">
              <div class="op-section">
                <div class="section-head">
                  <h3>一键读取</h3>
                  <span class="section-hint mono">QUICK READ · DB1</span>
                </div>
                <div class="quick-grid">
                  <button v-for="q in quickReads" :key="q.addr"
                          class="quick-btn" @click="quickRead(q.addr, q.type)">
                    <span class="qb-icon">{{ q.icon }}</span>
                    <span class="qb-label">{{ q.label }}</span>
                    <span class="qb-addr mono">@{{ q.addr }}</span>
                  </button>
                </div>
              </div>

              <div class="op-section">
                <div class="section-head">
                  <h3>控制命令</h3>
                  <span class="section-hint mono">TRIGGER</span>
                </div>
                <div class="trigger-grid">
                  <button class="trigger-btn start" @click="triggerCommand(8, 1, '启动')">
                    <span class="tg-glyph">▶</span><span>启动</span>
                  </button>
                  <button class="trigger-btn stop" @click="triggerCommand(8, 0, '停止')">
                    <span class="tg-glyph">■</span><span>停止</span>
                  </button>
                  <button class="trigger-btn reset" @click="triggerCommand(18, 0, '复位故障')">
                    <span class="tg-glyph">↻</span><span>复位</span>
                  </button>
                  <button class="trigger-btn clear" @click="triggerCommand(14, 0, '清零产量')">
                    <span class="tg-glyph">∅</span><span>清零</span>
                  </button>
                </div>
              </div>

              <div class="op-section">
                <div class="section-head">
                  <h3>实时仪表</h3>
                  <span class="section-hint mono">{{ quickValues.size }} CHANNELS</span>
                </div>
                <div class="gauge-grid" v-if="quickValues.size">
                  <div class="gauge-card" v-for="[k, v] in quickValues" :key="k">
                    <div class="gauge-head">
                      <span class="gauge-label">{{ k }}</span>
                      <span class="gauge-addr mono">@{{ v.address }}</span>
                    </div>
                    <div class="gauge-value mono">{{ formatVal(v.value) }}</div>
                    <!-- sparkline 趋势线 -->
                    <svg class="sparkline" viewBox="0 0 100 24" preserveAspectRatio="none" v-if="v.history && v.history.length > 1">
                      <polyline :points="sparklinePoints(v.history)" fill="none" :stroke="sparkColor(v.type)" stroke-width="1.2" />
                      <line x1="0" y1="22" x2="100" y2="22" stroke="rgba(255,255,255,0.05)" stroke-width="0.5" />
                    </svg>
                    <div class="gauge-meta mono">
                      <span>{{ v.data_type }}</span>
                      <span :class="v.delta > 0 ? 'up' : (v.delta < 0 ? 'down' : '')">
                        {{ v.delta > 0 ? '▲' : (v.delta < 0 ? '▼' : '—') }} {{ Math.abs(v.delta || 0).toFixed(2) }}
                      </span>
                    </div>
                  </div>
                </div>
                <div v-else class="log-empty">点击上方按钮读取数据</div>
              </div>
            </div>

            <!-- ===== 单点读写 ===== -->
            <div v-else-if="panelTab === 'single'" key="single" class="op-tab">
              <div class="op-section">
                <div class="section-head">
                  <h3>单点读写</h3>
                  <span class="section-hint mono">SINGLE POINT</span>
                </div>
                <div class="op-form">
                  <div class="form-group inline">
                    <label>地址</label>
                    <input v-model.number="opForm.address" type="number" placeholder="0" class="input tiny mono" />
                  </div>
                  <div class="form-group inline">
                    <label>类型</label>
                    <select v-model="opForm.data_type" class="input small mono">
                      <option v-for="t in dataTypes" :key="t" :value="t">{{ t }}</option>
                    </select>
                  </div>
                  <div class="form-group inline">
                    <label>写入值</label>
                    <input v-model="opForm.value" placeholder="可选" class="input small mono" />
                  </div>
                </div>
                <div class="op-actions">
                  <button class="op-btn" @click="doRead">▶ 读取</button>
                  <button class="op-btn write" @click="doWrite">✎ 写入</button>
                  <button class="op-btn ghost" @click="autoRefresh = !autoRefresh" :class="{ on: autoRefresh }">
                    {{ autoRefresh ? '⏸ 停止' : '◎ 自动' }}
                  </button>
                </div>
                <div class="op-result" v-if="opResult" :class="opResult.ok ? 'ok' : 'err'">
                  <span class="result-tag">{{ opResult.ok ? 'OK' : 'ERR' }}</span>
                  <span class="result-value mono">
                    {{ opResult.ok ? JSON.stringify(opResult.value) : opResult.error }}
                  </span>
                  <span class="result-meta mono" v-if="opResult.ok">{{ opResult.data_type }} @{{ opResult.address }}</span>
                </div>
              </div>
            </div>

            <!-- ===== 批量操作 ===== -->
            <div v-else-if="panelTab === 'batch'" key="batch" class="op-tab">
              <div class="op-section">
                <div class="section-head">
                  <h3>批量读取</h3>
                  <span class="section-hint mono">BATCH READ</span>
                </div>
                <div class="batch-list">
                  <div v-for="(item, i) in batchReadItems" :key="'r'+i" class="batch-row">
                    <span class="row-num mono">{{ String(i+1).padStart(2,'0') }}</span>
                    <input v-model.number="item.address" type="number" placeholder="地址" class="input tiny mono" />
                    <select v-model="item.data_type" class="input small mono">
                      <option v-for="t in dataTypes" :key="t" :value="t">{{ t }}</option>
                    </select>
                    <span class="batch-val mono" :class="item.result?.ok ? 'ok' : (item.result ? 'err' : '')">
                      {{ item.result ? (item.result.ok ? JSON.stringify(item.result.value) : item.result.error) : '— —' }}
                    </span>
                    <button class="op-btn tiny" @click="batchReadItems.splice(i,1)">✕</button>
                  </div>
                  <div class="op-actions">
                    <button class="op-btn tiny" @click="batchReadItems.push({address:0,data_type:'uint16',result:null})">+ 添加</button>
                    <button class="op-btn primary tiny" @click="doBatchRead">▶ 批量读取</button>
                  </div>
                </div>
              </div>

              <div class="op-section">
                <div class="section-head">
                  <h3>批量写入</h3>
                  <span class="section-hint mono">BATCH WRITE</span>
                </div>
                <div class="batch-list">
                  <div v-for="(item, i) in batchWriteItems" :key="'w'+i" class="batch-row">
                    <span class="row-num mono">{{ String(i+1).padStart(2,'0') }}</span>
                    <input v-model.number="item.address" type="number" placeholder="地址" class="input tiny mono" />
                    <select v-model="item.data_type" class="input small mono">
                      <option v-for="t in dataTypes" :key="t" :value="t">{{ t }}</option>
                    </select>
                    <input v-model="item.value" placeholder="值" class="input small mono" />
                    <span class="batch-val mono" :class="item.result?.ok ? 'ok' : (item.result ? 'err' : '')">
                      {{ item.result ? (item.result.ok ? 'OK' : item.result.error) : '— —' }}
                    </span>
                    <button class="op-btn tiny" @click="batchWriteItems.splice(i,1)">✕</button>
                  </div>
                  <div class="op-actions">
                    <button class="op-btn tiny" @click="batchWriteItems.push({address:0,data_type:'uint16',value:0,result:null})">+ 添加</button>
                    <button class="op-btn primary tiny" @click="doBatchWrite">▶ 批量写入</button>
                  </div>
                </div>
              </div>
            </div>

            <!-- ===== 位操作 ===== -->
            <div v-else-if="panelTab === 'bit'" key="bit" class="op-tab">
              <div class="op-section">
                <div class="section-head">
                  <h3>位操作</h3>
                  <span class="section-hint mono">BIT-LEVEL</span>
                </div>
                <div class="op-form">
                  <div class="form-group inline">
                    <label>字节地址</label>
                    <input v-model.number="bitForm.address" type="number" placeholder="0" class="input tiny mono" />
                  </div>
                  <div class="form-group inline">
                    <label>位号(0-7)</label>
                    <input v-model.number="bitForm.bit" type="number" min="0" max="7" class="input tiny mono" />
                  </div>
                </div>
                <div class="op-actions">
                  <button class="op-btn" @click="doBitRead">◉ 读位</button>
                  <button class="op-btn write" @click="doBitWrite(true)">✓ 置 1</button>
                  <button class="op-btn write" @click="doBitWrite(false)">✗ 置 0</button>
                  <button class="op-btn ghost" @click="doBitToggle">↔ 翻转</button>
                </div>
                <div class="op-result" v-if="bitResult" :class="bitResult.ok ? 'ok' : 'err'">
                  <span class="result-tag">{{ bitResult.ok ? 'OK' : 'ERR' }}</span>
                  <span class="result-value mono">
                    {{ bitResult.ok ? (bitResult.value ? 'TRUE (1)' : 'FALSE (0)') : bitResult.error }}
                  </span>
                </div>
              </div>

              <div class="op-section">
                <div class="section-head">
                  <h3>LED 字节可视化</h3>
                  <span class="section-hint mono">BYTE @{{ bitForm.address }}</span>
                </div>
                <div class="led-byte">
                  <button v-for="b in 8" :key="b"
                          class="led-cell"
                          :class="{ on: bitCells[8-b] }"
                          @click="toggleBitVisual(8-b)">
                    <span class="led-bulb"></span>
                    <span class="led-num mono">{{ 8-b }}</span>
                    <span class="led-state mono">{{ bitCells[8-b] ? 1 : 0 }}</span>
                  </button>
                </div>
                <div class="led-info mono">
                  <span>HEX: <strong>{{ byteHex }}</strong></span>
                  <span>DEC: <strong>{{ byteDec }}</strong></span>
                  <button class="op-btn tiny" @click="refreshBitVisual">↻ 刷新</button>
                </div>
              </div>
            </div>

            <!-- ===== 内存地图 ===== -->
            <div v-else-if="panelTab === 'memory'" key="memory" class="op-tab">
              <div class="op-section">
                <div class="section-head">
                  <h3>内存地图</h3>
                  <span class="section-hint mono">MEMORY MAP</span>
                </div>
                <div class="op-form">
                  <div class="form-group inline">
                    <label>起始地址</label>
                    <input v-model.number="memForm.start" type="number" class="input tiny mono" />
                  </div>
                  <div class="form-group inline">
                    <label>长度</label>
                    <select v-model="memForm.length" class="input small mono">
                      <option :value="32">32 B</option>
                      <option :value="64">64 B</option>
                      <option :value="128">128 B</option>
                      <option :value="256">256 B</option>
                    </select>
                  </div>
                  <button class="op-btn primary" @click="loadMemoryMap">↻ 加载</button>
                  <button class="op-btn ghost" @click="memAutoRefresh = !memAutoRefresh" :class="{ on: memAutoRefresh }">
                    {{ memAutoRefresh ? '⏸ 停止' : '◎ 自动' }}
                  </button>
                </div>

                <div class="memory-view" v-if="memoryMap">
                  <div class="mem-toolbar mono">
                    <span>0x{{ memoryMap.start.toString(16).toUpperCase().padStart(4,'0') }} — 0x{{ (memoryMap.start + memoryMap.length - 1).toString(16).toUpperCase().padStart(4,'0') }}</span>
                    <span class="dim">{{ memoryMap.length }} BYTES</span>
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
                            :class="{ nonzero: b !== 0, hot: b > 127 }"
                            :title="`0x${row.offset + i}: ${b}`">{{ b.toString(16).toUpperCase().padStart(2,'0') }}</span>
                      <span class="mem-ascii">{{ row.ascii }}</span>
                    </div>
                  </div>
                  <div class="mem-legend mono">
                    <span><span class="legend-box dim"></span>00 零</span>
                    <span><span class="legend-box nonzero"></span>非零</span>
                    <span><span class="legend-box hot"></span>≥128</span>
                  </div>
                </div>
                <div v-else class="log-empty">点击「加载」查看 PLC 内存</div>
              </div>
            </div>

            <!-- ===== 操作日志 ===== -->
            <div v-else-if="panelTab === 'log'" key="log" class="op-tab">
              <div class="op-section">
                <div class="section-head">
                  <h3>操作日志</h3>
                  <button class="op-btn tiny" @click="logList = []" v-if="logList.length">清空</button>
                </div>
                <div class="log-box" v-if="logList.length">
                  <div v-for="(log, i) in logList" :key="i" class="log-line" :class="log.type">
                    <span class="log-time mono">{{ log.time }}</span>
                    <span class="log-tag">{{ logTag(log.type) }}</span>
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

const buildVersion = 'v0.3.0'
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
const clock = ref('')
const quickValues = reactive(new Map())
const bitCells = reactive([0,0,0,0,0,0,0,0])
const dataTypes = ['bool', 'uint16', 'int16', 'uint32', 'float32', 'string', 'hex']

const opForm = reactive({ address: 0, data_type: 'uint16', value: '' })
const bitForm = reactive({ address: 0, bit: 0 })
const memForm = reactive({ start: 0, length: 64 })
const batchReadItems = ref([{ address: 0, data_type: 'uint16', result: null }])
const batchWriteItems = ref([{ address: 0, data_type: 'uint16', value: 0, result: null }])
const addForm = reactive({ name: '', ip: '', port: 102, rack: 0, slot: 1, protocol: 's7', is_sample: false })

const quickReads = [
  { addr: 0,  type: 'float32', label: '温度',     icon: '🌡' },
  { addr: 4,  type: 'float32', label: '压力',     icon: '💨' },
  { addr: 8,  type: 'uint16',  label: '运行状态', icon: '⚙' },
  { addr: 10, type: 'float32', label: '设定速度', icon: '⤢' },
  { addr: 14, type: 'uint32',  label: '产量计数', icon: '📦' },
  { addr: 18, type: 'uint16',  label: '故障代码', icon: '⚠' },
]

watch(navPosition, (v) => localStorage.setItem('navPosition', v))
watch(pollInterval, (v) => localStorage.setItem('pollInterval', String(v)))

const tabs = computed(() => [
  { id: 'scan', icon: '◉', label: '设备扫描', badge: '' },
  { id: 'status', icon: '▣', label: '连接状态', badge: devices.value.length || '' },
  { id: 'console', icon: '▣', label: '控制台', badge: '' },
  { id: 'add', icon: '+', label: '手动添加', badge: '' },
])

const panelTabs = [
  { id: 'quick', icon: '◉', label: '快捷' },
  { id: 'single', icon: '⌖', label: '单点' },
  { id: 'batch', icon: '≣', label: '批量' },
  { id: 'bit', icon: '⬢', label: '位操作' },
  { id: 'memory', icon: '▦', label: '内存' },
  { id: 'log', icon: '☰', label: '日志' },
]

const onlineCount = computed(() => devices.value.filter(d => d.connected).length)
const plcStatusClass = computed(() => onlineCount.value > 0 ? 'online' : (devices.value.length > 0 ? 'offline' : 'none'))
const plcStatusText = computed(() => onlineCount.value > 0 ? `${onlineCount.value} ONLINE` : (devices.value.length > 0 ? 'ALL OFFLINE' : 'NO DEVICE'))

const byteHex = computed(() => {
  let v = 0
  for (let i = 0; i < 8; i++) v |= (bitCells[i] ? 1 : 0) << i
  return '0x' + v.toString(16).toUpperCase().padStart(2, '0')
})
const byteDec = computed(() => parseInt(byteHex.value))

const memRows = computed(() => {
  if (!memoryMap.value) return []
  const hex = memoryMap.value.hex
  const bytes = []
  for (let i = 0; i < hex.length; i += 2) bytes.push(parseInt(hex.substr(i, 2), 16))
  const rows = []
  for (let i = 0; i < bytes.length; i += 16) {
    const slice = bytes.slice(i, i + 16)
    rows.push({
      offset: memoryMap.value.start + i,
      bytes: slice.concat(Array(16).fill(0)).slice(0, 16),
      ascii: slice.map(b => (b >= 32 && b < 127) ? String.fromCharCode(b) : '·').join('')
    })
  }
  return rows
})

let closeWs = null, refreshTimer = null, memTimer = null, clockTimer = null

onMounted(() => {
  refreshStatus()
  closeWs = connectWs()
  clockTimer = setInterval(updateClock, 1000)
  updateClock()
})
onUnmounted(() => {
  if (closeWs) closeWs()
  if (refreshTimer) clearInterval(refreshTimer)
  if (memTimer) clearInterval(memTimer)
  if (clockTimer) clearInterval(clockTimer)
})

function updateClock() {
  const d = new Date()
  const pad = n => String(n).padStart(2, '0')
  clock.value = `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
}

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
  const pad = s => String(s).padStart(2, '0')
  logList.value.unshift({ type, msg, time: `${pad(n.getHours())}:${pad(n.getMinutes())}:${pad(n.getSeconds())}` })
  if (logList.value.length > 100) logList.value.pop()
}

function logTag(type) {
  return { info: 'INF', success: 'OK ', error: 'ERR' }[type] || '   '
}

function formatVal(v) {
  if (typeof v === 'number') return Number.isInteger(v) ? v : v.toFixed(3)
  return v
}

function sparklinePoints(history) {
  if (!history || history.length < 2) return ''
  const min = Math.min(...history)
  const max = Math.max(...history)
  const range = max - min || 1
  const step = 100 / (history.length - 1)
  return history.map((v, i) => {
    const x = i * step
    const y = 22 - ((v - min) / range) * 18
    return `${x.toFixed(1)},${y.toFixed(1)}`
  }).join(' ')
}

function sparkColor(type) {
  return { 'float32': '#4a9eff', 'uint16': '#3dd68c', 'uint32': '#ffb454' }[type] || '#7a8599'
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
      const item = quickReads.find(q => q.addr === addr)
      const label = item ? item.label : `@${addr}`
      const prev = quickValues.get(label)
      const history = prev?.history ? [...prev.history, d.value].slice(-20) : [d.value]
      const delta = prev ? (typeof d.value === 'number' ? d.value - prev.value : 0) : 0
      quickValues.set(label, {
        value: d.value, address: addr, data_type: type,
        history, delta, type
      })
      addLog('success', `${label} = ${JSON.stringify(d.value)}`)
    } else addLog('error', `读取失败: ${d.error}`)
  } catch (e) { addLog('error', e.message) }
}

async function triggerCommand(addr, val, name) {
  if (!currentDevice.value) return
  addLog('info', `触发命令: ${name} (@${addr} = ${val})`)
  try {
    const dtype = addr === 14 ? 'uint32' : 'uint16'
    const r = await fetch(`/api/plc/${currentDevice.value.id}/write`, { method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ address: addr, value: val, data_type: dtype }) })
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
  if (bitResult.value?.ok) await doBitWrite(!bitResult.value.value)
}

async function toggleBitVisual(idx) {
  bitForm.bit = idx
  await doBitToggle()
}

async function refreshBitVisual() {
  if (!currentDevice.value) return
  try {
    const r = await fetch(`/api/plc/${currentDevice.value.id}/read`, { method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ address: bitForm.address, data_type: 'uint16', count: 1 }) })
    const d = await r.json()
    if (d.ok) {
      const v = d.value || 0
      for (let i = 0; i < 8; i++) bitCells[i] = (v >> i) & 1
      addLog('info', `刷新位图 @${bitForm.address} = 0x${v.toString(16).padStart(2,'0')}`)
    }
  } catch (e) {}
}

async function loadMemoryMap() {
  if (!currentDevice.value) return
  addLog('info', `加载内存 @${memForm.start} (${memForm.length}B)`)
  try {
    const r = await fetch(`/api/plc/${currentDevice.value.id}/memory_map?start=${memForm.start}&length=${memForm.length}`)
    const data = await r.json()
    if (data.ok) {
      memoryMap.value = data
      addLog('success', `内存加载成功,${data.length} 字节`)
    } else {
      // 保留旧数据,不清空;避免模板访问 undefined 字段崩溃
      addLog('error', data.error || '内存加载失败')
    }
  } catch (e) { addLog('error', e.message) }
}

watch(autoRefresh, (v) => {
  if (refreshTimer) clearInterval(refreshTimer)
  if (v) refreshTimer = setInterval(async () => { if (currentDevice.value) await doRead() }, pollInterval.value)
})

watch(memAutoRefresh, (v) => {
  if (memTimer) clearInterval(memTimer)
  if (v) memTimer = setInterval(async () => { if (currentDevice.value) await loadMemoryMap() }, pollInterval.value)
})

watch(pollInterval, () => {
  if (autoRefresh.value) {
    if (refreshTimer) clearInterval(refreshTimer)
    refreshTimer = setInterval(async () => { if (currentDevice.value) await doRead() }, pollInterval.value)
  }
  if (memAutoRefresh.value) {
    if (memTimer) clearInterval(memTimer)
    memTimer = setInterval(async () => { if (currentDevice.value) await loadMemoryMap() }, pollInterval.value)
  }
})
</script>

<style scoped>
/* ===== 基础布局 ===== */
.app { display: flex; min-height: 100vh; }
.app.nav-top { flex-direction: column; }

/* ===== 侧边导航 ===== */
.sidebar {
  width: 220px;
  background: linear-gradient(180deg, var(--bg-elev-1) 0%, var(--bg) 100%);
  border-right: 1px solid var(--border);
  display: flex; flex-direction: column;
  position: fixed; top: 0; bottom: 0; left: 0; z-index: 10;
}
.sidebar-logo {
  display: flex; align-items: center; gap: 12px; padding: 20px 18px;
  border-bottom: 1px solid var(--border);
}
.logo-mark { position: relative; width: 32px; height: 32px; display: flex; align-items: center; justify-content: center; }
.logo-glyph { font-size: 22px; filter: drop-shadow(0 0 8px var(--sig-warn)); }
.logo-pulse {
  position: absolute; inset: 0; border: 1px solid var(--sig-warn); border-radius: 50%;
  animation: pulse-ring 2s infinite;
}
.logo-text { display: flex; flex-direction: column; }
.logo-title { font-family: var(--font-disp); font-size: 15px; font-weight: 700; letter-spacing: 0.04em; }
.logo-sub { font-family: var(--font-mono); font-size: 9px; color: var(--text-faint); letter-spacing: 0.15em; }

.sidebar-section-label {
  padding: 14px 18px 6px; font-family: var(--font-mono); font-size: 9px;
  color: var(--text-faint); letter-spacing: 0.2em; text-transform: uppercase;
}
.sidebar-nav { padding: 4px 8px; display: flex; flex-direction: column; gap: 1px; flex: 1; }
.sidebar-footer { padding: 0 8px 12px; border-top: 1px solid var(--border); }

.nav-item {
  display: flex; align-items: center; gap: 12px; width: 100%;
  padding: 9px 12px; background: transparent; border: none;
  color: var(--text-dim); cursor: pointer; font-size: 13px; border-radius: var(--radius);
  font-family: var(--font-sans); position: relative;
  transition: background 0.18s ease, color 0.18s ease, padding 0.18s ease; text-align: left;
}
.nav-item:hover { background: var(--bg-elev-2); color: var(--text); }
.nav-item.active {
  background: var(--bg-elev-3); color: var(--text); padding-left: 16px;
}
.nav-item.active .nav-indicator {
  position: absolute; left: 0; top: 8px; bottom: 8px; width: 2px;
  background: var(--sig-data); box-shadow: 0 0 8px var(--sig-data);
}
.nav-indicator { width: 0; }
.nav-icon { font-family: var(--font-mono); font-size: 13px; width: 18px; text-align: center; }
.nav-label { flex: 1; letter-spacing: 0.02em; }
.nav-badge {
  font-family: var(--font-mono); font-size: 10px; background: var(--bg-elev-3); color: var(--text-dim);
  padding: 1px 6px; border-radius: var(--radius-sm); font-weight: 600; min-width: 18px; text-align: center;
}
.nav-item.active .nav-badge { background: var(--sig-data); color: var(--bg); }
.nav-item.top { width: auto; }

.sidebar-meta {
  margin-top: 12px; padding: 10px 12px;
  background: var(--bg); border: 1px solid var(--border); border-radius: var(--radius);
}
.meta-line {
  display: flex; justify-content: space-between; font-family: var(--font-mono);
  font-size: 10px; color: var(--text-faint); letter-spacing: 0.08em;
}
.meta-line + .meta-line { margin-top: 3px; }
.meta-line .online { color: var(--sig-run); }
.meta-line .offline { color: var(--sig-err); }
.meta-line .none { color: var(--text-dim); }

/* ===== 主内容 ===== */
.main-content { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.app.nav-left .main-content { margin-left: 220px; }

.top-header {
  display: flex; align-items: center; gap: 20px; padding: 14px 24px;
  border-bottom: 1px solid var(--border); background: var(--bg-elev-1);
}
.title { display: flex; align-items: center; gap: 10px; }
.title h1 { font-family: var(--font-disp); font-size: 16px; font-weight: 700; letter-spacing: 0.04em; }
.title-sub { font-family: var(--font-mono); font-size: 10px; color: var(--text-faint); letter-spacing: 0.2em; }
.top-nav { display: flex; gap: 2px; flex: 1; }

.ws-status, .mini-status {
  display: flex; align-items: center; gap: 8px; font-family: var(--font-mono);
  font-size: 11px; color: var(--text-dim); letter-spacing: 0.1em;
  padding: 6px 12px; border-radius: var(--radius);
  background: var(--bg-elev-1); border: 1px solid var(--border);
}
.mini-status {
  margin: 14px 24px 0; width: fit-content;
}
.status-led {
  width: 8px; height: 8px; border-radius: 50%;
}
.ws-status .dot, .mini-status .status-led {
  width: 8px; height: 8px; border-radius: 50%;
}
.ws-status.online .dot, .mini-status.online .status-led {
  background: var(--sig-run); box-shadow: 0 0 8px var(--sig-run); animation: pulse 2s infinite;
}
.ws-status.offline .dot, .mini-status.offline .status-led {
  background: var(--sig-err); box-shadow: 0 0 8px var(--sig-err); animation: pulse 2s infinite;
}
.ws-status.none .dot, .mini-status.none .status-led { background: var(--text-faint); }
.status-time { color: var(--text-faint); margin-left: 4px; }

/* ===== 内容区 ===== */
.content-area { flex: 1; padding: 28px 32px; overflow-y: auto; }

.page-head { margin-bottom: 24px; display: flex; align-items: baseline; gap: 16px; flex-wrap: wrap; }
.page-title {
  font-family: var(--font-disp); font-size: 22px; font-weight: 700; letter-spacing: 0.02em;
  display: flex; align-items: baseline; gap: 10px;
}
.title-num {
  font-family: var(--font-mono); font-size: 11px; color: var(--sig-data);
  letter-spacing: 0.15em; padding: 2px 6px;
  border: 1px solid var(--sig-data); border-radius: var(--radius-sm);
}
.page-desc {
  color: var(--text-dim); font-size: 12px; font-family: var(--font-mono);
  letter-spacing: 0.05em;
}
.empty-hint {
  padding: 60px; text-align: center; color: var(--text-dim); font-size: 13px;
  background: var(--bg-elev-1); border: 1px dashed var(--border-strong); border-radius: var(--radius);
}

/* 过渡动画 */
.fade-slide-enter-active, .fade-slide-leave-active { transition: opacity 0.2s cubic-bezier(0.4, 0, 0.2, 1), transform 0.2s cubic-bezier(0.4, 0, 0.2, 1); }
.fade-slide-enter-from { opacity: 0; transform: translateY(6px); }
.fade-slide-leave-to { opacity: 0; transform: translateY(-6px); }

/* ===== 扫描 ===== */
.scan-bar { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; }
.btn-primary {
  padding: 10px 20px; background: var(--sig-data); color: var(--bg);
  border: none; border-radius: var(--radius); cursor: pointer;
  font-family: var(--font-sans); font-weight: 600; font-size: 13px; letter-spacing: 0.04em;
  transition: background-color 0.18s, color 0.18s, border-color 0.18s, box-shadow 0.18s; display: flex; align-items: center; gap: 8px;
}
.btn-primary:hover:not(:disabled) {
  background: #6cb8ff;
  box-shadow: var(--shadow-glow-data);
}
.btn-primary:active:not(:disabled) { transform: translateY(1px); }
.btn-primary:disabled { opacity: 0.4; cursor: not-allowed; }
.btn-primary.full { width: 100%; justify-content: center; }
.btn-secondary {
  padding: 10px 16px; background: var(--bg-elev-1); color: var(--text);
  border: 1px solid var(--border-strong); border-radius: var(--radius);
  cursor: pointer; font-family: var(--font-sans); font-size: 13px;
  transition: background-color 0.18s, color 0.18s, border-color 0.18s, box-shadow 0.18s;
}
.btn-secondary:hover:not(:disabled) { border-color: var(--sig-data); color: var(--sig-data); }
.btn-secondary:disabled { opacity: 0.4; cursor: not-allowed; }

.input {
  padding: 10px 14px; background: var(--bg); border: 1px solid var(--border-strong);
  border-radius: var(--radius); color: var(--text);
  font-family: var(--font-sans); font-size: 13px; outline: none;
  transition: border-color 0.18s, background 0.18s;
}
.input.mono { font-family: var(--font-mono); font-size: 12px; }
.input:focus { border-color: var(--sig-data); background: var(--bg-elev-1); }
.input.tiny { width: 80px; }
.input.small { width: 130px; }
.info-line {
  font-size: 11px; color: var(--text-dim); margin-bottom: 18px;
  letter-spacing: 0.08em; display: flex; gap: 8px; align-items: center;
}
.info-line .sep { color: var(--text-faint); }
.info-line .hi { color: var(--sig-data); }
.spinner {
  width: 12px; height: 12px; border: 2px solid rgba(7,9,13,0.3);
  border-top-color: var(--bg); border-radius: 50%; animation: spin 0.7s linear infinite;
}
.hint-card {
  padding: 14px 18px; background: var(--bg-elev-1); border: 1px solid var(--border);
  border-left: 2px solid var(--sig-warn); border-radius: var(--radius);
  font-size: 13px; color: var(--text-dim); display: flex; align-items: center; gap: 10px;
}
.hint-glyph { color: var(--sig-warn); font-family: var(--font-mono); }

/* ===== 列表 ===== */
.list { display: flex; flex-direction: column; gap: 4px; }
.list-item {
  display: flex; align-items: center; gap: 14px; background: var(--bg-elev-1);
  border: 1px solid var(--border); border-radius: var(--radius); padding: 10px 14px;
  transition: background-color 0.18s, color 0.18s, border-color 0.18s, box-shadow 0.18s;
}
.list-item:hover { border-color: var(--sig-data); transform: translateX(2px); }
.list-item.s7 { border-left: 2px solid var(--sig-data); }
.list-item.modbus { border-left: 2px solid var(--sig-warn); }
.list-icon {
  width: 32px; height: 32px; display: flex; align-items: center; justify-content: center;
  font-family: var(--font-mono); font-size: 10px; font-weight: 700;
  border-radius: var(--radius-sm); letter-spacing: 0.05em;
}
.list-icon.s7 { background: rgba(74,158,255,0.12); color: var(--sig-data); border: 1px solid rgba(74,158,255,0.3); }
.list-icon.modbus { background: rgba(255,180,84,0.12); color: var(--sig-warn); border: 1px solid rgba(255,180,84,0.3); }
.list-info { flex: 1; }
.list-title { font-size: 13px; font-weight: 600; }
.list-title .dim { color: var(--text-faint); }
.list-sub { font-family: var(--font-mono); font-size: 10px; color: var(--text-dim); letter-spacing: 0.08em; margin-top: 2px; }
.btn-add {
  padding: 5px 12px; background: transparent; color: var(--sig-data);
  border: 1px solid rgba(74,158,255,0.4); border-radius: var(--radius-sm);
  cursor: pointer; font-family: var(--font-mono); font-size: 11px; letter-spacing: 0.1em;
  transition: background-color 0.18s, color 0.18s, border-color 0.18s, box-shadow 0.18s;
}
.btn-add:hover { background: rgba(74,158,255,0.15); }

/* ===== 设备卡片 ===== */
.cards-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 12px; }
.device-card {
  position: relative; overflow: hidden;
  background: var(--bg-elev-1); border: 1px solid var(--border); border-radius: var(--radius);
  padding: 18px; cursor: pointer;
  transition: background-color 0.22s cubic-bezier(0.4, 0, 0.2, 1), color 0.22s cubic-bezier(0.4, 0, 0.2, 1), border-color 0.22s cubic-bezier(0.4, 0, 0.2, 1), box-shadow 0.22s cubic-bezier(0.4, 0, 0.2, 1);
}
.card-grid-bg {
  position: absolute; inset: 0; pointer-events: none; opacity: 0.5;
  background-image:
    linear-gradient(rgba(74,158,255,0.03) 1px, transparent 1px),
    linear-gradient(90deg, rgba(74,158,255,0.03) 1px, transparent 1px);
  background-size: 16px 16px;
}
.device-card:hover { border-color: var(--sig-data); transform: translateY(-2px); }
.device-card.online { border-color: rgba(61,214,140,0.3); }
.device-card.online:hover { box-shadow: 0 4px 16px rgba(0,0,0,0.4); border-color: var(--sig-run); }
.device-card.offline { opacity: 0.55; cursor: not-allowed; }
.device-card.sample { border-style: dashed; }

.sample-tag {
  position: absolute; top: 8px; right: 8px; font-family: var(--font-mono);
  font-size: 9px; padding: 2px 6px; border-radius: var(--radius-sm);
  background: rgba(255,180,84,0.15); color: var(--sig-warn);
  border: 1px solid rgba(255,180,84,0.4); letter-spacing: 0.15em; font-weight: 600;
}
.sample-tag.small { position: static; margin-left: 6px; }
.protocol-tag {
  position: absolute; top: 8px; right: 8px; font-family: var(--font-mono);
  font-size: 9px; padding: 2px 6px; border-radius: var(--radius-sm); font-weight: 700;
  letter-spacing: 0.1em;
}
.protocol-tag.small { position: static; margin-left: 6px; }
.protocol-tag.s7 { background: rgba(74,158,255,0.15); color: var(--sig-data); border: 1px solid rgba(74,158,255,0.4); }
.protocol-tag.modbus { background: rgba(255,180,84,0.15); color: var(--sig-warn); border: 1px solid rgba(255,180,84,0.4); }
.device-card.sample .protocol-tag { top: 32px; }

.card-top { display: flex; align-items: center; gap: 10px; margin-bottom: 14px; }
.led-indicator {
  position: relative; width: 12px; height: 12px;
  display: flex; align-items: center; justify-content: center;
}
.led-indicator.small { width: 10px; height: 10px; }
.led-core {
  width: 8px; height: 8px; border-radius: 50%;
  background: var(--sig-err); transition: background-color 0.3s, box-shadow 0.3s;
}
.led-indicator.on .led-core {
  background: var(--sig-run); box-shadow: 0 0 8px var(--sig-run), 0 0 14px rgba(61,214,140,0.5);
}
.led-ring {
  position: absolute; inset: -3px; border: 1px solid var(--sig-err);
  border-radius: 50%; opacity: 0.3;
}
.led-indicator.on .led-ring {
  border-color: var(--sig-run); opacity: 0.6;
  animation: pulse-ring 1.8s infinite;
}
.dev-name { font-size: 14px; font-weight: 600; flex: 1; letter-spacing: 0.02em; }
.dev-status {
  font-family: var(--font-mono); font-size: 18px; font-weight: 700;
  letter-spacing: 0.1em; margin-bottom: 14px;
}
.text-online { color: var(--sig-run); }
.text-offline { color: var(--sig-err); }
.dev-meta { font-size: 11px; }
.meta-row { display: flex; justify-content: space-between; padding: 3px 0; }
.meta-row .k { color: var(--text-faint); letter-spacing: 0.1em; }
.meta-row .v { color: var(--text); }
.meta-row .err { color: var(--sig-err); }
.card-hint {
  font-family: var(--font-mono); font-size: 10px; color: var(--text-faint);
  margin-top: 12px; text-align: right; letter-spacing: 0.1em;
}
.device-card:hover .card-hint { color: var(--sig-data); }

/* ===== 表单 ===== */
.form-card {
  max-width: 520px; background: var(--bg-elev-1);
  border: 1px solid var(--border); border-radius: var(--radius); padding: 22px;
}
.form-group { margin-bottom: 16px; }
.form-group.inline { margin-bottom: 0; display: flex; flex-direction: column; gap: 5px; }
.form-group.inline label { font-size: 10px; letter-spacing: 0.1em; }
.form-group label {
  display: block; font-family: var(--font-mono); font-size: 10px;
  color: var(--text-faint); margin-bottom: 6px; letter-spacing: 0.12em; text-transform: uppercase;
}
.form-row { display: flex; gap: 10px; }
.form-row .form-group { flex: 1; }
.checkbox {
  display: flex; align-items: center; gap: 8px;
  font-family: var(--font-mono); font-size: 12px; color: var(--text-dim);
  margin-bottom: 16px; cursor: pointer; letter-spacing: 0.04em;
}

/* ===== 设置 ===== */
.setting-group { margin-bottom: 22px; }
.setting-label {
  display: block; font-family: var(--font-mono); font-size: 10px;
  color: var(--text-faint); margin-bottom: 10px; letter-spacing: 0.12em; text-transform: uppercase;
}
.radio-group { display: flex; gap: 14px; }
.radio {
  display: flex; align-items: center; gap: 8px;
  font-family: var(--font-mono); font-size: 12px; cursor: pointer; letter-spacing: 0.04em;
}
.radio input { display: none; }
.radio-mark {
  width: 14px; height: 14px; border: 1px solid var(--border-strong);
  border-radius: 50%; position: relative; transition: background-color 0.18s, box-shadow 0.18s, transform 0.18s;
}
.radio input:checked + .radio-mark {
  border-color: var(--sig-data); background: var(--sig-data);
  box-shadow: 0 0 0 3px rgba(74,158,255,0.15);
}
.setting-hint {
  font-family: var(--font-mono); font-size: 10px;
  color: var(--text-faint); margin-top: 8px; letter-spacing: 0.08em;
}

/* ===== 控制台面板(滑出)===== */
.console-panel {
  position: fixed; top: 0; right: 0; bottom: 0; width: 640px;
  background: var(--bg); border-left: 1px solid var(--border-strong);
  z-index: 100; display: flex; flex-direction: column;
  box-shadow: -16px 0 32px rgba(0,0,0,0.5);
}
.console-panel.with-left-nav { left: 220px; width: auto; }
.console-panel::before {
  content: ''; position: absolute; top: 0; left: 0; right: 0; height: 1px;
  background: linear-gradient(90deg, transparent, var(--sig-data), transparent);
  opacity: 0.4;
}
.panel-header {
  display: flex; align-items: center; gap: 14px; padding: 14px 20px;
  border-bottom: 1px solid var(--border); background: var(--bg-elev-1);
}
.btn-back {
  padding: 7px 12px; background: transparent; border: 1px solid var(--border-strong);
  color: var(--text); border-radius: var(--radius); cursor: pointer;
  font-family: var(--font-mono); font-size: 11px; letter-spacing: 0.06em; transition: background-color 0.18s, color 0.18s, border-color 0.18s;
}
.btn-back:hover { border-color: var(--sig-data); color: var(--sig-data); }
.panel-title { display: flex; align-items: center; gap: 8px; flex: 1; }
.panel-name { font-family: var(--font-disp); font-size: 14px; font-weight: 600; letter-spacing: 0.03em; }
.panel-info { font-family: var(--font-mono); font-size: 11px; color: var(--text-dim); letter-spacing: 0.06em; }
.panel-info .dim { color: var(--text-faint); }

.panel-tabs {
  display: flex; gap: 2px; padding: 6px 12px; background: var(--bg-elev-1);
  border-bottom: 1px solid var(--border); overflow-x: auto;
}
.panel-tab {
  padding: 8px 14px; background: transparent; border: 1px solid transparent;
  color: var(--text-dim); border-radius: var(--radius); cursor: pointer;
  font-family: var(--font-mono); font-size: 11px; letter-spacing: 0.08em;
  transition: background-color 0.18s, color 0.18s, border-color 0.18s, box-shadow 0.18s; display: flex; align-items: center; gap: 6px; white-space: nowrap;
}
.panel-tab:hover { background: var(--bg-elev-2); color: var(--text); }
.panel-tab.active {
  background: var(--bg-elev-3); color: var(--sig-data);
  border-color: var(--border-strong);
}
.tab-glyph { font-size: 11px; }
.tab-label { font-weight: 500; }

.panel-body { flex: 1; overflow-y: auto; padding: 22px; }

/* ===== 操作区通用 ===== */
.op-section { margin-bottom: 28px; padding-bottom: 22px; border-bottom: 1px solid var(--border); }
.op-section:last-child { border-bottom: none; }
.section-head { display: flex; align-items: center; gap: 14px; margin-bottom: 16px; }
.op-section h3 {
  font-family: var(--font-disp); font-size: 13px; font-weight: 600;
  letter-spacing: 0.04em; flex: 1;
}
.section-hint {
  font-family: var(--font-mono); font-size: 9px; color: var(--text-faint);
  letter-spacing: 0.18em;
}
.op-form { display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; align-items: flex-end; }
.op-actions { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 10px; }

.op-btn {
  padding: 7px 14px; background: var(--bg-elev-1); border: 1px solid var(--border-strong);
  color: var(--text); border-radius: var(--radius); cursor: pointer;
  font-family: var(--font-mono); font-size: 11px; letter-spacing: 0.06em;
  transition: background-color 0.16s, color 0.16s, border-color 0.16s;
}
.op-btn:hover { border-color: var(--sig-data); color: var(--sig-data); background: var(--bg-elev-2); }
.op-btn:active { transform: translateY(1px); }
.op-btn.write:hover { border-color: var(--sig-write); color: var(--sig-write); }
.op-btn.primary { background: var(--sig-data); color: var(--bg); border-color: var(--sig-data); }
.op-btn.primary:hover { background: #6cb8ff; color: var(--bg); }
.op-btn.ghost { background: transparent; }
.op-btn.ghost.on {
  background: rgba(61,214,140,0.12); border-color: var(--sig-run); color: var(--sig-run);
}
.op-btn.tiny { padding: 3px 9px; font-size: 10px; }

.op-result {
  font-family: var(--font-mono); font-size: 12px;
  padding: 10px 14px; background: var(--bg); border-radius: var(--radius);
  border-left: 2px solid var(--sig-data);
  display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
}
.op-result.err { border-left-color: var(--sig-err); }
.result-tag {
  font-size: 9px; padding: 2px 6px; border-radius: var(--radius-sm);
  background: rgba(74,158,255,0.15); color: var(--sig-data); letter-spacing: 0.1em;
}
.op-result.err .result-tag { background: rgba(255,91,107,0.15); color: var(--sig-err); }
.result-value.ok { color: var(--sig-run); font-weight: 600; }
.result-value.err { color: var(--sig-err); }
.result-meta { color: var(--text-faint); font-size: 10px; letter-spacing: 0.08em; margin-left: auto; }

/* ===== 快捷操作 ===== */
.quick-grid {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(110px, 1fr)); gap: 8px;
}
.quick-btn {
  display: flex; flex-direction: column; align-items: center; gap: 4px;
  padding: 14px 8px; background: var(--bg-elev-1); border: 1px solid var(--border);
  border-radius: var(--radius); cursor: pointer; transition: background-color 0.2s, color 0.2s, border-color 0.2s, box-shadow 0.2s;
}
.quick-btn:hover {
  transform: translateY(-2px); border-color: var(--sig-data);
  box-shadow: 0 4px 12px rgba(0,0,0,0.3);
}
.qb-icon { font-size: 20px; line-height: 1; }
.qb-label { font-size: 12px; font-weight: 500; letter-spacing: 0.04em; }
.qb-addr { font-size: 9px; color: var(--text-faint); letter-spacing: 0.1em; }

/* ===== 触发器 ===== */
.trigger-grid {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(120px, 1fr)); gap: 8px;
}
.trigger-btn {
  display: flex; align-items: center; justify-content: center; gap: 8px;
  padding: 12px; background: var(--bg-elev-1); border: 1px solid var(--border);
  border-radius: var(--radius); cursor: pointer;
  font-family: var(--font-mono); font-size: 12px; font-weight: 600; letter-spacing: 0.08em;
  transition: background-color 0.18s, color 0.18s, border-color 0.18s, box-shadow 0.18s;
}
.trigger-btn:hover { transform: translateY(-2px); }
.trigger-btn.start { color: var(--sig-run); border-color: rgba(61,214,140,0.4); }
.trigger-btn.start:hover { background: rgba(61,214,140,0.12); box-shadow: 0 0 0 1px var(--sig-run); }
.trigger-btn.stop { color: var(--sig-err); border-color: rgba(255,91,107,0.4); }
.trigger-btn.stop:hover { background: rgba(255,91,107,0.1); }
.trigger-btn.reset { color: var(--sig-data); border-color: rgba(74,158,255,0.4); }
.trigger-btn.reset:hover { background: rgba(74,158,255,0.1); }
.trigger-btn.clear { color: var(--sig-warn); border-color: rgba(255,180,84,0.4); }
.trigger-btn.clear:hover { background: rgba(255,180,84,0.1); }
.tg-glyph { font-size: 14px; }

/* ===== 仪表 + sparkline ===== */
.gauge-grid {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px;
}
.gauge-card {
  padding: 14px; background: var(--bg-elev-1); border: 1px solid var(--border);
  border-radius: var(--radius); transition: background-color 0.2s, color 0.2s, border-color 0.2s, box-shadow 0.2s; position: relative; overflow: hidden;
}
.gauge-card:hover { border-color: var(--sig-data); }
.gauge-head {
  display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 6px;
}
.gauge-label { font-size: 11px; color: var(--text-dim); letter-spacing: 0.05em; }
.gauge-addr { font-size: 9px; color: var(--text-faint); letter-spacing: 0.1em; }
.gauge-value {
  font-size: 22px; font-weight: 700; color: var(--sig-data);
  line-height: 1.1; margin-bottom: 4px;
}
.sparkline {
  width: 100%; height: 24px; display: block; margin: 4px 0;
  border-bottom: 1px solid var(--border);
}
.gauge-meta {
  display: flex; justify-content: space-between; font-size: 9px;
  color: var(--text-faint); letter-spacing: 0.08em;
}
.gauge-meta .up { color: var(--sig-run); }
.gauge-meta .down { color: var(--sig-err); }

/* ===== 批量 ===== */
.batch-list { display: flex; flex-direction: column; gap: 4px; }
.batch-row {
  display: flex; gap: 6px; align-items: center;
  padding: 4px 6px; background: var(--bg); border: 1px solid var(--border-soft);
  border-radius: var(--radius-sm);
}
.row-num {
  font-size: 9px; color: var(--text-faint); width: 18px; letter-spacing: 0.05em;
}
.batch-val { flex: 1; font-size: 11px; }
.batch-val.ok { color: var(--sig-run); }
.batch-val.err { color: var(--sig-err); }

/* ===== LED 字节可视化 ===== */
.led-byte {
  display: grid; grid-template-columns: repeat(8, 1fr); gap: 6px; margin-bottom: 14px;
  padding: 14px; background: var(--bg); border: 1px solid var(--border); border-radius: var(--radius);
}
.led-cell {
  display: flex; flex-direction: column; align-items: center; gap: 6px;
  padding: 10px 4px; background: var(--bg-elev-1); border: 1px solid var(--border);
  border-radius: var(--radius); cursor: pointer; transition: background-color 0.18s, color 0.18s, border-color 0.18s, box-shadow 0.18s;
}
.led-cell:hover { border-color: var(--sig-data); transform: scale(1.05); }
.led-bulb {
  width: 16px; height: 16px; border-radius: 50%;
  background: var(--bg-elev-3); border: 1px solid var(--border-strong);
  transition: background-color 0.2s, color 0.2s, border-color 0.2s, box-shadow 0.2s;
}
.led-cell.on .led-bulb {
  background: var(--sig-run); border-color: var(--sig-run);
  box-shadow: 0 0 10px var(--sig-run), inset 0 0 4px rgba(255,255,255,0.3);
}
.led-num { font-size: 9px; color: var(--text-faint); letter-spacing: 0.08em; }
.led-state { font-size: 14px; font-weight: 700; color: var(--text-dim); }
.led-cell.on .led-state { color: var(--sig-run); }

.led-info {
  display: flex; gap: 16px; align-items: center; padding: 10px 12px;
  background: var(--bg); border: 1px solid var(--border); border-radius: var(--radius);
  font-size: 11px; color: var(--text-dim); letter-spacing: 0.08em;
}
.led-info strong { color: var(--sig-data); font-weight: 600; }
.led-info button { margin-left: auto; }

/* ===== 内存地图 ===== */
.memory-view { margin-top: 12px; }
.mem-toolbar {
  display: flex; gap: 16px; margin-bottom: 8px; padding: 0 4px;
  font-size: 10px; color: var(--text-dim); letter-spacing: 0.1em;
}
.mem-toolbar .dim { color: var(--text-faint); }
.mem-grid {
  background: var(--bg-elev-1); border: 1px solid var(--border); border-radius: var(--radius);
  padding: 10px; font-family: var(--font-mono); font-size: 11px; overflow-x: auto;
}
.mem-row { display: flex; gap: 1px; padding: 2px 0; align-items: center; }
.mem-row.mem-head {
  color: var(--text-faint); border-bottom: 1px solid var(--border);
  padding-bottom: 5px; margin-bottom: 5px; letter-spacing: 0.08em;
}
.mem-offset { width: 64px; color: var(--sig-warn); flex-shrink: 0; }
.mem-cell {
  width: 22px; text-align: center; padding: 2px 0; border-radius: var(--radius-sm);
  color: var(--text-faint); transition: color 0.15s, background-color 0.15s;
}
.mem-cell.head { color: var(--text-faint); font-weight: 600; }
.mem-cell.nonzero { color: var(--sig-data); background: rgba(74,158,255,0.08); }
.mem-cell.hot { color: var(--sig-warn); background: rgba(255,180,84,0.1); font-weight: 600; }
.mem-cell:hover { transform: scale(1.2); }
.mem-ascii {
  width: 130px; margin-left: 8px; color: var(--text-dim);
  padding-left: 8px; border-left: 1px solid var(--border); letter-spacing: 0.05em;
}
.mem-legend {
  display: flex; gap: 14px; margin-top: 10px; padding: 0 4px;
  font-size: 9px; color: var(--text-faint); letter-spacing: 0.1em;
}
.legend-box {
  display: inline-block; width: 10px; height: 10px;
  border-radius: var(--radius-sm); vertical-align: middle; margin-right: 4px;
}
.legend-box.dim { background: var(--bg-elev-3); border: 1px solid var(--border); }
.legend-box.nonzero { background: rgba(74,158,255,0.4); }
.legend-box.hot { background: rgba(255,180,84,0.5); }

/* ===== 日志 ===== */
.log-box {
  background: var(--bg-elev-1); border: 1px solid var(--border); border-radius: var(--radius);
  padding: 10px; max-height: 480px; overflow-y: auto;
  font-family: var(--font-mono); font-size: 11px;
}
.log-line {
  display: flex; gap: 10px; padding: 3px 0; align-items: baseline;
  animation: logIn 0.2s ease;
}
.log-time { color: var(--text-faint); min-width: 60px; letter-spacing: 0.05em; }
.log-tag {
  font-size: 9px; padding: 1px 5px; border-radius: var(--radius-sm);
  letter-spacing: 0.1em; min-width: 30px; text-align: center;
}
.log-line.info .log-tag { background: rgba(74,158,255,0.15); color: var(--sig-data); }
.log-line.success .log-tag { background: rgba(61,214,140,0.15); color: var(--sig-run); }
.log-line.error .log-tag { background: rgba(255,91,107,0.15); color: var(--sig-err); }
.log-msg { flex: 1; color: var(--text); letter-spacing: 0.02em; }
.log-line.success .log-msg { color: var(--sig-run); }
.log-line.error .log-msg { color: var(--sig-err); }
.log-empty {
  color: var(--text-dim); font-family: var(--font-mono); font-size: 11px;
  text-align: center; padding: 24px; letter-spacing: 0.1em;
}

/* 滑出动画 */
.slide-right-enter-active, .slide-right-leave-active {
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1), opacity 0.25s;
}
.slide-right-enter-from { transform: translateX(100%); opacity: 0; }
.slide-right-leave-to { transform: translateX(100%); opacity: 0; }

@keyframes logIn { from { opacity: 0; transform: translateX(-4px); } to { opacity: 1; transform: translateX(0); } }
</style>
