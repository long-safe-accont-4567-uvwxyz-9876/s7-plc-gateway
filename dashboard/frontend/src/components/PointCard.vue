<template>
  <div class="point-card" :class="{ writable: point.writable, error: !!point.error }">
    <div class="card-header">
      <span class="point-name">{{ point.name }}</span>
      <span v-if="point.writable" class="badge writable-badge" title="可写">可写</span>
    </div>

    <div class="card-value" :class="{ updated: justUpdated }">
      <span class="value">{{ formattedValue }}</span>
      <span class="unit" v-if="point.unit">{{ point.unit }}</span>
    </div>

    <div class="card-footer">
      <span class="meta">{{ point.plc }} · DB{{ point.db }}.{{ point.offset }}</span>
      <span class="meta type">{{ point.type }}</span>
    </div>

    <div v-if="point.error" class="error-msg">⚠ {{ point.error }}</div>
    <div v-else-if="point.ts" class="update-time">{{ timeAgo }}</div>

    <!-- 写入弹层 -->
    <div v-if="showWrite" class="write-overlay" @click.self="showWrite = false">
      <div class="write-dialog">
        <h3>写入 {{ point.name }}</h3>
        <p class="write-hint">类型: {{ point.type }} · 当前值: {{ formattedValue }} {{ point.unit }}</p>
        <input
          v-model="writeValue"
          type="text"
          :placeholder="placeholder"
          class="write-input"
          @keyup.enter="doWrite"
          autofocus
        />
        <div class="write-actions">
          <button class="btn-cancel" @click="showWrite = false">取消</button>
          <button class="btn-write" :disabled="writing" @click="doWrite">
            {{ writing ? '写入中...' : '确认写入' }}
          </button>
        </div>
        <div v-if="writeMsg" class="write-msg" :class="{ ok: writeOk }">{{ writeMsg }}</div>
      </div>
    </div>

    <button v-if="point.writable" class="write-btn" @click="openWrite" title="写入">✎</button>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { writePoint } from '../api.js'

const props = defineProps({
  point: { type: Object, required: true }
})

const justUpdated = ref(false)
const showWrite = ref(false)
const writeValue = ref('')
const writing = ref(false)
const writeMsg = ref('')
const writeOk = ref(false)

const formattedValue = computed(() => {
  const v = props.point.value
  if (v === null || v === undefined) return '—'
  if (typeof v === 'number') {
    return Number.isInteger(v) ? v.toString() : v.toFixed(2)
  }
  return String(v)
})

const placeholder = computed(() => {
  if (props.point.type === 'bool') return 'true / false'
  if (props.point.type.startsWith('real')) return '例如: 23.5'
  return '例如: 100'
})

const timeAgo = computed(() => {
  if (!props.point.ts) return ''
  const sec = Math.floor(Date.now() / 1000 - props.point.ts)
  if (sec < 2) return '刚刚'
  if (sec < 60) return `${sec}秒前`
  return `${Math.floor(sec / 60)}分前`
})

// 值变化时触发脉冲动画
watch(() => props.point.value, () => {
  justUpdated.value = true
  setTimeout(() => { justUpdated.value = false }, 500)
})

function openWrite() {
  writeValue.value = formattedValue.value === '—' ? '' : formattedValue.value
  writeMsg.value = ''
  showWrite.value = true
}

async function doWrite() {
  if (writing.value) return
  writing.value = true
  writeMsg.value = ''
  try {
    let val = writeValue.value
    if (props.point.type === 'bool') val = val === 'true' || val === '1'
    else if (props.point.type.startsWith('real')) val = parseFloat(val)
    else val = parseInt(val, 10)

    await writePoint(props.point.name, val)
    writeOk.value = true
    writeMsg.value = '✓ 写入成功'
    setTimeout(() => { showWrite.value = false }, 800)
  } catch (e) {
    writeOk.value = false
    writeMsg.value = `✗ ${e.message}`
  } finally {
    writing.value = false
  }
}
</script>

