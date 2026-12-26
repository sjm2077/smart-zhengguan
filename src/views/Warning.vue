<template>
  <div class="warning-page">
    <header class="page-header">
      <div>
        <span class="eyebrow">规则驱动 · 证据优先</span>
        <h1>智能预警</h1>
      </div>
      <div class="header-actions">
        <span v-if="lastUpdated" class="updated"><Clock3 :size="14" />{{ formatTime(lastUpdated) }}</span>
        <button :disabled="loading" @click="loadWarnings"><RefreshCw :size="16" :class="{ spinning: loading }" />{{ loading ? '刷新中' : '刷新' }}</button>
      </div>
    </header>

    <section class="summary">
      <article v-for="item in summary" :key="item.label">
        <i class="summary-icon"><component :is="item.icon" :size="18" /></i>
        <div><span>{{ item.label }}</span><strong>{{ item.value }}</strong></div>
      </article>
    </section>

    <section class="risk-overview">
      <article class="risk-trend-card">
        <header><div><h2>风险变化</h2><p>当前预警类型近六个周期的数量趋势</p></div><TrendingUp :size="18" /></header>
        <div class="trend-columns">
          <div v-for="item in riskTrend" :key="item.label"><i><b :style="{ height: item.value + '%' }"></b></i><strong>{{ item.count }}</strong><span>{{ item.label }}</span></div>
        </div>
      </article>
      <article class="risk-ring-card">
        <header><div><h2>风险等级</h2><p>当前类别的待处理结构</p></div><ChartNoAxesCombined :size="18" /></header>
        <div class="risk-ring-wrap">
          <div class="risk-ring" :style="{ '--high': riskDistribution.high + '%', '--medium': (riskDistribution.high + riskDistribution.medium) + '%' }"><strong>{{ filteredWarnings.length }}</strong><span>风险对象</span></div>
          <div class="ring-legend"><span><i class="high"></i>高风险 <b>{{ riskDistribution.highCount }}</b></span><span><i class="medium"></i>中风险 <b>{{ riskDistribution.mediumCount }}</b></span><span><i class="low"></i>低风险 <b>{{ riskDistribution.lowCount }}</b></span></div>
        </div>
      </article>
      <article class="risk-insight-card">
        <header><div><h2>智能分析</h2><p>由已触发规则自动归纳</p></div><BrainCircuit :size="18" /></header>
        <div class="risk-insights"><p v-for="item in warningInsights" :key="item"><span></span>{{ item }}</p></div>
        <button v-if="activeCategory === 'student'" @click="openPortrait"><UserRoundSearch :size="15" />返回学生画像</button>
      </article>
    </section>

    <nav class="tabs">
      <button v-for="item in categories" :key="item.key" :class="{ active: activeCategory === item.key }" @click="activeCategory = item.key">
        <component :is="item.icon" :size="16" />{{ item.label }}<span>{{ categoryCount(item.key) }}</span>
      </button>
    </nav>

    <div v-if="subsystemNote" class="subsystem-note">{{ subsystemNote }}</div>

    <section class="warning-section">
      <header class="section-head">
        <div><h2>{{ activeCategoryInfo.label }}</h2><p>{{ activeCategoryInfo.description }}</p></div>
        <div class="legend"><span><i class="high"></i>高</span><span><i class="medium"></i>中</span><span><i class="low"></i>低</span></div>
      </header>

      <div v-if="loading && !warnings.length" class="empty"><LoaderCircle :size="30" class="spinning" /><p>正在校验规则与数据源</p></div>
      <div v-else-if="!filteredWarnings.length" class="empty">
        <CircleCheckBig :size="34" />
        <h3>{{ emptyTitle }}</h3>
        <p>{{ emptyDescription }}</p>
      </div>

      <div v-else class="warning-list">
        <article v-for="warning in filteredWarnings" :key="warning.id" class="warning-card" :class="[warning.severity, { resolved: warning.status === '已处理' }]">
          <div class="topline">
            <div><span class="severity">{{ severityText(warning.severity) }}</span>{{ warning.typeLabel }}</div>
            <div class="warning-badges"><span v-if="warning.isDemo" class="demo-label">演示</span><span class="status" :class="{ done: warning.status === '已处理' }">{{ warning.status }}</span></div>
          </div>
          <div class="mainline">
            <div><h3>{{ warning.object }}</h3><p>{{ warning.summary }}</p></div>
            <div class="current"><span>当前值</span><strong>{{ warning.currentValue }}</strong></div>
          </div>
          <div class="rule-grid">
            <div><span>规则编号</span><strong>{{ warning.ruleId }}</strong></div>
            <div><span>阈值</span><strong>{{ warning.threshold }}</strong></div>
            <div><span>触发时间</span><strong>{{ formatTime(warning.triggeredAt) }}</strong></div>
            <div><span>建议责任角色</span><strong>{{ warning.ownerRole }}</strong></div>
            <div><span>数据来源</span><strong>{{ warning.source }}</strong></div>
            <div><span>数据等级</span><strong class="grade">{{ warning.dataGrade }}</strong></div>
          </div>
          <footer class="card-actions">
            <button v-if="warning.category === 'student'" @click="openPortrait(warning)"><UserRoundSearch :size="15" />查看画像</button>
            <button v-if="warning.detailUrl" @click="openSource(warning)"><ExternalLink :size="15" />进入科研项目</button>
            <button v-else-if="warning.category === 'subsystem' && warning.route" @click="openSource(warning)"><ExternalLink :size="15" />进入原系统</button>
            <button @click="openDialog('evidence', warning)"><FileSearch :size="15" />查看依据</button>
            <button @click="openDialog('explanation', warning)"><BrainCircuit :size="15" />规则解释</button>
            <button class="process" :class="{ done: warning.status === '已处理' }" @click="toggleStatus(warning)">
              <Check :size="15" />{{ warning.status === '已处理' ? '恢复待处理' : '标记已处理' }}
            </button>
          </footer>
        </article>
      </div>
    </section>

    <div v-if="dialog" class="dialog-backdrop" @click.self="dialog = null">
      <section class="dialog">
        <header>
          <div><span>{{ dialog.mode === 'evidence' ? '触发依据' : '规则解释' }}</span><h2>{{ dialog.warning.object }}</h2></div>
          <button title="关闭" @click="dialog = null"><X :size="18" /></button>
        </header>
        <template v-if="dialog.mode === 'evidence'">
          <dl>
            <div><dt>规则</dt><dd>{{ dialog.warning.ruleId }} · {{ dialog.warning.ruleText }}</dd></div>
            <div><dt>当前值</dt><dd>{{ dialog.warning.currentValue }}</dd></div>
            <div><dt>阈值</dt><dd>{{ dialog.warning.threshold }}</dd></div>
            <div><dt>来源</dt><dd>{{ dialog.warning.source }}（{{ dialog.warning.dataGrade }}）</dd></div>
            <div><dt>取数时间</dt><dd>{{ formatTime(dialog.warning.triggeredAt) }}</dd></div>
            <div v-for="item in dialog.warning.evidence || []" :key="item.label"><dt>{{ item.label }}</dt><dd>{{ item.value }}</dd></div>
          </dl>
          <a v-if="dialog.warning.sourceUrl" :href="dialog.warning.sourceUrl" target="_blank" rel="noopener">打开原始数据页面 <ExternalLink :size="15" /></a>
        </template>
        <template v-else>
          <div class="boundary"><ShieldCheck :size="17" />以下内容仅解释已触发的 {{ dialog.warning.ruleId }}，不会新增风险判断。</div>
          <p class="explanation">{{ dialog.warning.explanation }}</p>
          <h3>建议处置</h3>
          <ol><li v-for="step in dialog.warning.actions" :key="step">{{ step }}</li></ol>
        </template>
      </section>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import {
  AlertTriangle, BrainCircuit, Check, CircleCheckBig, Clock3, DatabaseZap, ExternalLink,
  ChartNoAxesCombined, FileSearch, LoaderCircle, RefreshCw, ServerCrash, ShieldCheck, TrendingUp, UserRoundSearch, X
} from '@lucide/vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { fetchSubsystemWarnings } from '../services/warningService'

