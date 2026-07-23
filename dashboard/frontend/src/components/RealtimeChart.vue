<template>
  <div class="chart-box">
    <canvas ref="canvas"></canvas>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch } from 'vue'
import { Chart, registerables } from 'chart.js'

Chart.register(...registerables)

const props = defineProps({
  // 数据点名称列表,图表显示第一个找到的数据
  pointName: { type: String, default: '' },
  // 实时数据流:{ name, value, ts }
  stream: { type: Array, default: () => [] }
})

const canvas = ref(null)
let chart = null
const MAX_POINTS = 60  // 最多显示 60 个点

onMounted(() => {
  chart = new Chart(canvas.value, {
    type: 'line',
    data: {
      labels: [],
      datasets: [{
        label: props.pointName,
        data: [],
        borderColor: '#3dd68c',
        backgroundColor: 'rgba(61,214,140,0.1)',
        borderWidth: 2,
        tension: 0.35,          // 平滑曲线
        fill: true,
        pointRadius: 0,         // 不显示点
        pointHoverRadius: 4,
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 300 },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: '#1a1f2e',
          titleColor: '#e4e7ec',
          bodyColor: '#3dd68c',
          borderColor: '#2a3142',
          borderWidth: 1,
        }
      },
      scales: {
        x: {
          display: true,
          grid: { color: 'rgba(255,255,255,0.04)' },
          ticks: { color: '#8b95a7', font: { size: 10 }, maxTicksLimit: 6 }
        },
        y: {
          display: true,
          grid: { color: 'rgba(255,255,255,0.04)' },
          ticks: { color: '#8b95a7', font: { size: 10 } }
        }
      }
    }
  })
})

// 监听数据流变化,更新图表
watch(() => props.stream.length, () => {
  if (!chart) return
  const points = props.stream.filter(p => p.name === props.pointName)
  const recent = points.slice(-MAX_POINTS)
  chart.data.labels = recent.map(p => {
    const d = new Date((p.ts || 0) * 1000)
    return `${d.getMinutes().toString().padStart(2,'0')}:${d.getSeconds().toString().padStart(2,'0')}`
  })
  chart.data.datasets[0].data = recent.map(p => p.value)
  chart.data.datasets[0].label = props.pointName
  chart.update('none')   // 无动画更新,避免抖动
})

// 切换数据点时清空图表
watch(() => props.pointName, () => {
  if (!chart) return
  chart.data.labels = []
  chart.data.datasets[0].data = []
  chart.data.datasets[0].label = props.pointName
  chart.update()
})

onUnmounted(() => { if (chart) chart.destroy() })
</script>

<style scoped>
.chart-box {
  height: 240px;
  padding: 12px;
}
</style>