<style scoped>
.point-card {
  position: relative;
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 18px 20px;
  transition: background-color 0.25s ease, border-color 0.25s ease, box-shadow 0.25s ease;
  animation: fade-in 0.4s ease;
}
.point-card:hover {
  background: var(--bg-card-hover);
  border-color: #3a4258;
  transform: translateY(-2px);
  box-shadow: var(--shadow);
}
.point-card.writable { border-left: 3px solid var(--accent-purple); }
.point-card.error { border-left: 3px solid var(--accent-red); }

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}
.point-name { font-size: 14px; color: var(--text-dim); font-weight: 500; }

.badge {
  font-size: 10px;
  padding: 2px 8px;
  border-radius: 10px;
  font-weight: 600;
}
.writable-badge { background: rgba(167,139,250,0.15); color: var(--accent-purple); }

.card-value {
  display: flex;
  align-items: baseline;
  gap: 6px;
  margin: 8px 0 12px;
  transition: background-color 0.3s ease, border-color 0.3s ease, box-shadow 0.3s ease;
}
.card-value.updated { transform: scale(1.04); }
.card-value.updated .value { color: var(--accent); text-shadow: 0 0 12px rgba(61,214,140,0.4); }

.value {
  font-size: 32px;
  font-weight: 700;
  font-family: 'SF Mono', 'Consolas', monospace;
  color: var(--text);
  transition: color 0.3s;
  line-height: 1;
}
.unit { font-size: 14px; color: var(--text-dim); }

.card-footer {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: var(--text-dim);
}
.meta.type { color: var(--accent-blue); }

.update-time { font-size: 10px; color: var(--text-dim); margin-top: 4px; }
.error-msg { font-size: 11px; color: var(--accent-red); margin-top: 4px; }

.write-btn {
  position: absolute;
  top: 16px;
  right: 16px;
  width: 26px;
  height: 26px;
  border: none;
  border-radius: 50%;
  background: rgba(167,139,250,0.15);
  color: var(--accent-purple);
  cursor: pointer;
  font-size: 12px;
  opacity: 0;
  transition: all 0.2s;
}
.point-card:hover .write-btn { opacity: 1; }
.write-btn:hover { background: var(--accent-purple); color: #fff; }

/* 写入对话框 */
.write-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.6);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  animation: fade-in 0.2s;
}
.write-dialog {
  background: var(--bg-card);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 24px;
  width: 360px;
  box-shadow: 0 20px 40px rgba(0,0,0,0.5);
}
.write-dialog h3 { margin-bottom: 8px; font-size: 18px; }
.write-hint { font-size: 12px; color: var(--text-dim); margin-bottom: 16px; }
.write-input {
  width: 100%;
  padding: 10px 12px;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 6px;
  color: var(--text);
  font-size: 16px;
  font-family: 'SF Mono', 'Consolas', monospace;
  outline: none;
  transition: border-color 0.2s;
}
.write-input:focus { border-color: var(--accent); }
.write-actions { display: flex; gap: 10px; margin-top: 16px; justify-content: flex-end; }
.btn-cancel, .btn-write {
  padding: 8px 18px;
  border: none;
  border-radius: 6px;
  cursor: pointer;
  font-size: 13px;
  font-weight: 500;
  transition: background-color 0.2s, color 0.2s, border-color 0.2s;
}
.btn-cancel { background: var(--border); color: var(--text); }
.btn-cancel:hover { background: #3a4258; }
.btn-write { background: var(--accent); color: #0f1419; }
.btn-write:hover { background: #4ae89d; }
.btn-write:disabled { opacity: 0.5; cursor: not-allowed; }
.write-msg { margin-top: 12px; font-size: 13px; text-align: center; color: var(--accent-red); }
.write-msg.ok { color: var(--accent); }
</style>