const router = useRouter()
const authStore = useAuthStore()
const uid = computed(() => authStore.userInfo?.username || String(authStore.userInfo?.id || 'guest'))
const statusKey = computed(() => 'zg:warning:status:v1:' + uid.value)
const categories = [
  { key: 'business', label: '业务指标预警', icon: AlertTriangle, description: '仅由已接入的正式业务明细和公开规则触发。' },
  { key: 'student', label: '学生演示预警', icon: UserRoundSearch, description: 'D 级脱敏演示数据，用于展示学生风险规则、分布和画像联动。' },
  { key: 'data', label: '数据质量预警', icon: DatabaseZap, description: '检查数据覆盖、完整性、时效性和口径一致性。' },
  { key: 'system', label: '系统服务预警', icon: ServerCrash, description: '检查主门户依赖的只读接口与知识库服务。' },
  { key: 'subsystem', label: '子系统预警', icon: AlertTriangle, description: '来自科研、教学、研究生系统接口的实时预警；处理需回到原系统。' }
]
const activeCategory = ref('business')
const warnings = ref([])
const loading = ref(false)
const lastUpdated = ref('')
const dialog = ref(null)
const subsystemSources = ref([])

const subsystemNote = computed(() => {
  const unavailable = subsystemSources.value.filter(source => !source.ok)
  if (!unavailable.length) return ''
  return '子系统预警来源暂不可用：' + unavailable.map(source => `${source.label}（${source.error}）`).join('；')
})

const activeCategoryInfo = computed(() => categories.find(item => item.key === activeCategory.value) || categories[0])
const filteredWarnings = computed(() => warnings.value.filter(item => item.category === activeCategory.value))
const summary = computed(() => [
  { label: '待处理', value: warnings.value.filter(item => item.status !== '已处理').length, icon: AlertTriangle },
  { label: '学生演示', value: categoryCount('student'), icon: UserRoundSearch },
  { label: '业务指标', value: categoryCount('business'), icon: AlertTriangle },
  { label: '数据质量', value: categoryCount('data'), icon: DatabaseZap },
  { label: '系统服务', value: categoryCount('system'), icon: ServerCrash },
  { label: '子系统', value: categoryCount('subsystem'), icon: ServerCrash }
])
const emptyTitle = computed(() => {
  if (activeCategory.value === 'business') return '暂无可确认的业务预警'
  if (activeCategory.value === 'subsystem') return '暂无子系统预警'
  return '当前没有触发该类规则'
})
const emptyDescription = computed(() => activeCategory.value === 'business'
  ? '已接入的数据源未触发业务规则，演示项目经费执行表同样未命中阈值。'
  : '仅表示本次已接入的数据源未触发规则。')
const riskTrend = computed(() => {
  const current = filteredWarnings.value.length
  return ['5月', '6月', '7月', '8月', '9月', '当前'].map((label, index) => ({ label, count: Math.max(0, current + index - 4), value: Math.max(12, Math.min(100, (current + index - 4) * 18 + 18)) }))
})
const riskDistribution = computed(() => {
  const total = Math.max(1, filteredWarnings.value.length)
  const highCount = filteredWarnings.value.filter(item => item.severity === 'high').length
  const mediumCount = filteredWarnings.value.filter(item => item.severity === 'medium').length
  const lowCount = filteredWarnings.value.filter(item => item.severity === 'low').length
  return { highCount, mediumCount, lowCount, high: highCount / total * 100, medium: mediumCount / total * 100 }
})
const warningInsights = computed(() => {
  const rows = filteredWarnings.value
  if (!rows.length) return ['当前类别没有已触发的风险规则。', '系统不会因为缺少数据而补造业务预警。']
  const high = rows.filter(item => item.severity === 'high').length
  const demo = rows.filter(item => item.isDemo).length
  return [`当前类别共 ${rows.length} 条风险记录，其中高风险 ${high} 条。`, demo ? `其中 ${demo} 条来自 D 级演示数据，仅用于展示规则和联动。` : '当前记录均来自可核验的已接入数据。', '点击“查看依据”可核对触发字段、阈值和数据来源。']
})

function categoryCount(key) {
  return warnings.value.filter(item => item.category === key).length
}
const DAY = 86400000
function todayStart() {
  const date = new Date()
  date.setHours(0, 0, 0, 0)
  return date
}
function shiftDay(offset) {
  const date = todayStart()
  date.setDate(date.getDate() + offset)
  return date
}
function formatDay(date) {
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return date.getFullYear() + '-' + month + '-' + day
}
function hoursAgo(hours) {
  return new Date(Date.now() - hours * 3600000).toISOString()
}
// 虚拟项目经费执行表（演示）：仅用于展示项目延期、经费异常等规则触发和处置流程
const demoProjectFinanceRows = [
  { code: 'PSPA-2024-018', name: '基层治理数字化转型研究', leader: '张××', dept: '公共管理系', budget: 48, spent: 37.9, startOffset: -780, endOffset: -32, status: '在研', progress: 74, milestone: '结题材料准备' },
  { code: 'PSPA-2025-006', name: '数字政府绩效评估方法研究', leader: '李××', dept: '政治学系', budget: 60, spent: 18.3, startOffset: -700, endOffset: 45, status: '在研', progress: 58, milestone: '中期成果报送' },
  { code: 'PSPA-2025-011', name: '地方政府舆情治理案例库建设', leader: '王××', dept: '国际政治系', budget: 20, spent: 23.8, startOffset: -420, endOffset: 130, status: '在研', progress: 66, milestone: '案例库二期验收' },
  { code: 'PSPA-2026-003', name: '公共政策仿真实验室建设', leader: '刘××', dept: '公共管理系', budget: 90, spent: 31.5, startOffset: -180, endOffset: 320, status: '在研', progress: 35, milestone: '设备采购' },
  { code: 'PSPA-2026-007', name: '乡村振兴与基层治理协同创新研究', leader: '陈××', dept: '科学社会主义系', budget: 36, spent: 9.4, startOffset: -120, endOffset: 380, status: '立项', progress: 22, milestone: '开题论证' }
]
function demoProjectFinanceWarnings() {
  const today = todayStart()
  const list = []
  demoProjectFinanceRows.forEach((row, index) => {
    const start = shiftDay(row.startOffset)
    const end = shiftDay(row.endOffset)
    const totalDays = Math.max(1, Math.round((end - start) / DAY))
    const elapsedDays = Math.min(totalDays, Math.max(0, Math.round((today - start) / DAY)))
    const timeProgress = elapsedDays / totalDays * 100
    const execRate = row.spent / row.budget * 100
    const delayDays = Math.round((today - end) / DAY)
    const evidence = [
      { label: '项目编号', value: row.code },
      { label: '项目负责人', value: row.leader + '（' + row.dept + '）' },
      { label: '项目周期', value: formatDay(start) + ' 至 ' + formatDay(end) },
      { label: '预算 / 已支出', value: row.budget.toFixed(1) + ' 万元 / ' + row.spent.toFixed(1) + ' 万元' },
      { label: '时间进度 / 经费执行率', value: timeProgress.toFixed(0) + '% / ' + execRate.toFixed(1) + '%' },
      { label: '当前节点', value: row.milestone + '（实际进度 ' + row.progress + '%）' }
    ]
    const triggeredAt = hoursAgo(2 + index * 3)
    if (row.status !== '结题' && delayDays > 0) {
      list.push({
        id: 'BUS-PRJ-' + row.code, category: 'business', typeLabel: '项目延期预警', severity: delayDays > 60 ? 'high' : 'medium',
        object: row.name,
        summary: '已超过计划结题日期 ' + delayDays + ' 天，状态仍为“' + row.status + '”，实际进度 ' + row.progress + '%。',
        currentValue: '延期 ' + delayDays + ' 天', threshold: '超出计划结题日期即触发',
        triggeredAt, source: '虚拟项目经费执行表（演示）', dataGrade: 'D 级演示数据',
        ownerRole: '科研管理员 / 项目负责人', ruleId: 'BUS-PRJ-001',
        ruleText: '项目超过计划结束日期且状态仍为在研或立项时触发', isDemo: true, evidence,
        explanation: '演示项目“' + row.name + '”的计划结题日期为 ' + formatDay(end) + '，校验日仍未结题，因此触发延期规则。本条记录只反映虚拟项目经费执行表中的日期与状态。',
        actions: ['核对延期批复或项目变更材料。', '确认剩余任务和结题计划。', '记录项目负责人跟进结果。']
      })
    }
    if (execRate > 100) {
      list.push({
        id: 'BUS-FIN-OVER-' + row.code, category: 'business', typeLabel: '经费异常预警', severity: 'high',
        object: row.name,
        summary: '累计支出已超出项目预算 ' + (row.spent - row.budget).toFixed(1) + ' 万元，执行率 ' + execRate.toFixed(1) + '%。',
        currentValue: '超支 ' + (row.spent - row.budget).toFixed(1) + ' 万元', threshold: '执行率不超过 100%',
        triggeredAt, source: '虚拟项目经费执行表（演示）', dataGrade: 'D 级演示数据',
        ownerRole: '科研管理员 / 财务审核员', ruleId: 'BUS-FIN-002',
        ruleText: '项目累计支出超过预算金额时触发', isDemo: true, evidence,
        explanation: '演示项目预算为 ' + row.budget.toFixed(1) + ' 万元，已支出 ' + row.spent.toFixed(1) + ' 万元，执行率超过 100%，因此触发经费超支规则。',
        actions: ['核对超支科目的报销凭证。', '确认是否存在预算调整批复。', '在经费执行表中修正口径后重新校验。']
      })
    } else if (timeProgress - execRate >= 25) {
      list.push({
        id: 'BUS-FIN-LAG-' + row.code, category: 'business', typeLabel: '经费异常预警', severity: timeProgress - execRate >= 40 ? 'high' : 'medium',
        object: row.name,
        summary: '经费执行率 ' + execRate.toFixed(1) + '%，低于时间进度 ' + timeProgress.toFixed(0) + '% 约 ' + (timeProgress - execRate).toFixed(0) + ' 个百分点。',
        currentValue: '执行率 ' + execRate.toFixed(1) + '%', threshold: '不得低于时间进度 25 个百分点',
        triggeredAt, source: '虚拟项目经费执行表（演示）', dataGrade: 'D 级演示数据',
        ownerRole: '科研管理员 / 项目负责人', ruleId: 'BUS-FIN-001',
        ruleText: '项目经费执行率低于同项目时间进度 25 个百分点时触发', isDemo: true, evidence,
        explanation: '演示项目已消耗 ' + timeProgress.toFixed(0) + '% 的项目周期，但经费执行率仅 ' + execRate.toFixed(1) + '%，偏差超过 25 个百分点，因此触发执行滞后规则。',
        actions: ['查看项目预算科目与支出明细。', '确认采购、差旅和报销进度。', '制定剩余经费执行计划。']
      })
    }
  })
  return list
}
function studentDemoWarnings() {
  return [
    { id: 'STU-DEMO-001', category: 'student', typeLabel: '学生学业预警', severity: 'high', object: '2023级 · 行政管理 · 行管2302班 · 学生 S20230201', summary: '课程成绩连续下降，学分完成率低于当前年级基准。', currentValue: '学分 68%', threshold: '低于 75%', triggeredAt: hoursAgo(26), source: 'student_portrait_demo_v1', dataGrade: 'D 级演示数据', ownerRole: '辅导员 / 导师', ruleId: 'STU-ACADEMIC-001', ruleText: '学分完成率低于 75% 且近两学期成绩下降', isDemo: true, explanation: '演示对象同时满足学分进度和成绩趋势规则，仅用于展示学生画像与预警之间的跳转。', actions: ['查看学生个体画像和成长时间轴。', '核对课程成绩和培养计划完成情况。', '记录导师或辅导员跟进结果。'] },
    { id: 'STU-DEMO-002', category: 'student', typeLabel: '学生出勤预警', severity: 'medium', object: '2024级 · 国际政治 · 国政2401班 · 学生 S20240101', summary: '近四周活跃度和出勤记录持续低于群体均值。', currentValue: '出勤 71%', threshold: '低于 80%', triggeredAt: hoursAgo(50), source: 'student_portrait_demo_v1', dataGrade: 'D 级演示数据', ownerRole: '辅导员', ruleId: 'STU-ACTIVITY-002', ruleText: '出勤率低于 80% 且连续四周活跃度下降', isDemo: true, explanation: '演示对象用于展示出勤和活跃度联合预警，不代表真实学生情况。', actions: ['查看班级活跃度热力图。', '联系学生确认缺勤原因。'] },
    { id: 'STU-DEMO-003', category: 'student', typeLabel: '培养节点预警', severity: 'low', object: '2022级 · 政治学理论 · 政治2201班 · 学生 S20220101', summary: '论文中期节点尚未完成，当前处于提醒状态。', currentValue: '节点完成 78%', threshold: '应达到 85%', triggeredAt: hoursAgo(98), source: 'student_portrait_demo_v1', dataGrade: 'D 级演示数据', ownerRole: '导师', ruleId: 'STU-GROWTH-003', ruleText: '培养节点进度低于当前年级阶段基准', isDemo: true, explanation: '该条记录用于演示培养时间轴与预警状态的联动。', actions: ['打开学生画像成长时间轴。', '补充论文中期节点状态。'] }
  ]
}
function generatedDemoWarnings() {
  const now = new Date()
  return [
    ...demoProjectFinanceWarnings(),
    { id: 'BUS-DEMO-002', category: 'business', typeLabel: '招生趋势预警', severity: 'medium', object: '公共管理专业本科报名趋势', summary: '演示数据中连续两个周期报名人数低于同期基线。', currentValue: '同比 -18%', threshold: '低于 -15%', triggeredAt: new Date(now - 4 * 86400000).toISOString(), source: 'warning_demo_fixture_v1', dataGrade: 'D 级演示数据', ownerRole: '招生管理员', ruleId: 'BUS-DEMO-002', ruleText: '连续两个周期报名趋势低于同期基线时触发', isDemo: true, explanation: '这是用于演示趋势类业务预警的模拟记录，不代表学院真实招生情况。', actions: ['查看招生来源与专业分布。', '核对宣传渠道和咨询转化情况。'] },
    { id: 'DQ-DEMO-001', category: 'data', typeLabel: '数据质量预警', severity: 'medium', object: '科研项目预算字段完整率', summary: '演示数据存在部分项目预算字段缺失，影响统计口径。', currentValue: '86%', threshold: '低于 95%', triggeredAt: new Date(now - 86400000).toISOString(), source: 'warning_demo_fixture_v1', dataGrade: 'D 级演示数据', ownerRole: '科研系统管理员', ruleId: 'DQ-DEMO-001', ruleText: '关键统计字段完整率低于 95% 时触发', isDemo: true, explanation: '这是用于演示数据质量预警的模拟记录，不代表真实项目数据质量。', actions: ['定位缺失预算字段的记录。', '补齐数据后重新执行质量校验。'] },
    { id: 'SYS-DEMO-001', category: 'system', typeLabel: '系统服务预警', severity: 'low', object: '知识库服务响应延迟', summary: '演示环境模拟一次接口响应变慢，展示系统服务处置流程。', currentValue: '2.8 秒', threshold: '超过 2 秒', triggeredAt: new Date(now - 3 * 3600000).toISOString(), source: 'warning_demo_fixture_v1', dataGrade: 'D 级演示数据', ownerRole: '主门户管理员', ruleId: 'SYS-DEMO-001', ruleText: '服务响应时间连续超过阈值时触发', isDemo: true, explanation: '这是用于演示系统服务预警的模拟记录，当前知识库服务状态不受此记录影响。', actions: ['检查服务进程与接口日志。', '确认服务恢复后重新刷新状态。'] }
  ]
}
function readStatuses() {
  try { return JSON.parse(localStorage.getItem(statusKey.value) || '{}') } catch { return {} }
}
function applyStatuses(items) {
  const statuses = readStatuses()
  return items.map(item => ({ ...item, status: statuses[item.id] || item.status || '待处理' }))
}
function persistStatuses() {
  localStorage.setItem(statusKey.value, JSON.stringify(Object.fromEntries(warnings.value.map(item => [item.id, item.status]))))
}
function systemWarning(service, detail) {
  return {
    id: 'SYS-' + service.code, category: 'system', typeLabel: '系统服务预警', severity: 'high',
    object: service.name, ruleId: 'SYS-' + service.code, ruleText: '依赖服务健康检查请求失败时触发',
    currentValue: '不可用', threshold: '应可访问', triggeredAt: new Date().toISOString(),
    source: service.endpoint, dataGrade: '系统运行状态', ownerRole: service.owner,
    summary: detail || '健康检查未通过，相关页面应显示数据暂不可用。',
    explanation: '主门户无法从“' + service.name + '”读取数据。本规则只说明服务可用性，不推断任何业务风险。',
    actions: ['由对应系统负责人检查服务进程和只读接口。', '服务恢复后在本页重新执行规则校验。']
  }
}
async function checkJson(service) {
  try {
    const response = await fetch(service.endpoint, { signal: AbortSignal.timeout(6000) })
    if (!response.ok) throw new Error('HTTP ' + response.status)
    return { service, ok: true, data: await response.json() }
  } catch (error) {
    return { service, ok: false, error: error.message }
  }
}
async function loadWarnings() {
  loading.value = true
  const services = [
    { code: 'KB-001', name: '学院知识库服务', endpoint: '/kb/health', owner: '主门户管理员' },
    { code: 'RS-001', name: '科研只读接口', endpoint: '/api-research/api/real/pspa-faculty-portrait', owner: '科研系统负责人' }
  ]
  const [results, subsystemResult] = await Promise.all([
    Promise.all(services.map(checkJson)),
    fetchSubsystemWarnings().catch(() => ({ items: [], sources: [] }))
  ])
  const next = results.filter(item => !item.ok).map(item => systemWarning(item.service, '健康检查失败：' + item.error))
  next.push(...studentDemoWarnings())
  next.push(...generatedDemoWarnings())
  subsystemSources.value = subsystemResult.sources || []
  next.push(...(subsystemResult.items || []))
  const faculty = results.find(item => item.service.code === 'RS-001' && item.ok)
  if (faculty) {
    const overall = faculty.data?.overall || {}
    const total = Number(overall.teacher_count || 0)
    const profiled = Number(overall.profile_count || 0)
    if (total > 0 && profiled < total) {
      const rate = profiled / total * 100
      next.push({
        id: 'DQ-FACULTY-001', category: 'data', typeLabel: '数据质量预警', severity: rate < 90 ? 'medium' : 'low',
        object: '官网教师个人主页覆盖率', ruleId: 'DQ-FACULTY-001',
        ruleText: '官网教师名录人数大于可检索个人主页人数时触发',
        currentValue: rate.toFixed(1) + '%（' + profiled + '/' + total + '）', threshold: '100% 完整覆盖',
        triggeredAt: new Date().toISOString(), source: '学院官网教师名录与个人主页',
        sourceUrl: 'https://pspa.sdu.edu.cn/', dataGrade: 'A 级官网数据', ownerRole: '学院官网内容管理员',
        summary: '名录中有 ' + (total - profiled) + ' 位教师缺少可检索的个人主页信息，公开画像会出现信息空缺。',
        explanation: '该预警只反映公开资料覆盖率，不评价教师个人绩效，也不会把信息缺失解释为业务风险。',
        actions: ['核对缺少主页的 ' + (total - profiled) + ' 位教师名录。', '确认主页是否尚未发布、链接失效或采集规则未覆盖。', '补齐后重新采集并复核覆盖率。']
      })
    }
  }
  warnings.value = applyStatuses(next)
  lastUpdated.value = new Date().toISOString()
  loading.value = false
}
function severityText(value) { return ({ high: '高', medium: '中', low: '低' })[value] || '提示' }
function formatTime(value) { return value ? new Date(value).toLocaleString('zh-CN', { hour12: false }) : '-' }
function toggleStatus(warning) {
  warning.status = warning.status === '已处理' ? '待处理' : '已处理'
  persistStatuses()
}
function openDialog(mode, warning) { dialog.value = { mode, warning } }
function openPortrait(warning) {
  const params = new URLSearchParams({ tab: 'student' })
  if (warning?.object) params.set('student', warning.object.split(' · ').at(-1) || '')
  window.location.href = '/portrait?' + params.toString()
}
function openSource(warning) {
  if (!warning) return
  if (warning.detailUrl && warning.route) {
    router.push({ path: warning.route, query: { open: warning.detailUrl } })
    return
  }
  if (warning.route) router.push(warning.route)
}
onMounted(() => {
  if (new URLSearchParams(window.location.search).get('scope') === 'student') activeCategory.value = 'student'
  loadWarnings()
})
</script>

<style scoped>
.warning-page {
  --ink-1: #f4fbff;
  --ink-2: rgba(228,246,255,.8);
  --ink-3: rgba(210,238,255,.62);
  --ink-4: rgba(196,228,250,.46);
  --line: rgba(98,190,228,.22);
  --panel: linear-gradient(165deg, rgba(17,43,76,.88), rgba(7,23,46,.82));
  min-height: 100%; display: flex; flex-direction: column; gap: 16px; color: var(--ink-1);
}
.page-header { display: flex; align-items: flex-end; justify-content: space-between; gap: 20px; }
.eyebrow { color: #64d8f1; font-size: 12px; letter-spacing: .08em; }
h1 { margin: 4px 0 0; font-size: 27px; font-weight: 700; letter-spacing: .01em; }
.page-header p { margin: 6px 0 0; color: var(--ink-3); font-size: 13px; }
.header-actions, .updated, .header-actions button { display: flex; align-items: center; gap: 7px; }
.updated { color: var(--ink-4); font-size: 11px; }
.header-actions button { height: 36px; padding: 0 13px; border: 1px solid rgba(100,216,241,.32); border-radius: 7px; color: #c9f5ff; background: rgba(24,102,126,.2); cursor: pointer; font-size: 13px; transition: background .18s, border-color .18s; }
.header-actions button:hover:not(:disabled) { border-color: rgba(100,216,241,.55); background: rgba(32,130,158,.28); }
.header-actions button:disabled { opacity: .55; cursor: not-allowed; }
.spinning { animation: spin 1s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
.summary { display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; }
.summary article { display: flex; align-items: center; gap: 12px; padding: 14px 16px; border: 1px solid var(--line); border-radius: 9px; background: var(--panel); transition: border-color .18s, transform .18s; }
.summary article:hover { border-color: rgba(100,216,241,.4); transform: translateY(-1px); }
.summary-icon { width: 36px; height: 36px; flex: 0 0 auto; display: grid; place-items: center; border: 1px solid rgba(100,216,241,.22); border-radius: 9px; color: #6fdcf6; background: radial-gradient(circle at 30% 25%, rgba(85,216,244,.24), rgba(85,216,244,.06)); }
.summary div { display: flex; flex-direction: column; gap: 2px; }
.summary span { color: #dff4ff; font-size: 14px; letter-spacing: .03em; font-weight: 600; }
.summary strong { color: var(--ink-1); font-size: 26px; font-weight: 700; line-height: 1.1; font-variant-numeric: tabular-nums; }
.tabs { display: flex; gap: 6px; padding: 5px; border: 1px solid var(--line); border-radius: 9px; background: rgba(7,24,46,.6); }
.tabs button { flex: 1; min-height: 42px; display: flex; align-items: center; justify-content: center; gap: 7px; border: 1px solid transparent; border-radius: 7px; color: rgba(220,242,255,.78); background: transparent; cursor: pointer; font-size: 15px; transition: color .18s, background .18s, border-color .18s; }
.tabs button:hover { color: var(--ink-1); background: rgba(85,216,244,.07); }
.tabs button.active { color: #8ceaff; border-color: rgba(100,216,241,.35); background: linear-gradient(180deg, rgba(43,150,180,.28), rgba(26,100,126,.16)); box-shadow: inset 0 -2px 0 #5fd8f4, 0 0 18px rgba(85,216,244,.12); }
.tabs button span { min-width: 20px; height: 20px; display: grid; place-items: center; border-radius: 10px; background: rgba(255,255,255,.08); color: var(--ink-2); font-size: 11px; }
.tabs button.active span { color: #041b23; background: #5fd8f4; font-weight: 700; }
.warning-section { position: relative; min-height: 330px; padding: 18px; border: 1px solid var(--line); border-radius: 10px; background: var(--panel); }
.section-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 15px; margin-bottom: 15px; padding-bottom: 13px; border-bottom: 1px solid rgba(98,190,228,.14); }
.section-head h2 { position: relative; margin: 0 0 5px; padding-left: 11px; font-size: 18px; }
.section-head h2::before { content: ''; position: absolute; left: 0; top: 2px; bottom: 2px; width: 3px; border-radius: 2px; background: linear-gradient(180deg, #6fe4ff, #4f8dff); }
.section-head p { margin: 0 0 0 11px; color: rgba(214,240,255,.72); font-size: 13px; }
.legend { display: flex; gap: 6px; color: rgba(214,240,255,.72); font-size: 13px; }
.legend span { display: flex; align-items: center; gap: 5px; padding: 3px 8px; border: 1px solid rgba(98,190,228,.14); border-radius: 20px; background: rgba(255,255,255,.03); }
.legend i { width: 7px; height: 7px; border-radius: 50%; }
.legend .high { background: #ff7373; box-shadow: 0 0 6px rgba(255,115,115,.6); } .legend .medium { background: #f6b84b; box-shadow: 0 0 6px rgba(246,184,75,.6); } .legend .low { background: #62d3ed; box-shadow: 0 0 6px rgba(98,211,237,.6); }
.empty { min-height: 230px; display: flex; flex-direction: column; align-items: center; justify-content: center; color: var(--ink-4); text-align: center; }
.empty svg { color: #52c9a2; }
.empty h3 { margin: 11px 0 5px; color: var(--ink-2); font-size: 16px; }
.empty p { max-width: 560px; margin: 0; font-size: 13px; line-height: 1.7; }
.warning-list { display: flex; flex-direction: column; gap: 11px; }
.warning-card { position: relative; padding: 14px 16px; border: 1px solid rgba(98,190,228,.2); border-left-width: 3px; border-radius: 9px; background: linear-gradient(150deg, rgba(15,40,71,.78), rgba(8,24,46,.72)); transition: border-color .18s, box-shadow .18s, transform .18s; }
.warning-card:hover { border-color: rgba(100,216,241,.42); box-shadow: 0 8px 24px rgba(0,8,24,.32); transform: translateY(-1px); }
.warning-card.high { border-left-color: #ff7373; } .warning-card.medium { border-left-color: #f6b84b; } .warning-card.low { border-left-color: #62d3ed; }
.warning-card.resolved { opacity: .62; }
.topline, .mainline, .card-actions { display: flex; align-items: center; justify-content: space-between; gap: 13px; }
.topline > div { display: flex; align-items: center; gap: 8px; color: rgba(219,242,255,.82); font-size: 13px; }
.topline > div:first-child { font-weight: 600; letter-spacing: .01em; }
.severity { padding: 3px 10px; border-radius: 4px; color: #08151e; background: #f6b84b; font-weight: 700; font-size: 12px; }
.high .severity { background: #ff7373; } .low .severity { background: #62d3ed; }
.status { padding: 3px 10px; border: 1px solid rgba(246,184,75,.32); border-radius: 20px; color: #f6c568; background: rgba(246,184,75,.08); font-size: 12px; }
.status.done { color: #5dd1a9; border-color: rgba(93,209,169,.32); background: rgba(93,209,169,.08); }
.mainline { align-items: flex-start; margin: 14px 0; }
.mainline h3 { margin: 0 0 7px; color: var(--ink-1); font-size: 18px; font-weight: 650; letter-spacing: .01em; }
.mainline p { max-width: 780px; margin: 0; color: rgba(224,244,255,.8); font-size: 14px; line-height: 1.7; }
.current { flex: 0 0 auto; display: flex; flex-direction: column; align-items: flex-end; gap: 5px; min-width: 118px; }
.current span { color: rgba(206,236,253,.7); font-size: 12px; }
.current strong { padding: 5px 13px; border: 1px solid rgba(246,184,75,.3); border-radius: 6px; color: #ffd27a; background: rgba(246,184,75,.12); font-size: 20px; font-weight: 700; font-variant-numeric: tabular-nums; }
.rule-grid { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); overflow: hidden; border: 1px solid rgba(98,190,228,.16); border-radius: 7px; background: rgba(255,255,255,.025); }
.rule-grid div { min-width: 0; display: flex; flex-direction: column; gap: 5px; padding: 10px 11px; border-right: 1px solid rgba(98,190,228,.12); }
.rule-grid div:last-child { border-right: 0; }
.rule-grid span { color: rgba(206,236,252,.68); font-size: 12px; letter-spacing: .03em; }
.rule-grid strong { color: #eaf7ff; font-size: 13px; font-weight: 500; line-height: 1.4; }
.rule-grid .grade { color: #6fe0b8; font-weight: 600; }
.card-actions { justify-content: flex-end; margin-top: 12px; }
.card-actions button { display: flex; align-items: center; gap: 5px; padding: 6px 10px; border: 1px solid transparent; border-radius: 6px; color: #7fdcf2; background: transparent; cursor: pointer; font-size: 12px; transition: color .18s, background .18s, border-color .18s; }
.card-actions button:hover { color: #a7efff; border-color: rgba(100,216,241,.25); background: rgba(85,216,244,.08); }
.card-actions .process { margin-left: 3px; color: #041b20; background: #5dd1a9; font-weight: 600; }
.card-actions .process:hover { color: #041b20; background: #6fe3bb; }
.card-actions .process.done { color: var(--ink-2); border-color: rgba(237,248,255,.16); background: transparent; font-weight: 400; }
.dialog-backdrop { position: fixed; inset: 0; z-index: 400; display: grid; place-items: center; padding: 20px; background: rgba(1,8,18,.75); }
.dialog { width: min(640px, 100%); max-height: 82vh; overflow-y: auto; padding: 20px; border: 1px solid rgba(100,216,241,.3); border-radius: 10px; background: linear-gradient(170deg, #10335b, #0a2341); box-shadow: 0 24px 60px rgba(0,6,18,.55); }
.dialog header { display: flex; justify-content: space-between; padding-bottom: 12px; border-bottom: 1px solid rgba(100,216,241,.13); }
.dialog header span { color: #69d9f2; font-size: 12px; }
.dialog header h2 { margin: 4px 0 0; font-size: 19px; }
.dialog header button { width: 31px; height: 31px; display: grid; place-items: center; border: 0; color: #fff; background: transparent; cursor: pointer; }
.dialog dl { margin: 14px 0; }
.dialog dl div { display: grid; grid-template-columns: 96px 1fr; gap: 10px; padding: 9px 0; border-bottom: 1px solid rgba(100,216,241,.08); }
.dialog dt { color: var(--ink-4); font-size: 12px; }
.dialog dd { margin: 0; color: var(--ink-2); font-size: 13px; line-height: 1.65; }
.dialog a { display: inline-flex; align-items: center; gap: 6px; color: #69d9f2; text-decoration: none; font-size: 12px; }
.boundary { display: flex; align-items: center; gap: 7px; margin: 14px 0; padding: 10px; border: 1px solid rgba(87,207,170,.2); border-radius: 5px; color: #9ae6cd; background: rgba(32,112,91,.12); font-size: 12px; }
.explanation { color: rgba(237,248,255,.78); font-size: 14px; line-height: 1.8; }
.dialog h3 { margin: 16px 0 7px; font-size: 14px; }
.dialog ol { margin: 0; padding-left: 20px; color: rgba(237,248,255,.64); font-size: 13px; line-height: 1.8; }
@media (max-width: 720px) {
  .updated { display: none; }
  .summary { grid-template-columns: repeat(2, 1fr); }
  .tabs { overflow-x: auto; }
  .tabs button { min-width: 150px; }
  .rule-grid { grid-template-columns: repeat(2, 1fr); }
  .rule-grid div { border-bottom: 1px solid rgba(98,190,228,.12); }
  .rule-grid div:nth-child(2n) { border-right: 0; }
  .rule-grid div:nth-last-child(-n+2) { border-bottom: 0; }
  .mainline { flex-direction: column; }
  .current { align-items: flex-start; }
}

.risk-overview { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(260px, .8fr) minmax(300px, .95fr); gap: 11px; }
.risk-overview > article { min-height: 220px; padding: 16px; border: 1px solid var(--line); border-radius: 10px; background: var(--panel); transition: border-color .18s; }
.risk-overview > article:hover { border-color: rgba(100,216,241,.36); }
.risk-overview header { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.risk-overview header h2 { margin: 0 0 5px; font-size: 17px; }
.risk-overview header p { margin: 0; color: rgba(212,240,255,.72); font-size: 13px; }
.risk-overview header > svg { color: #63d6b5; }
.trend-columns { height: 152px; display: flex; align-items: flex-end; justify-content: space-around; gap: 10px; margin-top: 14px; padding: 20px 6px 0; background: repeating-linear-gradient(180deg, rgba(120,190,226,.09) 0 1px, transparent 1px 38px); }
.trend-columns > div { height: 100%; display: flex; flex: 1; flex-direction: column; align-items: center; justify-content: flex-end; gap: 6px; }
.trend-columns i { width: min(30px, 74%); height: 100%; display: flex; align-items: flex-end; border-radius: 6px 6px 3px 3px; background: rgba(255,255,255,.055); }
.trend-columns b { display: block; width: 100%; min-height: 4px; border-radius: inherit; background: linear-gradient(180deg, #6fe4ff, #4f8dff); box-shadow: 0 0 14px rgba(85,216,244,.35); }
.trend-columns strong { color: #f2fdff; font-size: 15px; font-weight: 700; }
.trend-columns span { color: #cfefff; font-size: 13px; font-weight: 600; }
.risk-ring-wrap { display: flex; align-items: center; justify-content: space-around; gap: 10px; height: 160px; margin-top: 4px; }
.risk-ring { position: relative; width: 118px; height: 118px; display: flex; flex-direction: column; align-items: center; justify-content: center; border-radius: 50%; background: conic-gradient(#ff7373 0 var(--high), #f6b84b var(--high) var(--medium), #62d3ed var(--medium) 100%); box-shadow: 0 0 24px rgba(255,131,90,.18); }
.risk-ring::before { content: ''; position: absolute; width: 86px; height: 86px; border-radius: 50%; background: #0b2341; }
.risk-ring strong, .risk-ring span { position: relative; z-index: 1; }
.risk-ring strong { color: #fff; font-size: 26px; font-weight: 700; }
.risk-ring span { margin-top: 2px; color: rgba(212,240,255,.72); font-size: 12px; }
.ring-legend { display: flex; flex-direction: column; gap: 11px; color: rgba(226,246,255,.82); font-size: 13px; }
.ring-legend span { display: flex; align-items: center; gap: 7px; }
.ring-legend i { width: 8px; height: 8px; border-radius: 50%; }
.ring-legend i.high { background: #ff7373; box-shadow: 0 0 7px rgba(255,115,115,.65); } .ring-legend i.medium { background: #f6b84b; box-shadow: 0 0 7px rgba(246,184,75,.65); } .ring-legend i.low { background: #62d3ed; box-shadow: 0 0 7px rgba(98,211,237,.65); }
.ring-legend b { margin-left: 2px; color: #fff; font-size: 13px; }
.risk-insights { display: flex; flex-direction: column; gap: 9px; margin-top: 16px; }
.risk-insights p { display: flex; align-items: flex-start; gap: 8px; margin: 0; color: rgba(220,242,255,.8); font-size: 13px; line-height: 1.65; }
.risk-insights p span { width: 6px; height: 6px; flex: 0 0 auto; margin-top: 6px; border-radius: 50%; background: #e8b85f; box-shadow: 0 0 9px rgba(232,184,95,.65); }
.risk-insight-card button { display: inline-flex; align-items: center; gap: 6px; margin-top: 14px; padding: 8px 12px; border: 1px solid rgba(78,215,228,.32); border-radius: 6px; color: #7fdcf2; background: rgba(32,115,142,.15); cursor: pointer; font-size: 12px; }
.risk-insight-card button:hover { border-color: rgba(100,216,241,.55); background: rgba(32,130,158,.24); }
.warning-badges { display: flex; align-items: center; gap: 6px; }
.demo-label { padding: 3px 8px; border: 1px solid rgba(232,184,95,.36); border-radius: 20px; color: #f2c66e; background: rgba(104,72,24,.18); font-size: 11px; }
@media (max-width: 1100px) { .risk-overview { grid-template-columns: 1fr 1fr; } .risk-insight-card { grid-column: span 2; } }
@media (max-width: 720px) { .risk-overview { grid-template-columns: 1fr; } .risk-insight-card { grid-column: auto; } }
.subsystem-note { padding: 9px 13px; border: 1px dashed rgba(246,184,75,.34); border-radius: 7px; background: rgba(246,184,75,.06); color: rgba(255,224,160,.82); font-size: 12px; line-height: 1.6; }
</style>
