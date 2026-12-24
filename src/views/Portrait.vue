<template>
  <div class="portrait-page">
    <header class="page-header">
      <div class="page-title">
        <h1>师生画像</h1>
        <span>{{ activeTab === 'teacher' ? '教师成果与能力分析' : '学生群体与个体画像分析' }}</span>
      </div>
      <div class="header-actions">
        <button v-if="activeTab === 'teacher'" class="header-refresh" title="刷新教师数据" @click="loadTeacherData"><RefreshCw :size="16" /></button>
        <nav class="page-tabs">
          <button v-for="tab in availableTabs" :key="tab.key" :class="{ active: activeTab === tab.key }" @click="activeTab = tab.key">
            <component :is="tab.icon" :size="17" />{{ tab.label }}
          </button>
        </nav>
      </div>
    </header>

    <section v-if="activeTab === 'teacher'" class="view-section">
      <template v-if="teacherView === 'public'">
        <div class="metric-grid">
          <MetricCard label="官网教师名录" :value="teacherMeta.teacher_count" unit="人" />
          <MetricCard label="可检索个人主页" :value="teacherMeta.profile_count" unit="人" />
          <MetricCard label="官网公开成果" :value="teacherMeta.achievement_count" unit="条" />
          <MetricCard label="官网论文题录" :value="teacherMeta.paper_count" unit="篇" />
        </div>

        <div class="teacher-workbench">
          <section class="panel directory-panel">
            <header class="panel-head"><div><h2>教师检索</h2><p>{{ filteredTeachers.length }} 人符合当前条件</p></div></header>
            <div class="filters">
              <label><Search :size="15" /><input v-model="teacherFilters.keyword" placeholder="搜索姓名或研究方向" /></label>
              <select v-model="teacherFilters.title"><option value="">全部职称</option><option v-for="item in titleOptions" :key="item" :value="item">{{ item }}</option></select>
              <select v-model="teacherFilters.dept"><option value="">全部院系</option><option v-for="item in deptOptions" :key="item" :value="item">{{ item }}</option></select>
            </div>
            <div class="teacher-list">
              <button v-for="teacher in filteredTeachers" :key="teacher.name" :class="{ active: selectedTeacher?.name === teacher.name }" @click="selectedTeacher = teacher">
                <span class="avatar"><UserRound :size="16" /></span>
                <span class="teacher-line"><strong>{{ teacher.name }}</strong><small>{{ teacher.title }} · {{ teacher.dept || '院系未标注' }}</small></span>
                <span class="profile-state" :class="{ missing: !teacher.has_profile }">{{ teacher.has_profile ? '有主页' : '待补充' }}</span>
              </button>
              <div v-if="!filteredTeachers.length" class="empty-small">没有匹配的教师</div>
            </div>
          </section>

          <div class="teacher-focus">
            <section class="panel detail-panel">
              <template v-if="selectedTeacher">
                <header class="teacher-detail-head">
                  <div class="detail-avatar"><UserRound :size="24" /></div>
                  <div><h2>{{ selectedTeacher.name }}</h2><p>{{ selectedTeacher.title }} · {{ selectedTeacher.dept || '院系未标注' }}</p></div>
                  <a v-if="selectedTeacher.url" :href="selectedTeacher.url" target="_blank" rel="noopener">官网主页 <ExternalLink :size="14" /></a>
                </header>
                <dl class="public-fields teacher-fields">
                  <div><dt>职称</dt><dd>{{ selectedTeacher.title || '官网未标注' }}</dd></div>
                  <div><dt>院系</dt><dd>{{ selectedTeacher.dept || '院系未标注' }}</dd></div>
                  <div><dt>个人主页</dt><dd>{{ selectedTeacher.has_profile ? '官网可检索' : '信息待补充' }}</dd></div>
                  <div><dt>公开成果</dt><dd>{{ selectedTeacher.url ? '请从官网个人主页核验' : '暂无可定位主页' }}</dd></div>
                  <div class="wide"><dt>研究方向</dt><dd>{{ selectedTeacher.research || '官网个人主页未公开研究方向' }}</dd></div>
                </dl>
              </template>
              <div v-else class="empty-detail compact"><UserRoundSearch :size="30" /><h3>请选择一位教师</h3><p>左侧检索后点击教师，这里汇总展示官网公开档案。</p></div>
            </section>

            <div class="teacher-focus-row">
              <section class="panel radar-panel">
                <header class="panel-head"><div><h2>教师指标结构</h2><p>{{ SCORE_YEAR }} 年度 · 全院平均 vs {{ selectedTeacher?.name || '当前教师' }}</p></div></header>
                <div ref="teacherRadarRef" class="teacher-radar"></div>
                <div class="map-note">点击目录或能力散点可切换教师指标结构。</div>
              </section>

              <section class="panel cross-system-panel">
                <header class="panel-head"><div><h2>跨系统数据聚合（按教师工号）</h2><p>以工号为唯一关联依据，聚合人事档案、科研摘要与教学数据</p></div></header>
                <template v-if="selectedTeacher">
                  <div class="cross-query-row">
                    <input
                      v-model="crossEmployeeInput"
                      class="cross-input"
                      placeholder="输入教师工号后查询（如 20190001）"
                      @keyup.enter="submitCrossEmployee"
                    />
                    <button class="cross-btn" @click="submitCrossEmployee">按工号查询</button>
                  </div>
                  <div v-if="crossCandidatesLoading" class="empty-small compact">正在检索科研系统教师候选…</div>
                  <div v-else-if="crossCandidates.length" class="cross-candidates">
                    <span class="cross-candidates-label">候选教师（点击确认工号，不自动按姓名匹配）：</span>
                    <button
                      v-for="item in crossCandidates"
                      :key="item.employeeNo"
                      class="cross-chip"
                      :class="{ active: item.employeeNo === crossEmployeeNo }"
                      @click="chooseCrossCandidate(item)"
                    >
                      {{ item.name }} · {{ item.employeeNo }} · {{ item.department || '院系未标注' }}
                    </button>
                  </div>
                  <div v-if="crossCandidateNote" class="map-note">{{ crossCandidateNote }}</div>

                  <div v-if="crossSystemLoading" class="empty-small compact">正在聚合人事 / 科研 / 教学数据…</div>
                  <template v-else-if="crossSystem">
                    <dl class="public-fields cross-fields">
                      <div class="wide">
                        <dt>科研摘要（{{ crossEmployeeNo }}）</dt>
                        <dd v-if="crossSystem.research">
                          {{ crossSystem.research.name || '—' }} · {{ crossSystem.research.department || '院系未标注' }}{{ crossSystem.research.title ? ' · ' + crossSystem.research.title : '' }}：
                          项目总量 {{ crossSystem.research.projectCount }} 项（在研 {{ crossSystem.research.ongoingProjects }}）、成果 {{ crossSystem.research.achievementCount }} 项、经费 {{ crossSystem.research.fundTotal }} 万元、总被引 {{ crossSystem.research.totalCitation }}、H 指数 {{ crossSystem.research.hIndex }}、科研合作 {{ crossSystem.research.cooperationCount }}
                        </dd>
                        <dd v-else-if="crossResearchSource && !crossResearchSource.ok">科研接口暂不可用：{{ crossResearchSource.error }}</dd>
                        <dd v-else>未找到该工号对应的科研教师（不按姓名自动匹配）</dd>
                      </div>
                      <div class="wide">
                        <dt>人事档案</dt>
                        <dd v-if="crossSystem.hr">{{ crossSystem.hr.name }} · 工号 {{ crossSystem.hr.employeeNo || '—' }} · {{ crossSystem.hr.dept || '院系未标注' }}{{ crossSystem.hr.title ? ' · ' + crossSystem.hr.title : '' }}</dd>
                        <dd v-else>暂无数据</dd>
                      </div>
                      <div class="wide">
                        <dt>教学数据</dt>
                        <dd v-if="crossSystem.teaching.length">
                          <span v-for="item in crossSystem.teaching" :key="item.id">教学教师 · {{ item.name }}{{ item.teacherNo ? '（工号 ' + item.teacherNo + '）' : '' }}{{ item.college ? ' · ' + item.college : '' }}</span>
                        </dd>
                        <dd v-else>暂无数据</dd>
                      </div>
                    </dl>
                    <div v-if="crossSystemUnavailable.length" class="map-note">
                      来源暂不可用：{{ crossSystemUnavailable.map(source => `${source.label}（${source.error}）`).join('；') }}
                    </div>
                  </template>
                  <div v-else-if="!crossCandidatesLoading" class="cross-idle">点击上方候选工号或手动输入工号，聚合同一教师的人事档案、科研摘要与教学数据。</div>
                </template>
                <div v-else class="empty-small compact">请先在左侧检索并选择一位教师，再按工号聚合多系统数据。</div>
              </section>
            </div>
          </div>
        </div>

        <div class="visual-overview">
          <section class="panel origin-panel">
            <header class="panel-head">
              <div><h2>教师培养经历分布</h2><p>全球培养院校 → 山东大学 · {{ teacherOriginData.length }} 所</p></div>
            </header>
            <div ref="originMapRef" class="origin-map"></div>
            <div class="map-meta"><span>培养经历记录 <strong>{{ teacherOriginTotal }}</strong> 条</span><span>覆盖区域 <strong>{{ originRegions.length }}</strong> 个</span><span>点位含义：学校与记录人数</span></div>
          </section>
          <section class="panel teacher-signal-panel">
            <header class="panel-head"><div><h2>教师能力分布</h2><p>{{ SCORE_YEAR }} 年度教学与科研表现</p></div></header>
            <div ref="teacherScatterRef" class="teacher-scatter"></div>
            <div class="analysis-callout"><Sparkles :size="15" /><span><strong>教师画像分析</strong>{{ teacherInsight }}</span></div>
          </section>
        </div>

        <div class="teacher-insights-grid">
          <section class="panel trend-panel">
            <header class="panel-head trend-head">
              <div><h2>公开成果走势</h2><p>官网成果按公开日期聚合</p></div>
              <div class="trend-summary"><strong>{{ teacherMeta.achievement_count || '--' }}</strong><span>累计公开成果</span></div>
            </header>
            <div ref="achievementChartRef" class="achievement-chart"></div>
          </section>

          <section class="panel title-panel">
            <header class="panel-head"><div><h2>官网职称构成</h2><p>按官网教师名录聚合</p></div></header>
            <div class="title-bars">
              <div v-for="item in teacherMeta.titles || []" :key="item.name">
                <span>{{ item.name }}</span>
                <div><i :style="{ width: titlePercent(item.value) + '%' }"></i></div>
                <strong>{{ item.value }} 人</strong>
              </div>
            </div>
          </section>

          <section class="panel keyword-panel">
            <header class="panel-head">
              <div><h2>研究关键词云</h2><p>官网论文题录关键词聚合 · 字号与颜色代表热度层级</p></div>
              <span class="keyword-count">TOP {{ keywordItems.length }}</span>
            </header>
            <div v-show="!keywordFallback && keywordItems.length" ref="keywordCloudRef" class="keyword-cloud-chart"></div>
            <div v-if="keywordFallback && keywordItems.length" class="keyword-cloud">
              <span v-for="item in keywordItems.slice(0, 24)" :key="item.name" :style="{ '--weight': Math.max(0.72, Math.min(1.55, Number(item.value || 1) / 3)) }">{{ item.name }} <em>{{ item.value }}</em></span>
            </div>
            <span v-if="!keywordItems.length" class="keyword-empty">接口未返回关键词</span>
          </section>
        </div>
      </template>

    </section>

    <section v-else class="view-section student-view">
      <section class="panel student-filter-panel">
        <header class="student-filter-head">
          <div><strong>画像筛选</strong></div>
          <button class="filter-reset" @click="resetStudentFilters"><RotateCcw :size="14" />重置</button>
        </header>
        <div class="student-filters">
          <label><span>年级</span><select v-model="studentFilters.grade"><option value="">全部年级</option><option v-for="item in gradeOptions" :key="item" :value="item">{{ item }}</option></select></label>
          <label><span>专业</span><select v-model="studentFilters.major"><option value="">全部专业</option><option v-for="item in majorOptions" :key="item" :value="item">{{ item }}</option></select></label>
          <label><span>培养层次</span><select v-model="studentFilters.level"><option value="">全部层次</option><option>本科生</option><option>硕士研究生</option><option>博士研究生</option></select></label>
          <button @click="loadStudentAggregate"><Search :size="16" />更新画像</button>
        </div>
      </section>

      <div v-if="studentLoading" class="student-empty"><LoaderCircle :size="31" class="spinning" /><p>正在生成聚合演示画像</p></div>
      <template v-else>
        <div class="metric-grid student-metrics">
          <article class="student-metric blue"><span class="metric-icon"><UsersRound :size="18" /></span><div><small>聚合学生</small><strong>{{ studentData.totalStudents.toLocaleString() }}<i>人</i></strong><em>{{ studentCondition }}</em></div></article>
          <article class="student-metric cyan"><span class="metric-icon"><BookOpenCheck :size="18" /></span><div><small>课程完成率</small><strong>{{ courseCompletion }}<i>%</i></strong><em>较上期 {{ studentDelta.course > 0 ? '+' : '' }}{{ studentDelta.course }}%</em></div></article>
          <article class="student-metric green"><span class="metric-icon"><Award :size="18" /></span><div><small>奖助覆盖率</small><strong>{{ studentData.awardRate }}<i>%</i></strong><em>{{ studentRiskCounts.excellent }} 人表现突出</em></div></article>
          <article class="student-metric amber"><span class="metric-icon"><AlertTriangle :size="18" /></span><div><small>需关注学生</small><strong>{{ studentRiskCounts.attention }}<i>人</i></strong><em>其中 {{ studentRiskCounts.risk }} 人为延期风险</em></div></article>
        </div>

        <div class="student-analytics-grid">
          <section class="panel student-structure-panel">
            <header class="panel-head"><div><h2>培养层次 · 专业 · 年级结构</h2><p>节点宽度表示学生规模，悬停可查看具体人数</p></div></header>
            <div ref="studentStructureRef" class="student-structure-chart"></div>
          </section>
          <section class="panel student-chart-panel trend-chart-panel">
            <header class="panel-head"><div><h2>学生发展趋势</h2><p>近六个学期的课程与培养完成率走势</p></div></header>
            <div ref="studentTrendRef" class="student-trend-chart"></div>
          </section>

          <section class="panel student-chart-panel radar-chart-panel">
            <header class="panel-head"><div><h2>综合发展雷达</h2><p>五项群体指标归一化展示</p></div></header>
            <div ref="studentRadarRef" class="student-radar-chart"></div>
          </section>

          <section class="panel student-progress-panel">
            <header class="panel-head"><div><h2>培养与学业状态</h2><p>当前筛选条件的聚合进度</p></div><CircleGauge :size="18" /></header>
            <div class="progress-list">
              <div><span>培养计划完成率</span><strong>{{ studentData.trainingCompletionRate }}%</strong><i><b :style="{ width: studentData.trainingCompletionRate + '%' }"></b></i></div>
              <div><span>学位流程进度</span><strong>{{ studentData.degreeProgressRate }}%</strong><i><b :style="{ width: studentData.degreeProgressRate + '%' }"></b></i></div>
              <div><span>活动参与率</span><strong>{{ studentData.activityRate }}%</strong><i><b :style="{ width: studentData.activityRate + '%' }"></b></i></div>
            </div>
            <div class="status-distribution">
              <div class="status-title"><span>学业状态分布</span></div>
              <div v-for="item in studentStatusData" :key="item.label" class="status-row" :class="item.tone"><span>{{ item.label }}</span><i><b :style="{ width: item.value + '%' }"></b></i><strong>{{ item.value }}%</strong></div>
            </div>
          </section>

          <section class="panel major-distribution-panel">
            <header class="panel-head"><div><h2>专业规模分布</h2><p>当前年级与培养层次下的专业构成</p></div><TrendingUp :size="18" /></header>
            <div class="major-bars">
              <div v-for="item in studentMajorDistribution" :key="item.name">
                <span>{{ item.name }}</span><i><b :style="{ width: majorDistributionPercent(item.value) + '%' }"></b></i><strong>{{ item.value }} 人</strong>
              </div>
            </div>
            <div class="demo-insight"><Sparkles :size="15" /><span><strong>智能洞察</strong>{{ studentInsight }}</span></div>
          </section>

          <section class="panel student-chart-panel heatmap-panel">
            <header class="panel-head"><div><h2>学生活跃度热力图</h2><p>按周次观察课程、活动和培养记录的活跃变化</p></div></header>
            <div ref="studentHeatmapRef" class="student-heatmap-chart"></div>
          </section>

          <section class="panel student-chart-panel boxplot-panel">
            <header class="panel-head"><div><h2>专业课程完成率分布</h2><p>按当前筛选下「年级 × 专业 × 层次」聚合单元计算中位数与四分位区间</p></div></header>
            <div ref="studentBoxRef" class="student-box-chart"></div>
          </section>
        </div>

        <section class="student-detail-grid">
          <section class="panel student-profiles-panel">
            <header class="panel-head"><div><h2>学生画像卡</h2><p>当前筛选范围内的年级、专业、班级和个体样本</p></div></header>
            <div class="student-profile-cards">
              <button v-for="student in studentProfileCards" :key="student.id" class="student-profile-card" @click="selectedStudent = student">
                <span class="profile-avatar">{{ student.name.slice(0, 1) }}</span>
                <span class="profile-copy"><strong>{{ student.name }}</strong><small>{{ student.grade }} · {{ student.major }}</small><small>{{ student.className }}</small></span>
                <span class="profile-score"><b>{{ student.gpa }}</b><em :class="student.riskLevel">{{ student.riskLabel }}</em></span>
              </button>
            </div>
          </section>
          <section class="panel student-insight-panel">
            <header class="panel-head"><div><h2>学生画像分析</h2><p>基于当前筛选条件自动计算，不替代正式学业认定</p></div><Sparkles :size="18" /></header>
            <div class="insight-stack">
              <p v-for="item in studentAnalysisItems" :key="item"><span></span>{{ item }}</p>
            </div>
            <button class="warning-link" @click="openStudentWarnings"><AlertTriangle :size="15" />查看当前筛选范围预警</button>
          </section>
        </section>

        <section class="panel comparison-panel">
          <header class="panel-head"><div><h2>年级专业聚合明细</h2><p>{{ studentRows.length }} 个聚合单元 · 更新于 {{ studentUpdatedAt }}</p></div></header>
          <div class="table-wrap">
            <table>
              <thead><tr><th>年级</th><th>专业</th><th>培养层次</th><th>人数</th><th>课程完成率</th><th>培养完成率</th><th>奖助覆盖率</th><th>需关注</th></tr></thead>
              <tbody><tr v-for="row in studentRows" :key="row.id"><td>{{ row.grade }}</td><td>{{ row.major }}</td><td><span class="level-pill">{{ row.level }}</span></td><td>{{ row.totalStudents }}</td><td>{{ row.courseCompletionRate }}%</td><td>{{ row.trainingCompletionRate }}%</td><td>{{ row.awardRate }}%</td><td><span class="attention-value">{{ row.attentionCount }} 人</span></td></tr></tbody>
            </table>
          </div>
        </section>

        <div v-if="selectedStudent" class="student-drawer-backdrop" @click.self="selectedStudent = null">
          <aside class="student-drawer">
            <button class="drawer-close" title="关闭" @click="selectedStudent = null">×</button>
            <span class="eyebrow">个体学生画像</span>
            <h2>{{ selectedStudent.name }}</h2>
            <p>{{ selectedStudent.grade }} · {{ selectedStudent.major }} · {{ selectedStudent.className }}</p>
            <div class="drawer-metrics"><div><strong>{{ selectedStudent.gpa }}</strong><span>综合成绩</span></div><div><strong>{{ selectedStudent.credits }}%</strong><span>学分完成</span></div><div><strong>{{ selectedStudent.attendance }}%</strong><span>出勤率</span></div></div>
            <div class="drawer-status" :class="selectedStudent.riskLevel"><AlertTriangle :size="15" />{{ selectedStudent.riskLabel }} · {{ selectedStudent.riskReason }}</div>
            <h3>成长时间轴</h3>
            <ol class="growth-timeline"><li v-for="event in selectedStudent.events" :key="event.date"><b>{{ event.date }}</b><span>{{ event.title }}</span><small>{{ event.desc }}</small></li></ol>
          </aside>
        </div>
      </template>
    </section>
  </div>
</template>

<script setup>
import { computed, defineComponent, h, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  AlertTriangle, Award, BookOpenCheck, CircleGauge, Database, ExternalLink,
  GraduationCap, LoaderCircle, RefreshCw, RotateCcw, Search, ShieldCheck,
  Sparkles, TrendingUp, UserRound, UserRoundSearch, UsersRound
} from '@lucide/vue'
import { useAuthStore } from '../stores/auth'
import { fetchTeacherPortrait, fetchTeacherCandidates } from '../services/portraitService'
import { teacherOriginData, teacherOriginTotal } from '../data/teacherOrigins'
import teacherScoreDemo from '../../data/portrait_demo/teacher_score_2026_demo.json'

// 图表统一视觉：与综合概览、智能预警保持同一深蓝 / 青色体系
const CHART_TEXT = 'rgba(226,244,255,.62)'
const CHART_AXIS = 'rgba(120,190,226,.24)'
const CHART_SPLIT = 'rgba(120,190,226,.12)'
const CHART_TOOLTIP = {
  backgroundColor: 'rgba(6,26,50,.95)',
  borderColor: 'rgba(100,216,241,.3)',
  borderWidth: 1,
  textStyle: { color: '#e9f6ff', fontSize: 12 },
  extraCssText: 'box-shadow:0 10px 28px rgba(0,8,24,.45);'
}
// 多色极光配色：避免整页单一青色
const VIZ_PALETTE = ['#22d3ee', '#60a5fa', '#a78bfa', '#f472b6', '#34d399', '#fbbf24', '#fb923c', '#f87171']
const VIZ_BAR_PAIRS = [
  ['#22d3ee', '#3b82f6'],
  ['#60a5fa', '#8b5cf6'],
  ['#a78bfa', '#f472b6'],
  ['#34d399', '#22d3ee'],
  ['#fbbf24', '#fb7185']
]
const VIZ_REGION_COLORS = {
  Asia: '#22d3ee',
  Europe: '#a78bfa',
  'North America': '#34d399',
  Oceania: '#fbbf24',
  Africa: '#fb7185',
  'South America': '#fb923c'
}
const VIZ_BOX_STYLES = [
  { color: 'rgba(34,211,238,.22)', borderColor: '#22d3ee' },
  { color: 'rgba(167,139,250,.22)', borderColor: '#a78bfa' },
  { color: 'rgba(52,211,153,.22)', borderColor: '#34d399' },
  { color: 'rgba(251,191,36,.22)', borderColor: '#fbbf24' },
  { color: 'rgba(251,113,133,.22)', borderColor: '#fb7185' }
]

const MetricCard = defineComponent({
  props: { label: String, value: [String, Number], unit: String, note: String },
  setup(props) {
    return () => h('article', { class: 'metric-card' }, [
      h('span', props.label),
      h('div', [h('strong', props.value ?? '--'), props.unit ? h('i', props.unit) : null]),
      props.note ? h('small', props.note) : null
    ])
  }
})

const authStore = useAuthStore()
const teacherRoles = ['dean', 'admin', 'ky', 'rs']
const studentRoles = ['dean', 'admin', 'jw', 'yjs', 'student']
const availableTabs = computed(() => {
  const result = []
  if (teacherRoles.includes(authStore.currentRole)) result.push({ key: 'teacher', label: '教师画像', icon: UsersRound })
  if (studentRoles.includes(authStore.currentRole)) result.push({ key: 'student', label: '学生聚合画像', icon: GraduationCap })
  return result
})
const requestedTab = new URLSearchParams(window.location.search).get('tab')
const activeTab = ref(requestedTab === 'student' && studentRoles.includes(authStore.currentRole) ? 'student' : (teacherRoles.includes(authStore.currentRole) ? 'teacher' : 'student'))

const teacherView = ref('public')
const teacherLoading = ref(false)
const teacherError = ref('')
const teacherMeta = ref({})
const teachers = ref([])
const selectedTeacher = ref(null)
const crossEmployeeInput = ref('')
const crossEmployeeNo = ref('')
const crossCandidates = ref([])
const crossCandidatesLoading = ref(false)
const crossCandidateNote = ref('')
const crossSystem = ref(null)
const crossSystemLoading = ref(false)
const crossSystemSources = ref([])
let crossSystemSeq = 0
let crossCandidatesSeq = 0
const crossSystemUnavailable = computed(() => crossSystemSources.value.filter(source => !source.ok))
const crossResearchSource = computed(() => crossSystemSources.value.find(source => source.key === 'research') || null)
const teacherFilters = ref({ keyword: '', title: '', dept: '' })
const originMapRef = ref(null)
let originMapChart = null
const teacherRadarRef = ref(null)
let teacherRadarChart = null
const teacherScatterRef = ref(null)
let teacherScatterChart = null
const achievementChartRef = ref(null)
let achievementChart = null
const keywordCloudRef = ref(null)
let keywordCloudChart = null
const keywordFallback = ref(false)
const keywordItems = computed(() => (teacherMeta.value.paper_keywords || [])
  .filter(item => Number(item.value) > 0)
  .slice(0, 36))
const originMapData = teacherOriginData
const originRegions = computed(() => [...new Set(originMapData.map(item => item.region))])
const titleOptions = computed(() => [...new Set(teachers.value.map(item => item.title).filter(Boolean))])
const deptOptions = computed(() => [...new Set(teachers.value.map(item => item.dept).filter(Boolean))])
const filteredTeachers = computed(() => {
  const keyword = teacherFilters.value.keyword.trim().toLowerCase()
  return teachers.value.filter(item => {
    if (teacherFilters.value.title && item.title !== teacherFilters.value.title) return false
    if (teacherFilters.value.dept && item.dept !== teacherFilters.value.dept) return false
    return !keyword || (item.name + ' ' + item.research).toLowerCase().includes(keyword)
  })
})
const achievementTrend = computed(() => teacherMeta.value.achievement_year || [])

// 2026 演示评分存放在门户自己的 data/portrait_demo，不写入四个独立子系统的数据库
const SCORE_YEAR = teacherScoreDemo.year || 2026
const demoScoreMap = new Map((teacherScoreDemo.scores || []).map(item => [item.name, item]))
const SCORE_KEYS = ['course', 'paper', 'research', 'partjob', 'award', 'eduachievement']
function projectScore(score, name = '') {
  if (!score) return null
  let seed = 0
  for (let i = 0; i < name.length; i += 1) seed = (seed * 31 + name.charCodeAt(i)) % 97
  const factor = 1.03 + (seed % 7) * 0.012
  const result = { year: SCORE_YEAR }
  SCORE_KEYS.forEach(key => {
    result[key] = Math.round(Number(score[key] || 0) * factor * 100) / 100
  })
  return result
}
const portraitScores = computed(() => new Map(
  teachers.value
    .filter(item => demoScoreMap.has(item.name) || item.score)
    .map(item => [item.name, demoScoreMap.get(item.name) || projectScore(item.score, item.name)])
))
const portraitScoreMax = computed(() => {
  const rows = [...portraitScores.value.values()]
  const max = {}
  SCORE_KEYS.forEach(key => {
    max[key] = Math.max(1, ...rows.map(item => Number(item[key] || 0)))
  })
  return max
})
const portraitScoreAvg = computed(() => {
  const rows = [...portraitScores.value.values()]
  const avg = {}
  SCORE_KEYS.forEach(key => {
    avg[key] = rows.length ? rows.reduce((sum, item) => sum + Number(item[key] || 0), 0) / rows.length : 0
  })
  return avg
})
function scorePercent(score) {
  const max = portraitScoreMax.value
  return SCORE_KEYS.map(key => {
    const maxValue = Number(max[key] || 0)
    return maxValue ? Math.round(Number(score[key] || 0) / maxValue * 100) : 0
  })
}

async function fetchJson(url) {
  const response = await fetch(url)
  if (!response.ok) throw new Error('HTTP ' + response.status)
  return response.json()
}
async function loadTeacherData() {
  teacherLoading.value = true
  teacherError.value = ''
  try {
    const data = await fetchJson('/api-research/api/real/pspa-faculty-portrait')
    teacherMeta.value = data.overall || {}
    teachers.value = data.faculty || []
    if (!selectedTeacher.value && teachers.value.length) selectedTeacher.value = teachers.value[0]
    await nextTick()
    renderOriginMap()
    renderTeacherRadar()
    renderTeacherScatter()
    renderAchievementChart()
    renderKeywordCloud()
  } catch (error) {
    teacherError.value = '接口未启动或请求失败：' + error.message
    teacherMeta.value = {}
    teachers.value = []
    selectedTeacher.value = null
  } finally {
    teacherLoading.value = false
  }
}
watch(selectedTeacher, (teacher) => {
  if (activeTab.value !== 'teacher') return
  renderTeacherRadar()
  renderTeacherScatter()
  loadCrossCandidates(teacher)
})

async function loadCrossCandidates(teacher) {
  const seq = ++crossCandidatesSeq
  crossCandidates.value = []
  crossCandidateNote.value = ''
  crossCandidatesLoading.value = false
  crossEmployeeInput.value = ''
  crossEmployeeNo.value = ''
  crossSystem.value = null
  crossSystemSources.value = []
  crossSystemLoading.value = false
  if (!teacher) return
  crossCandidatesLoading.value = true
  const result = await fetchTeacherCandidates(teacher.name)
  if (seq !== crossCandidatesSeq) return
  crossCandidatesLoading.value = false
  if (!result.ok) {
    crossCandidateNote.value = '科研教师目录暂不可用：' + result.error + '（可手动输入工号查询）'
    return
  }
  crossCandidates.value = result.items.slice(0, 6)
  if (!result.items.length) {
    crossCandidateNote.value = '科研系统中未找到该姓名教师，请手动输入教师工号查询。'
  } else {
    crossCandidateNote.value = '请点击候选教师确认工号后再查询，不按姓名自动关联。'
  }
}

function chooseCrossCandidate(candidate) {
  if (!candidate || !candidate.employeeNo) return
  crossEmployeeInput.value = candidate.employeeNo
  queryCrossSystem(candidate.employeeNo)
}

function submitCrossEmployee() {
  queryCrossSystem(crossEmployeeInput.value)
}

async function queryCrossSystem(employeeNo) {
  const no = String(employeeNo || '').trim()
  if (!no) return
  const seq = ++crossSystemSeq
  crossEmployeeNo.value = no
  crossSystemLoading.value = true
  crossSystem.value = null
  try {
    const result = await fetchTeacherPortrait({ employeeNo: no })
    if (seq !== crossSystemSeq) return
    crossSystem.value = result
    crossSystemSources.value = result.sources || []
  } catch (error) {
    if (seq !== crossSystemSeq) return
    crossSystem.value = null
    crossSystemSources.value = [{ key: 'all', label: '画像聚合接口', ok: false, error: '请求失败' }]
  } finally {
    if (seq === crossSystemSeq) crossSystemLoading.value = false
  }
}
function titlePercent(value) {
  const max = Math.max(1, ...(teacherMeta.value.titles || []).map(item => item.value))
  return Math.round(Number(value || 0) / max * 100)
}
function renderOriginMap() {
  if (!originMapRef.value || !window.echarts) return
  if (!window.echarts.getMap('world')) return
  originMapChart?.dispose()
  originMapChart = window.echarts.init(originMapRef.value)
  const hub = [117.019, 36.6685]
  const routeData = originMapData
    .filter(item => item.name !== '山东大学')
    .sort((a, b) => b.value - a.value)
    .map(item => ({ name: item.name, value: item.value, coords: [item.coordinates, hub] }))
  const originPoints = originMapData.map(item => {
    const color = VIZ_REGION_COLORS[item.region] || '#22d3ee'
    return {
      name: item.name,
      value: [...item.coordinates, item.value],
      region: item.region,
      itemStyle: { color, shadowBlur: 9, shadowColor: `${color}88` }
    }
  })
  const coloredRoutes = routeData.map((item, index) => ({
    ...item,
    lineStyle: { color: VIZ_PALETTE[index % VIZ_PALETTE.length], width: 1.5, opacity: .62 }
  }))
  originMapChart.setOption({
    animationDuration: 900,
    animationEasing: 'cubicOut',
    backgroundColor: 'transparent',
    tooltip: {
      ...CHART_TOOLTIP, padding: [10, 12],
      formatter: params => `${params.name || '培养经历网络'}<br/><span style="color:#7dd3fc">培养经历记录</span>：${params.value?.[2] ?? params.value ?? 0} 条`
    },
    geo: {
      map: 'world', roam: false, zoom: 1.18, center: [18, 24], silent: true,
      itemStyle: { areaColor: 'rgba(16,44,86,.9)', borderColor: 'rgba(129,180,248,.34)', borderWidth: .8, shadowColor: 'rgba(56,189,248,.15)', shadowBlur: 10 },
      emphasis: { label: { show: false }, itemStyle: { areaColor: 'rgba(44,86,150,.96)', borderColor: '#7dd3fc' } }
    },
    series: [
      {
        type: 'lines', coordinateSystem: 'geo', zlevel: 1, silent: true,
        lineStyle: { color: '#6366f1', width: 3.4, opacity: .16, curveness: .22 },
        data: routeData
      },
      {
        type: 'lines', coordinateSystem: 'geo', zlevel: 2,
        effect: { show: true, period: 4.6, trailLength: .28, symbol: 'arrow', symbolSize: 5, color: '#c4b5fd' },
        lineStyle: { color: '#60a5fa', width: 1.3, opacity: .5, curveness: .22 },
        data: coloredRoutes
      },
      {
        type: 'effectScatter', coordinateSystem: 'geo', zlevel: 3,
        rippleEffect: { period: 4, scale: 3.4, brushType: 'stroke' }, symbolSize: 20,
        data: [{ name: '山东大学政治学与公共管理学院', value: [...hub, teacherOriginTotal] }],
        itemStyle: { color: '#fbbf24', shadowBlur: 16, shadowColor: 'rgba(251,191,36,.65)' },
        label: {
          show: true, formatter: '山东大学', position: 'right', distance: 8,
          color: '#ffe6a8', fontSize: 12, fontWeight: 600,
          backgroundColor: 'rgba(9,32,56,.72)', borderColor: 'rgba(251,191,36,.45)', borderWidth: 1,
          borderRadius: 4, padding: [3, 7]
        }
      },
      {
        type: 'effectScatter', coordinateSystem: 'geo', zlevel: 3,
        rippleEffect: { period: 4.4, scale: 2.8, brushType: 'stroke' },
        symbolSize: value => Math.max(5, Math.min(18, Math.sqrt(value[2]) * 3.8)),
        data: originPoints,
        itemStyle: { color: '#65dcf6', shadowBlur: 8, shadowColor: 'rgba(85,216,244,.4)' },
        emphasis: { scale: 1.6, itemStyle: { color: '#ffffff' } }
      }
    ]
  })
}
function renderTeacherScatter() {
  if (!teacherScatterRef.value || !window.echarts) return
  teacherScatterChart?.dispose()
  teacherScatterChart = window.echarts.init(teacherScatterRef.value)
  const selectedName = selectedTeacher.value?.name
  const max = portraitScoreMax.value
  const scatterBands = ['#60a5fa', '#22d3ee', '#34d399', '#fbbf24', '#fb7185']
  const rows = teachers.value.filter(item => portraitScores.value.has(item.name)).map(item => {
    const score = portraitScores.value.get(item.name)
    const teaching = Number(max.course || 0) ? Number(score.course || 0) / Number(max.course) * 100 : 0
    const research = Number(max.research || 0) ? Number(score.research || 0) / Number(max.research) * 100 : 0
    const active = item.name === selectedName
    const band = Math.min(4, Math.max(0, Math.floor((teaching + research) / 200 * 5)))
    const tone = active ? '#ffffff' : scatterBands[band]
    return {
      name: item.name,
      value: [Math.round(teaching), Math.round(research), Math.max(8, Number(item.project?.project_count || 0) * 5 + Number(item.award?.count || 0) * 3)],
      itemStyle: {
        color: tone,
        opacity: active ? 1 : .86,
        borderColor: active ? '#fbbf24' : `${tone}88`,
        borderWidth: active ? 2.5 : 1,
        shadowBlur: active ? 18 : 9,
        shadowColor: active ? 'rgba(251,191,36,.7)' : `${tone}77`
      }
    }
  })
  teacherScatterChart.setOption({
    animationDuration: 700,
    grid: { left: 48, right: 20, top: 22, bottom: 42 },
    tooltip: { ...CHART_TOOLTIP, trigger: 'item', formatter: p => `${p.data.name}<br/>教学表现：${p.value[0]}<br/>科研表现：${p.value[1]}<br/>成果规模：${p.value[2]}` },
    xAxis: {
      min: 0, max: 100, name: '教学表现', nameLocation: 'middle', nameGap: 28,
      nameTextStyle: { color: CHART_TEXT, fontSize: 11 },
      axisLabel: { color: CHART_TEXT, fontSize: 10 },
      axisLine: { lineStyle: { color: CHART_AXIS } },
      splitLine: { lineStyle: { color: CHART_SPLIT, type: 'dashed' } }
    },
    yAxis: {
      min: 0, max: 100, name: '科研表现', nameLocation: 'middle', nameRotate: 90, nameGap: 34,
      nameTextStyle: { color: CHART_TEXT, fontSize: 11 },
      axisLabel: { color: CHART_TEXT, fontSize: 10 },
      axisLine: { lineStyle: { color: CHART_AXIS } },
      splitLine: { lineStyle: { color: CHART_SPLIT, type: 'dashed' } }
    },
    series: [{
      type: 'scatter', data: rows,
      symbolSize: (value, params) => Math.max(8, Math.min(24, Math.sqrt(value[2]) * 2.1)) + (params?.data?.name === selectedName ? 6 : 0),
      emphasis: { itemStyle: { color: '#55d8f4', opacity: 1 } },
      label: {
        show: true, position: 'right', distance: 6,
        formatter: p => p.data.name === selectedName ? p.data.name : '',
        color: '#ffd166', fontSize: 11
      }
    }]
  })
  teacherScatterChart.off('click')
  teacherScatterChart.on('click', params => {
    const target = teachers.value.find(item => item.name === params.name)
    if (target) selectedTeacher.value = target
  })
}
function renderTeacherRadar() {
  if (!teacherRadarRef.value || !window.echarts) return
  const avgArea = new window.echarts.graphic.LinearGradient(0, 0, 1, 1, [
    { offset: 0, color: 'rgba(96,165,250,.34)' },
    { offset: .6, color: 'rgba(129,140,248,.2)' },
    { offset: 1, color: 'rgba(167,139,250,.12)' }
  ])
  const currentArea = new window.echarts.graphic.LinearGradient(0, 0, 1, 1, [
    { offset: 0, color: 'rgba(251,191,36,.38)' },
    { offset: 1, color: 'rgba(244,114,182,.18)' }
  ])
  const rows = [{
    name: '全院平均',
    value: scorePercent(portraitScoreAvg.value),
    lineStyle: { color: '#60a5fa', width: 2, type: 'dashed' },
    areaStyle: { color: avgArea },
    itemStyle: { color: '#60a5fa', borderColor: '#0b2746', borderWidth: 2 },
    symbolSize: 5
  }]
  const current = selectedTeacher.value ? portraitScores.value.get(selectedTeacher.value.name) : null
  if (current) {
    rows.push({
      name: selectedTeacher.value.name,
      value: scorePercent(current),
      lineStyle: { color: '#fbbf24', width: 2.6 },
      areaStyle: { color: currentArea },
      itemStyle: { color: '#fbbf24', borderColor: '#fff7e0', borderWidth: 2 },
      symbolSize: 6
    })
  }
  if (!teacherRadarChart) teacherRadarChart = window.echarts.init(teacherRadarRef.value)
  teacherRadarChart.setOption({
    animationDuration: 700,
    backgroundColor: 'transparent',
    tooltip: {
      ...CHART_TOOLTIP, padding: [9, 11],
      formatter: params => {
        const lines = (params.data?.value || []).map((value, index) => `${['教学', '论文', '科研', '服务', '获奖', '育人成果'][index]}：${value}`)
        return `<b style="color:#8bf1ff">${params.seriesName}</b><br/>${lines.join('<br/>')}`
      }
    },
    legend: {
      bottom: 0, left: 'center', itemWidth: 12, itemHeight: 7, itemGap: 16,
      textStyle: { color: 'rgba(226,244,255,.75)', fontSize: 11 }
    },
    radar: {
      center: ['50%', '42%'], radius: '58%', splitNumber: 4,
      indicator: SCORE_KEYS.map(name => ({ name: { course: '教学', paper: '论文', research: '科研', partjob: '服务', award: '获奖', eduachievement: '育人成果' }[name], max: 100 })),
      axisName: { color: 'rgba(226,244,255,.8)', fontSize: 12 },
      axisNameGap: 6,
      axisLine: { lineStyle: { color: 'rgba(148,163,255,.22)' } },
      splitLine: { lineStyle: { color: 'rgba(148,163,255,.14)' } },
      splitArea: { areaStyle: { color: ['rgba(99,102,241,.045)', 'rgba(34,211,238,.035)'] } }
    },
    series: [{ type: 'radar', symbol: 'circle', data: rows }]
  }, true)
}

function renderAchievementChart() {
  if (!achievementChartRef.value || !window.echarts) return
  achievementChart?.dispose()
  achievementChart = window.echarts.init(achievementChartRef.value)
  const rows = achievementTrend.value
  const barData = rows.map((item, index) => {
    const pair = VIZ_BAR_PAIRS[index % VIZ_BAR_PAIRS.length]
    const gradient = new window.echarts.graphic.LinearGradient(0, 0, 0, 1, [
      { offset: 0, color: pair[0] },
      { offset: .58, color: pair[1] },
      { offset: 1, color: 'rgba(30,64,175,.22)' }
    ])
    return {
      value: item.count,
      itemStyle: {
        color: gradient,
        borderRadius: [6, 6, 2, 2],
        shadowBlur: 12,
        shadowColor: `${pair[0]}66`
      }
    }
  })
  achievementChart.setOption({
    animationDuration: 900,
    tooltip: {
      ...CHART_TOOLTIP, trigger: 'axis', axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(99,179,255,.08)' } },
      padding: [9, 11],
      formatter: params => `${params[0]?.axisValue || ''}<br/>公开成果 <b style="color:#7dd3fc">${params[0]?.value ?? 0}</b> 条`
    },
    grid: { left: 8, right: 8, top: 20, bottom: 23, containLabel: true },
    xAxis: {
      type: 'category', data: rows.map(item => item.year),
      axisLine: { lineStyle: { color: CHART_AXIS } }, axisTick: { show: false },
      axisLabel: { color: CHART_TEXT, fontSize: 11 }
    },
    yAxis: { type: 'value', splitNumber: 3, axisLabel: { show: false }, splitLine: { lineStyle: { color: CHART_SPLIT, type: 'dashed' } } },
    series: [{
      type: 'bar', data: barData, barMaxWidth: 20, barCategoryGap: '42%', showBackground: true,
      backgroundStyle: { color: 'rgba(255,255,255,.04)', borderRadius: [6, 6, 2, 2] },
      emphasis: { itemStyle: { shadowBlur: 22, shadowColor: 'rgba(125,211,252,.55)' } },
      label: { show: true, position: 'top', color: 'rgba(236,246,255,.82)', fontSize: 11, fontWeight: 600 },
      markLine: {
        symbol: 'none', silent: true,
        lineStyle: { color: 'rgba(251,191,36,.6)', type: 'dashed', width: 1 },
        label: { color: '#fbbf24', fontSize: 10, formatter: '均值 {c}' },
        data: [{ type: 'average' }]
      }
    }]
  })
}

function renderKeywordCloud() {
  if (!keywordCloudRef.value || !keywordItems.value.length) return
  if (!window.echarts) {
    keywordFallback.value = true
    return
  }
  try {
    keywordCloudChart?.dispose()
    keywordCloudChart = window.echarts.init(keywordCloudRef.value)
    const items = keywordItems.value
    const max = Math.max(...items.map(item => Number(item.value) || 1))
    const min = Math.min(...items.map(item => Number(item.value) || 1))
    keywordFallback.value = false
    keywordCloudChart.setOption({
      backgroundColor: 'transparent',
      tooltip: {
        ...CHART_TOOLTIP, padding: [8, 11],
        formatter: params => `${params.name}<br/>出现次数：<b style="color:#7dd3fc">${params.value}</b>`
      },
      series: [{
        type: 'wordCloud', shape: 'circle',
        left: 'center', top: 'center', width: '98%', height: '96%',
        sizeRange: [13, 44],
        rotationRange: [-18, 18], rotationStep: 9,
        gridSize: 7, drawOutOfBound: false, shrinkToFit: true, layoutAnimation: true,
        textStyle: {
          fontFamily: '"Microsoft YaHei", "PingFang SC", "Noto Sans SC", sans-serif',
          fontWeight: 'bold'
        },
        emphasis: { textStyle: { shadowBlur: 14, shadowColor: 'rgba(125,211,252,.85)' } },
        data: items.map((item, index) => ({
          name: item.name,
          value: Number(item.value) || 1,
          textStyle: {
            color: VIZ_PALETTE[index % VIZ_PALETTE.length],
            fontWeight: Number(item.value) >= Math.max(min + (max - min) * .6, 1) ? 'bold' : 'normal'
          }
        }))
      }]
    })
    if (!keywordCloudChart.getOption()?.series?.length) throw new Error('wordCloud series unavailable')
  } catch {
    keywordCloudChart?.dispose()
    keywordFallback.value = true
    keywordCloudChart = null
  }
}

const DEMO_GRADES = ['2022级', '2023级', '2024级', '2025级', '2026级']
const DEMO_MAJORS = ['行政管理', '政治学理论', '国际政治', '公共管理', '政治学与行政学']
const DEMO_LEVELS = ['本科生', '硕士研究生', '博士研究生']
const LEVEL_CONFIG = {
  本科生: { count: 31, course: 2, training: 1, award: -2 },
  硕士研究生: { count: 23, course: 0, training: 2, award: 3 },
  博士研究生: { count: 9, course: -1, training: 0, award: 7 }
}
const clamp = (value, min = 0, max = 100) => Math.min(max, Math.max(min, value))
const round = value => Math.round(Number(value || 0))

const STUDENT_DEMO_ROWS = DEMO_GRADES.flatMap((grade, gradeIndex) =>
  DEMO_MAJORS.flatMap((major, majorIndex) =>
    DEMO_LEVELS.map((level, levelIndex) => {
      const config = LEVEL_CONFIG[level]
      const seniority = DEMO_GRADES.length - 1 - gradeIndex
      const totalStudents = round((config.count + majorIndex * 2 + ((gradeIndex + majorIndex) % 4)) * (0.94 + gradeIndex * 0.018))
      const courseCompletionRate = clamp(86 + config.course + (majorIndex % 3) + Math.min(gradeIndex, 2))
      const trainingCompletionRate = clamp(72 + seniority * 5 + config.training + (majorIndex % 3))
      const degreeProgressRate = clamp(34 + seniority * 13 + levelIndex * 3 + (majorIndex % 2) * 2)
      const awardRate = clamp(58 + config.award + majorIndex * 2 + (gradeIndex % 3))
      const activityRate = clamp(66 + ((majorIndex * 4 + gradeIndex * 3 + levelIndex * 2) % 16))
      const attentionCount = Math.max(1, round(totalStudents * (0.07 + gradeIndex * 0.008 + levelIndex * 0.005)))
      const riskCount = Math.max(0, round(totalStudents * (0.018 + gradeIndex * 0.004 + levelIndex * 0.003)))
      const excellentCount = round(totalStudents * (0.15 + majorIndex * 0.012 + levelIndex * 0.02))
      return {
        id: `demo-${gradeIndex}-${majorIndex}-${levelIndex}`,
        grade, major, level, totalStudents, courseCompletionRate,
        trainingCompletionRate, degreeProgressRate, awardRate, activityRate,
        attentionCount, riskCount, excellentCount, updatedAt: '2026-11-23'
      }
    })
  )
)

const studentFilters = ref({ grade: '', major: '', level: '' })
const studentData = ref({ totalStudents: 0, awardRate: 0, trainingCompletionRate: 0, degreeProgressRate: 0, activityRate: 0 })
const studentRows = ref([])
const studentLoading = ref(false)
const studentUpdatedAt = ref('2026-11-23')
const courseCompletion = ref(0)
const gradeOptions = DEMO_GRADES
const majorOptions = DEMO_MAJORS
const studentStatusData = ref([])
const studentRiskCounts = ref({ attention: 0, risk: 0, excellent: 0 })
const studentTrendRef = ref(null)
const studentRadarRef = ref(null)
const studentStructureRef = ref(null)
const studentHeatmapRef = ref(null)
const studentBoxRef = ref(null)
let studentTrendChart = null
let studentRadarChart = null
let studentStructureChart = null
let studentHeatmapChart = null
let studentBoxChart = null
const selectedStudent = ref(null)
const studentCondition = computed(() => [studentFilters.value.grade || '全部年级', studentFilters.value.major || '全部专业', studentFilters.value.level || '全部层次'].join(' · '))
const teacherProfileRate = computed(() => {
  const total = Number(teacherMeta.value.teacher_count || 0)
  return total ? Math.round(Number(teacherMeta.value.profile_count || 0) / total * 1000) / 10 : 0
})
const teacherScoreRate = computed(() => {
  const total = Number(teacherMeta.value.teacher_count || 0)
  return total ? Math.round(Number(teacherMeta.value.score_matched || 0) / total * 1000) / 10 : 0
})
const teacherInsight = computed(() => {
  const rows = teachers.value.filter(item => portraitScores.value.has(item.name))
  if (!rows.length) return '当前接口未返回可用于对比的教师指标，页面保留公开名录与成果分析。'
  const total = item => SCORE_KEYS.reduce((sum, key) => sum + Number(portraitScores.value.get(item.name)?.[key] || 0), 0)
  const strongest = [...rows].sort((a, b) => total(b) - total(a))[0]
  return `${strongest?.name || '高表现教师'}的综合指标记录位于当前数据前列；教师气泡位置用于发现教学与科研结构差异，不生成个人评价。`
})

const studentMajorDistribution = computed(() => {
  const totals = new Map()
  studentRows.value.forEach(row => totals.set(row.major, (totals.get(row.major) || 0) + row.totalStudents))
  return [...totals].map(([name, value]) => ({ name, value })).sort((a, b) => b.value - a.value)
})
const studentProfileCards = computed(() => {
  const source = studentRows.value.slice(0, 8)
  const names = ['林清源', '周子恒', '陈思齐', '吴思远', '赵远航', '孙语晴', '李文澜', '张知行']
  return source.map((row, index) => {
    const riskLevel = row.riskCount / Math.max(1, row.totalStudents) > .045 ? 'high' : row.attentionCount / Math.max(1, row.totalStudents) > .09 ? 'medium' : 'low'
    const riskLabel = riskLevel === 'high' ? '高风险' : riskLevel === 'medium' ? '需关注' : '正常推进'
    return {
      id: `${row.id}-profile`, name: names[index % names.length], grade: row.grade, major: row.major,
      className: `${row.major.slice(0, 2)}${row.grade.slice(0, 4)}${String(index % 2 + 1).padStart(2, '0')}班`,
      gpa: (3.08 + ((index * 7) % 8) / 10).toFixed(2), credits: row.trainingCompletionRate,
      attendance: Math.max(62, row.activityRate + 23 - index * 2), riskLevel, riskLabel,
      riskReason: riskLevel === 'high' ? '学分进度与成绩趋势同时偏低' : riskLevel === 'medium' ? '近期培养指标波动' : '当前指标处于正常区间',
      events: [
        { date: '2026-03', title: '完成阶段课程学习', desc: `课程完成率 ${row.courseCompletionRate}%` },
        { date: '2026-06', title: riskLevel === 'high' ? '触发学业关注' : '参加培养活动', desc: riskLevel === 'high' ? '建议导师跟进学分和成绩' : `活动参与率 ${row.activityRate}%` },
        { date: '2026-10', title: '当前培养阶段', desc: `培养计划完成率 ${row.trainingCompletionRate}%` }
      ]
    }
  })
})
const studentAnalysisItems = computed(() => {
  const leading = studentMajorDistribution.value[0]
  const total = studentData.value.totalStudents || 1
  const attentionRate = (studentRiskCounts.value.attention / total * 100).toFixed(1)
  const delta = studentDelta.value.course
  return [
    leading ? `${leading.name}是当前筛选范围规模最大的专业，共 ${leading.value} 人。` : '当前筛选条件暂无学生聚合数据。',
    `当前课程完成率为 ${courseCompletion.value}%，较上一期 ${delta >= 0 ? '提升' : '下降'} ${Math.abs(delta)} 个百分点。`,
    `需关注对象 ${studentRiskCounts.value.attention} 人，占当前范围 ${attentionRate}%；高风险对象 ${studentRiskCounts.value.risk} 人。`
  ]
})
const studentTrendData = computed(() => {
  const course = Number(courseCompletion.value || 0)
  const training = Number(studentData.value.trainingCompletionRate || 0)
  return {
    labels: ['2024春', '2024秋', '2025春', '2025秋', '2026春', '2026秋'],
    course: [-7, -5, -4, -3, -1, 0].map(offset => clamp(course + offset)),
    training: [-9, -7, -5, -4, -2, 0].map(offset => clamp(training + offset))
  }
})
const studentDelta = computed(() => {
  const values = studentTrendData.value.course
  return { course: Number((values.at(-1) - values.at(-2)).toFixed(1)) }
})
const studentInsight = computed(() => {
  const leading = studentMajorDistribution.value[0]
  const total = studentData.value.totalStudents || 1
  const riskRate = (studentRiskCounts.value.risk / total * 100).toFixed(1)
  return leading
    ? `${leading.name}规模占比最高；当前筛选下延期风险占比 ${riskRate}%，建议优先关注培养进度与课程完成情况。`
    : '当前筛选条件暂无聚合单元。'
})

function weightedAverage(rows, key) {
  const total = rows.reduce((sum, row) => sum + row.totalStudents, 0)
  if (!total) return 0
  return round(rows.reduce((sum, row) => sum + row[key] * row.totalStudents, 0) / total)
}

function majorDistributionPercent(value) {
  const max = Math.max(1, ...studentMajorDistribution.value.map(item => item.value))
  return round(value / max * 100)
}

async function loadStudentAggregate() {
  studentLoading.value = true
  await Promise.resolve()
  applyStudentDemo()
  studentLoading.value = false
  await nextTick()
  renderStudentCharts()
}

function applyStudentDemo() {
  const rows = STUDENT_DEMO_ROWS.filter(row => {
    if (studentFilters.value.grade && row.grade !== studentFilters.value.grade) return false
    if (studentFilters.value.major && row.major !== studentFilters.value.major) return false
    if (studentFilters.value.level && row.level !== studentFilters.value.level) return false
    return true
  })
  const totalStudents = rows.reduce((sum, row) => sum + row.totalStudents, 0)
  const attentionOnly = rows.reduce((sum, row) => sum + row.attentionCount, 0)
  const risk = rows.reduce((sum, row) => sum + row.riskCount, 0)
  const excellent = rows.reduce((sum, row) => sum + row.excellentCount, 0)
  studentRows.value = rows
  studentData.value = {
    totalStudents,
    awardRate: weightedAverage(rows, 'awardRate'),
    trainingCompletionRate: weightedAverage(rows, 'trainingCompletionRate'),
    degreeProgressRate: weightedAverage(rows, 'degreeProgressRate'),
    activityRate: weightedAverage(rows, 'activityRate')
  }
  courseCompletion.value = weightedAverage(rows, 'courseCompletionRate')
  studentRiskCounts.value = { attention: attentionOnly + risk, risk, excellent }
  const normal = Math.max(0, totalStudents - attentionOnly - risk)
  studentStatusData.value = [
    { label: '正常推进', value: round(normal / totalStudents * 100), tone: 'normal' },
    { label: '需要关注', value: round(attentionOnly / totalStudents * 100), tone: 'attention' },
    { label: '延期风险', value: round(risk / totalStudents * 100), tone: 'risk' }
  ]
}

function resetStudentFilters() {
  studentFilters.value = { grade: '', major: '', level: '' }
  loadStudentAggregate()
}
function openStudentWarnings() {
  const params = new URLSearchParams()
  params.set('scope', 'student')
  if (studentFilters.value.grade) params.set('grade', studentFilters.value.grade)
  if (studentFilters.value.major) params.set('major', studentFilters.value.major)
  window.location.href = '/warning?' + params.toString()
}

function renderStudentCharts() {
  renderStudentTrend()
  renderStudentRadar()
  renderStudentStructure()
  renderStudentHeatmap()
  renderStudentBoxplot()
}

function renderStudentStructure() {
  if (!studentStructureRef.value || !window.echarts) return
  studentStructureChart?.dispose()
  studentStructureChart = window.echarts.init(studentStructureRef.value)
  const nodes = new Map()
  const links = new Map()
  const levelColors = ['#38bdf8', '#a78bfa', '#34d399']
  const majorColors = ['#22d3ee', '#818cf8', '#e879f9', '#34d399', '#fbbf24', '#fb7185']
  const gradeColors = ['#67e8f9', '#60a5fa', '#a78bfa', '#e879f9', '#fb7185']
  const addNode = (name, label, depth, color) => {
    if (!nodes.has(name)) nodes.set(name, { name, label, depth, itemStyle: { color, borderColor: 'rgba(255,255,255,.28)', borderWidth: 1, shadowBlur: 10, shadowColor: `${color}66` } })
  }
  const addLink = (source, target, value) => {
    const key = `${source}=>${target}`
    const current = links.get(key)
    if (current) current.value += value
    else links.set(key, { source, target, value })
  }
  const levels = [...new Set(studentRows.value.map(row => row.level))]
  studentRows.value.forEach((row, index) => {
    const levelIndex = Math.max(0, levels.indexOf(row.level))
    const levelNode = `level:${row.level}`
    const majorNode = `major:${row.major}`
    const gradeNode = `grade:${row.grade}`
    addNode(levelNode, row.level, 0, levelColors[levelIndex % levelColors.length])
    addNode(majorNode, row.major, 1, majorColors[index % majorColors.length])
    addNode(gradeNode, row.grade, 2, gradeColors[index % gradeColors.length])
    addLink(levelNode, majorNode, row.totalStudents)
    addLink(majorNode, gradeNode, row.totalStudents)
  })
  studentStructureChart.setOption({
    animationDuration: 850,
    tooltip: {
      ...CHART_TOOLTIP, trigger: 'item', padding: [9, 11],
      formatter: p => p.dataType === 'edge'
        ? `${nodes.get(p.data.source)?.label || ''} → ${nodes.get(p.data.target)?.label || ''}<br/>学生数：${p.value || 0} 人`
        : `${p.data.label || ''}<br/>关联学生：${p.value || 0} 人`
    },
    series: [{
      type: 'sankey', left: 18, right: 54, top: 12, bottom: 10,
      nodeWidth: 12, nodeGap: 9, nodeAlign: 'justify', layoutIterations: 48, draggable: false,
      data: [...nodes.values()], links: [...links.values()],
      emphasis: { focus: 'adjacency', lineStyle: { opacity: .82 } },
      label: { color: 'rgba(238,248,255,.88)', fontSize: 11, fontWeight: 500, formatter: p => p.data.label },
      lineStyle: { color: 'gradient', opacity: .48, curveness: .5 },
      levels: [
        { depth: 0, itemStyle: { borderWidth: 1 }, lineStyle: { opacity: .66 } },
        { depth: 1, itemStyle: { borderWidth: 1 }, lineStyle: { opacity: .56 } },
        { depth: 2, itemStyle: { borderWidth: 1 }, lineStyle: { opacity: .48 } }
      ]
    }]
  })
}

function buildHeatmapData() {
  const base = Number(studentData.value.activityRate || 76)
  const rows = studentRows.value || []
  const dayFactors = [0.84, 0.95, 1.02, 1.05, 1.08, 0.88, 0.70]
  const weekShape = [0.72, 0.80, 0.88, 0.94, 1.00, 1.06, 1.09, 1.04, 0.98, 0.92, 0.85, 0.78]
  const data = []
  for (let week = 0; week < 12; week += 1) {
    for (let day = 0; day < 7; day += 1) {
      const row = rows[(week * 3 + day * 2) % Math.max(1, rows.length)] || {}
      const majorBias = rows.length ? ((Number(row.courseCompletionRate || 82) - 82) / 4) : 0
      const ripple = ((week * 5 + day * 3 + week * day) % 11) - 5
      const weekend = day >= 5 ? -4 : 0
      const value = clamp(Math.round(base * dayFactors[day] * weekShape[week] + majorBias + ripple + weekend), 12, 100)
      data.push([week, day, value])
    }
  }
  return data
}

function renderStudentHeatmap() {
  if (!studentHeatmapRef.value || !window.echarts) return
  studentHeatmapChart?.dispose()
  studentHeatmapChart = window.echarts.init(studentHeatmapRef.value)
  const data = buildHeatmapData()
  const values = data.map(item => item[2])
  const minValue = Math.min(...values)
  const maxValue = Math.max(...values)
  studentHeatmapChart.setOption({
    tooltip: {
      ...CHART_TOOLTIP, position: 'top', padding: [8, 11],
      formatter: p => `第 ${p.value[0] + 1} 周 · 周${['一', '二', '三', '四', '五', '六', '日'][p.value[1]]}<br/>活跃指数：<b style="color:#fbbf24">${p.value[2]}</b>`
    },
    grid: { left: 32, right: 12, top: 8, bottom: 40 },
    xAxis: {
      type: 'category', data: Array.from({ length: 12 }, (_, i) => `第${i + 1}周`), splitArea: { show: false },
      axisLine: { lineStyle: { color: CHART_AXIS } }, axisTick: { show: false },
      axisLabel: { color: CHART_TEXT, fontSize: 10 }
    },
    yAxis: {
      type: 'category', data: ['一', '二', '三', '四', '五', '六', '日'], splitArea: { show: false },
      axisLine: { lineStyle: { color: CHART_AXIS } }, axisTick: { show: false },
      axisLabel: { color: CHART_TEXT, fontSize: 10 }
    },
    visualMap: {
      min: minValue, max: maxValue, calculable: false, orient: 'horizontal', left: 'center', bottom: 2,
      itemWidth: 120, itemHeight: 8, text: ['活跃', '较低'], textGap: 8,
      textStyle: { color: CHART_TEXT, fontSize: 10 },
      inRange: { color: ['#312e81', '#1d4ed8', '#0ea5e9', '#14b8a6', '#84cc16', '#fbbf24', '#fb7185'] }
    },
    series: [{
      type: 'heatmap', data,
      label: { show: true, color: 'rgba(255,255,255,.88)', fontSize: 9, fontWeight: 600, textBorderColor: 'rgba(4,14,34,.55)', textBorderWidth: 1 },
      itemStyle: { borderColor: 'rgba(4,14,34,.88)', borderWidth: 2, borderRadius: 4 },
      emphasis: { itemStyle: { borderColor: '#fff', borderWidth: 1.5, shadowBlur: 14, shadowColor: 'rgba(125,211,252,.65)' } }
    }]
  })
}

function quantile(sorted, q) {
  if (!sorted.length) return 0
  const pos = (sorted.length - 1) * q
  const base = Math.floor(pos)
  const rest = pos - base
  return sorted[base + 1] !== undefined ? sorted[base] + rest * (sorted[base + 1] - sorted[base]) : sorted[base]
}

function renderStudentBoxplot() {
  if (!studentBoxRef.value || !window.echarts) return
  studentBoxChart?.dispose()
  studentBoxChart = window.echarts.init(studentBoxRef.value)
  // 不再用 72 + 完成率/3 这类会超过 100% 的估算公式；
  // 直接取当前筛选下该专业所有聚合单元（年级×专业×层次）的课程完成率求五分位。
  const statsList = studentMajorDistribution.value.map(item => {
    const scores = studentRows.value
      .filter(row => row.major === item.name)
      .map(row => Number(row.courseCompletionRate))
      .filter(Number.isFinite)
      .sort((a, b) => a - b)
    if (!scores.length) return null
    return {
      major: item.name,
      count: scores.length,
      box: [0, 0.25, 0.5, 0.75, 1].map(q => Number(quantile(scores, q).toFixed(1)))
    }
  }).filter(Boolean).slice(0, 5)
  if (!statsList.length) return
  const majors = statsList.map(item => item.major)
  const values = statsList.map(item => item.box)
  const flat = values.flat()
  const axisMin = Math.max(0, Math.floor((Math.min(...flat) - 4) / 5) * 5)
  let axisMax = Math.min(100, Math.ceil((Math.max(...flat) + 3) / 5) * 5)
  if (axisMax - axisMin < 10) axisMax = Math.min(100, axisMin + 10)
  const boxData = statsList.map((item, index) => {
    const style = VIZ_BOX_STYLES[index % VIZ_BOX_STYLES.length]
    return {
      value: item.box,
      unitCount: item.count,
      itemStyle: {
        color: style.color, borderColor: style.borderColor, borderWidth: 2,
        shadowBlur: 9, shadowColor: `${style.borderColor}66`
      }
    }
  })
  studentBoxChart.setOption({
    tooltip: {
      ...CHART_TOOLTIP, trigger: 'item', padding: [9, 11],
      formatter: p => {
        const d = (p.data?.value || []).map(v => Number(v).toFixed(1))
        return `<b style="color:${p.color}">${p.name}</b> · 课程完成率分布<br/>` +
          `最高：${d[4]}%　Q3：${d[3]}%<br/>中位数：${d[2]}%<br/>Q1：${d[1]}%　最低：${d[0]}%` +
          `<br/><span style="color:#94a3b8;font-size:11px">按当前筛选下 ${p.data?.unitCount ?? 0} 个聚合单元计算</span>`
      }
    },
    grid: { left: 42, right: 16, top: 14, bottom: 34 },
    xAxis: {
      type: 'category', data: majors,
      axisLine: { lineStyle: { color: CHART_AXIS } }, axisTick: { show: false },
      axisLabel: { color: CHART_TEXT, fontSize: 11, interval: 0 }
    },
    yAxis: {
      min: axisMin, max: axisMax, splitNumber: 4,
      axisLabel: { color: CHART_TEXT, fontSize: 11, formatter: '{value}%' },
      splitLine: { lineStyle: { color: CHART_SPLIT, type: 'dashed' } }
    },
    series: [{
      type: 'boxplot', data: boxData,
      emphasis: { itemStyle: { borderWidth: 2.5, shadowBlur: 16 } }
    }]
  })
}

function renderStudentTrend() {
  if (!studentTrendRef.value || !window.echarts) return
  studentTrendChart?.dispose()
  studentTrendChart = window.echarts.init(studentTrendRef.value)
  const trend = studentTrendData.value
  studentTrendChart.setOption({
    animationDuration: 900,
    tooltip: { ...CHART_TOOLTIP, trigger: 'axis', padding: [10, 12], axisPointer: { lineStyle: { color: CHART_AXIS } } },
    legend: { top: 0, right: 4, itemWidth: 18, itemHeight: 8, textStyle: { color: CHART_TEXT, fontSize: 11 }, data: ['课程完成率', '培养完成率'] },
    grid: { left: 42, right: 14, top: 42, bottom: 28 },
    xAxis: { type: 'category', boundaryGap: false, data: trend.labels, axisLine: { lineStyle: { color: CHART_AXIS } }, axisTick: { show: false }, axisLabel: { color: CHART_TEXT, fontSize: 11 } },
    yAxis: { type: 'value', min: 50, max: 100, axisLabel: { color: CHART_TEXT, fontSize: 11, formatter: '{value}%' }, splitLine: { lineStyle: { color: CHART_SPLIT, type: 'dashed' } } },
    series: [
      {
        name: '课程完成率', type: 'line', smooth: .35, symbol: 'circle', symbolSize: 8, data: trend.course,
        lineStyle: { width: 3.4, color: '#22d3ee', shadowBlur: 16, shadowColor: 'rgba(34,211,238,.55)' },
        itemStyle: { color: '#062033', borderColor: '#67e8f9', borderWidth: 3 },
        areaStyle: { color: new window.echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(34,211,238,.4)' }, { offset: 1, color: 'rgba(34,211,238,.01)' }]) }
      },
      {
        name: '培养完成率', type: 'line', smooth: .35, symbol: 'diamond', symbolSize: 9, data: trend.training,
        lineStyle: { width: 3.4, color: '#fb7185', shadowBlur: 16, shadowColor: 'rgba(251,113,133,.5)' },
        itemStyle: { color: '#2a0b1a', borderColor: '#fda4af', borderWidth: 2.5 },
        areaStyle: { color: new window.echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(251,113,133,.32)' }, { offset: 1, color: 'rgba(251,113,133,.01)' }]) }
      }
    ]
  })
}

function renderStudentRadar() {
  if (!studentRadarRef.value || !window.echarts) return
  studentRadarChart?.dispose()
  studentRadarChart = window.echarts.init(studentRadarRef.value)
  studentRadarChart.setOption({
    animationDuration: 900,
    tooltip: { ...CHART_TOOLTIP, padding: [9, 11] },
    radar: {
      center: ['50%', '53%'], radius: '66%', splitNumber: 4,
      indicator: [
        { name: '课程完成', max: 100 }, { name: '培养进度', max: 100 },
        { name: '学位进度', max: 100 }, { name: '奖助覆盖', max: 100 }, { name: '活动参与', max: 100 }
      ],
      axisName: { color: 'rgba(233,245,255,.86)', fontSize: 11.5, fontWeight: 500 },
      axisLine: { lineStyle: { color: 'rgba(167,139,250,.3)' } },
      splitLine: { lineStyle: { color: 'rgba(167,139,250,.2)' } },
      splitArea: { areaStyle: { color: ['rgba(56,189,248,.045)', 'rgba(192,132,252,.065)', 'rgba(244,114,182,.035)'] } }
    },
    series: [{
      type: 'radar', symbol: 'circle', symbolSize: 8,
      data: [{
        value: [courseCompletion.value, studentData.value.trainingCompletionRate, studentData.value.degreeProgressRate, studentData.value.awardRate, studentData.value.activityRate],
        name: '学生聚合画像', lineStyle: { color: '#f0abfc', width: 3, shadowBlur: 14, shadowColor: 'rgba(232,121,249,.55)' },
        itemStyle: { color: '#fbbf24', borderColor: '#fff7e0', borderWidth: 2, shadowBlur: 10, shadowColor: 'rgba(251,191,36,.7)' },
        areaStyle: {
          color: new window.echarts.graphic.LinearGradient(0, 0, 1, 1, [
            { offset: 0, color: 'rgba(56,189,248,.42)' },
            { offset: .5, color: 'rgba(167,139,250,.4)' },
            { offset: 1, color: 'rgba(244,114,182,.34)' }
          ])
        }
      }]
    }]
  })
}
function formatDate(value) {
  if (!value) return '接口未返回'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString('zh-CN', { hour12: false })
}

watch(availableTabs, tabs => {
  if (!tabs.some(item => item.key === activeTab.value)) activeTab.value = tabs[0]?.key || 'student'
})
watch(activeTab, async tab => {
  await nextTick()
  if (tab === 'student') {
    renderStudentCharts()
    return
  }
  if (!teachers.value.length) return
  loadCrossCandidates(selectedTeacher.value)
  originMapChart?.dispose(); originMapChart = null
  teacherRadarChart?.dispose(); teacherRadarChart = null
  teacherScatterChart?.dispose(); teacherScatterChart = null
  achievementChart?.dispose(); achievementChart = null
  keywordCloudChart?.dispose(); keywordCloudChart = null
  renderOriginMap()
  renderTeacherRadar()
  renderTeacherScatter()
  renderAchievementChart()
  renderKeywordCloud()
})
onMounted(() => {
  if (teacherRoles.includes(authStore.currentRole)) loadTeacherData()
  if (studentRoles.includes(authStore.currentRole)) loadStudentAggregate()
  window.addEventListener('resize', resizePortraitCharts)
})
onBeforeUnmount(() => {
  originMapChart?.dispose()
  teacherRadarChart?.dispose()
  achievementChart?.dispose()
  studentTrendChart?.dispose()
  studentRadarChart?.dispose()
  teacherScatterChart?.dispose()
  studentStructureChart?.dispose()
  studentHeatmapChart?.dispose()
  studentBoxChart?.dispose()
  keywordCloudChart?.dispose()
  window.removeEventListener('resize', resizePortraitCharts)
})

function resizePortraitCharts() {
  originMapChart?.resize()
  teacherRadarChart?.resize()
  achievementChart?.resize()
  teacherScatterChart?.resize()
  keywordCloudChart?.resize()
  studentTrendChart?.resize()
  studentRadarChart?.resize()
  studentStructureChart?.resize()
  studentHeatmapChart?.resize()
  studentBoxChart?.resize()
}
</script>

<style scoped>
.portrait-page { min-height: 100%; display: flex; flex-direction: column; gap: 15px; color: #eef9ff; }
.page-header { display: flex; align-items: flex-end; justify-content: space-between; gap: 20px; }
.eyebrow { color: #61d6ef; font-size: 11px; }
h1 { margin: 4px 0 0; font-size: 25px; font-weight: 650; letter-spacing: 0; }
.page-header p { margin: 5px 0 0; color: rgba(238,249,255,.48); font-size: 12px; }
.page-tabs, .sub-tabs { display: flex; gap: 5px; padding: 4px; border: 1px solid rgba(87,181,213,.18); border-radius: 7px; background: rgba(6,25,47,.55); }
.page-tabs button, .sub-tabs button { min-height: 36px; display: flex; align-items: center; gap: 7px; padding: 0 13px; border: 1px solid transparent; border-radius: 5px; color: rgba(238,249,255,.55); background: transparent; cursor: pointer; }
.page-tabs button.active, .sub-tabs button.active { color: #76e0f5; border-color: rgba(97,214,239,.28); background: rgba(32,119,144,.17); }
.view-section { display: flex; flex-direction: column; gap: 13px; }
.source-bar { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border: 1px solid rgba(82,207,164,.23); border-radius: 7px; background: rgba(31,105,83,.12); }
.source-bar.error { border-color: rgba(255,113,113,.28); background: rgba(111,34,40,.15); }
.source-bar > svg { color: #5fd2ad; }
.source-bar > div { flex: 1; display: flex; flex-direction: column; gap: 2px; }
.source-bar strong { font-size: 12px; }
.source-bar span { color: rgba(238,249,255,.43); font-size: 10px; }
.source-bar button { display: flex; align-items: center; gap: 5px; padding: 6px 9px; border: 1px solid rgba(97,214,239,.22); border-radius: 5px; color: #77dff4; background: transparent; cursor: pointer; }
.sub-tabs { align-self: flex-start; }
.scope-note, .privacy-note, .formula-note, .filter-caveat { display: flex; align-items: flex-start; gap: 8px; padding: 10px 12px; border: 1px solid rgba(97,214,239,.17); border-radius: 6px; color: rgba(238,249,255,.58); background: rgba(27,97,119,.09); font-size: 11px; line-height: 1.6; }
.scope-note svg, .privacy-note svg, .formula-note svg { flex: 0 0 auto; color: #62d7ef; }
.metric-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 9px; }
:deep(.metric-card) { min-height: 87px; display: flex; flex-direction: column; justify-content: center; padding: 12px 15px; border: 1px solid rgba(87,181,213,.17); border-radius: 7px; background: rgba(7,29,54,.55); }
:deep(.metric-card > span) { color: rgba(238,249,255,.44); font-size: 10px; }
:deep(.metric-card > div) { margin-top: 5px; }
:deep(.metric-card strong) { font-size: 23px; font-weight: 650; }
:deep(.metric-card i) { margin-left: 4px; color: rgba(238,249,255,.42); font-size: 11px; font-style: normal; }
:deep(.metric-card small) { margin-top: 4px; color: rgba(238,249,255,.34); font-size: 9px; }
.visual-overview { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(260px, .85fr) minmax(280px, .9fr); gap: 12px; }
.visual-overview .panel { min-height: 286px; padding: 14px; }
.origin-panel { position: relative; overflow: hidden; }
.demo-chip, .data-chip { padding: 4px 7px; border: 1px solid rgba(244,189,91,.3); border-radius: 4px; color: #f4c46c; background: rgba(244,189,91,.08); font-size: 9px; white-space: nowrap; }
.data-chip { border-color: rgba(95,210,173,.34); color: #71e5c5; background: rgba(95,210,173,.08); }
.origin-map { width: 100%; height: 220px; }
.teacher-radar { width: 100%; height: 220px; }
.map-meta { display: flex; flex-wrap: wrap; gap: 12px; margin: 2px 0 5px; color: rgba(238,249,255,.44); font-size: 9px; }
.map-meta strong { color: #71e5c5; font-size: 11px; }
.map-note { color: rgba(238,249,255,.34); font-size: 9px; line-height: 1.5; }
.trend-summary { display: flex; align-items: baseline; gap: 8px; padding: 3px 0 14px; }
.trend-summary strong { color: #74e0ef; font-size: 27px; }
.trend-summary span { color: rgba(238,249,255,.42); font-size: 10px; }
.trend-bars { display: flex; flex-direction: column; gap: 8px; }
.trend-bar-row { display: grid; grid-template-columns: 35px 1fr 28px; align-items: center; gap: 8px; color: rgba(238,249,255,.48); font-size: 9px; }
.trend-bar-row i, .status-row i { height: 7px; overflow: hidden; border-radius: 4px; background: rgba(255,255,255,.06); }
.trend-bar-row b, .status-row b { display: block; height: 100%; border-radius: inherit; background: linear-gradient(90deg, #4cc8e7, #68dfb2); }
.trend-bar-row strong { color: rgba(238,249,255,.7); font-size: 9px; text-align: right; }
.panel { border: 1px solid rgba(87,181,213,.16); border-radius: 8px; background: rgba(5,23,45,.52); }
.teacher-layout { display: grid; grid-template-columns: minmax(300px, .72fr) minmax(0, 1.28fr); gap: 12px; min-height: 520px; align-items: stretch; }
.directory-panel { display: flex; flex-direction: column; min-height: 0; padding: 14px; }
.panel-head { display: flex; align-items: flex-start; justify-content: space-between; margin-bottom: 12px; }
.panel-head h2 { margin: 0 0 3px; font-size: 14px; }
.panel-head p { margin: 0; color: rgba(238,249,255,.38); font-size: 10px; }
.filters { display: grid; grid-template-columns: 1fr 110px 130px; gap: 6px; margin-bottom: 9px; }
.filters label { display: flex; align-items: center; gap: 6px; padding: 0 8px; border: 1px solid rgba(87,181,213,.18); border-radius: 5px; background: rgba(0,0,0,.12); }
.filters input, .filters select, .history-picker select, .student-filters select { min-width: 0; width: 100%; height: 34px; border: 1px solid rgba(87,181,213,.18); border-radius: 5px; outline: 0; color: #eef9ff; background: #0a2948; font-size: 11px; }
.filters input { border: 0; background: transparent; }
.teacher-list { flex: 1; max-height: 435px; overflow-y: auto; display: flex; flex-direction: column; gap: 4px; }
.teacher-list > button { display: flex; align-items: center; gap: 9px; min-height: 48px; padding: 7px 8px; border: 1px solid transparent; border-radius: 6px; color: rgba(238,249,255,.72); text-align: left; background: transparent; cursor: pointer; }
.teacher-list > button:hover, .teacher-list > button.active { border-color: rgba(97,214,239,.2); background: rgba(33,116,141,.14); }
.avatar { width: 30px; height: 30px; flex: 0 0 auto; display: grid; place-items: center; border-radius: 5px; color: #71d9ef; background: rgba(36,122,148,.18); }
.teacher-line { min-width: 0; flex: 1; display: flex; flex-direction: column; gap: 3px; }
.teacher-line strong { font-size: 12px; }
.teacher-line small { overflow: hidden; color: rgba(238,249,255,.38); font-size: 9px; text-overflow: ellipsis; white-space: nowrap; }
.profile-state { padding: 2px 5px; border-radius: 4px; color: #5fd2ad; background: rgba(95,210,173,.08); font-size: 9px; }
.profile-state.missing { color: #f4bd5b; background: rgba(244,189,91,.08); }
.detail-panel { padding: 18px; }
.teacher-detail-head { display: flex; align-items: center; gap: 12px; padding-bottom: 15px; border-bottom: 1px solid rgba(87,181,213,.12); }
.detail-avatar { width: 54px; height: 54px; display: grid; place-items: center; border: 1px solid rgba(97,214,239,.27); border-radius: 7px; color: #75dbf1; background: rgba(35,117,143,.18); }
.teacher-detail-head > div:nth-child(2) { flex: 1; }
.teacher-detail-head h2 { margin: 0 0 4px; font-size: 19px; }
.teacher-detail-head p { margin: 0; color: rgba(238,249,255,.46); font-size: 11px; }
.teacher-detail-head a { display: flex; align-items: center; gap: 5px; color: #70daf0; text-decoration: none; font-size: 10px; }
.public-fields { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; margin: 16px 0; }
.public-fields div { padding: 10px; border: 1px solid rgba(87,181,213,.1); border-radius: 5px; background: rgba(255,255,255,.018); }
.public-fields div.wide { grid-column: 1 / -1; }
.public-fields dt { margin-bottom: 4px; color: rgba(238,249,255,.34); font-size: 9px; }
.public-fields dd { margin: 0; color: rgba(238,249,255,.78); font-size: 11px; line-height: 1.6; }
.research-block { padding: 12px; border-left: 2px solid #62d7ef; background: rgba(28,94,115,.09); }
.research-block h3 { margin: 0 0 6px; font-size: 11px; }
.research-block p { margin: 0; color: rgba(238,249,255,.55); font-size: 11px; line-height: 1.7; }
.empty-detail { min-height: 340px; display: flex; flex-direction: column; align-items: center; justify-content: center; color: rgba(238,249,255,.3); text-align: center; }
.empty-detail h3 { margin: 10px 0 4px; color: rgba(238,249,255,.65); font-size: 14px; }
.empty-detail p { margin: 0; font-size: 10px; }
.empty-detail.compact { min-height: 220px; }
.empty-small { padding: 30px; color: rgba(238,249,255,.3); text-align: center; font-size: 11px; }
.title-panel { padding: 14px; }
.keyword-panel { padding: 14px; }
.keyword-cloud { display: flex; flex-wrap: wrap; gap: 8px 10px; align-items: center; min-height: 54px; }
.keyword-cloud span { padding: 6px 9px; border: 1px solid rgba(97,214,239,.16); border-radius: 999px; color: rgba(238,249,255,.72); background: rgba(34,126,148,.1); font-size: calc(9px * var(--weight)); }
.keyword-cloud em { margin-left: 4px; color: #71e5c5; font-size: 9px; font-style: normal; }
.keyword-empty { color: rgba(238,249,255,.34); font-size: 10px !important; }
.title-bars { display: grid; grid-template-columns: repeat(2, 1fr); gap: 9px 18px; }
.title-bars > div { display: grid; grid-template-columns: 82px 1fr 48px; align-items: center; gap: 8px; font-size: 10px; }
.title-bars > div > span { color: rgba(238,249,255,.62); }
.title-bars > div > div { height: 7px; overflow: hidden; border-radius: 4px; background: rgba(255,255,255,.05); }
.title-bars i { display: block; height: 100%; border-radius: 4px; background: #5acde7; }
.title-bars strong { color: rgba(238,249,255,.52); font-size: 9px; }
.history-warning { display: flex; align-items: center; gap: 10px; padding: 12px; border: 1px solid rgba(244,189,91,.24); border-radius: 7px; background: rgba(122,85,27,.12); }
.history-warning svg { color: #f4bd5b; }
.history-warning div { display: flex; flex-direction: column; gap: 3px; }
.history-warning strong { font-size: 12px; }
.history-warning span { color: rgba(238,249,255,.5); font-size: 10px; }
.history-panel { padding: 17px; }
.history-picker { display: flex; align-items: center; justify-content: space-between; gap: 18px; padding-bottom: 14px; border-bottom: 1px solid rgba(87,181,213,.11); }
.history-picker h2 { margin: 0 0 3px; font-size: 15px; }
.history-picker p { margin: 0; color: rgba(238,249,255,.38); font-size: 10px; }
.history-picker select { width: 230px; padding: 0 8px; }
.score-person { display: flex; flex-direction: column; gap: 3px; margin: 15px 0; }
.score-person strong { font-size: 17px; }
.score-person span { color: rgba(238,249,255,.4); font-size: 10px; }
.score-bars { display: grid; grid-template-columns: repeat(2, 1fr); gap: 15px 24px; }
.score-label { display: flex; justify-content: space-between; gap: 12px; margin-bottom: 7px; font-size: 11px; }
.score-label code { margin-left: 4px; color: rgba(238,249,255,.3); font-size: 9px; }
.score-track { height: 8px; overflow: hidden; border-radius: 4px; background: rgba(255,255,255,.06); }
.score-track i { display: block; height: 100%; border-radius: 4px; background: linear-gradient(90deg, #55cae5, #65d5ae); }
.formula-note p { margin: 0; }
.student-view { --student-blue: #63bdf4; --student-cyan: #62d8e8; --student-green: #64d5a5; --student-amber: #f0bd65; }
.student-source-bar { position: relative; overflow: hidden; border-color: rgba(99,189,244,.28); background: linear-gradient(90deg, rgba(33,105,143,.2), rgba(21,94,80,.13)); }
.student-source-bar::before { content: ''; position: absolute; inset: 0 auto 0 0; width: 3px; background: linear-gradient(180deg, #68d6f0, #65d5a7); }
.student-source-bar > svg { color: #6fe0c2; }
.demo-badge { display: inline-flex; align-items: center; gap: 5px; padding: 6px 9px; border: 1px solid rgba(244,189,91,.3); border-radius: 5px; color: #f4c46c !important; background: rgba(244,189,91,.08); font-size: 9px !important; white-space: nowrap; }
.student-privacy { align-items: center; border-color: rgba(99,189,244,.2); background: rgba(25,76,108,.14); }
.student-privacy span { display: flex; flex-direction: column; gap: 1px; }
.student-privacy strong { color: rgba(238,249,255,.82); font-size: 10px; }
.student-filter-panel { padding: 14px; background: linear-gradient(135deg, rgba(7,31,58,.72), rgba(10,39,64,.56)); }
.student-filter-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 11px; }
.student-filter-head > div { display: flex; align-items: baseline; gap: 9px; }
.student-filter-head strong { font-size: 12px; }
.student-filter-head span { color: rgba(238,249,255,.38); font-size: 9px; }
.filter-reset { display: flex; align-items: center; gap: 5px; padding: 5px 8px; border: 1px solid rgba(97,214,239,.18); border-radius: 5px; color: rgba(238,249,255,.56); background: transparent; cursor: pointer; }
.filter-reset:hover { color: #7be1f5; border-color: rgba(97,214,239,.4); }
.student-filters { display: grid; grid-template-columns: repeat(3, 1fr) auto; align-items: end; gap: 9px; }
.student-filters label { display: flex; flex-direction: column; gap: 5px; }
.student-filters label span { color: rgba(238,249,255,.4); font-size: 9px; }
.student-filters select { padding: 0 10px; border-color: rgba(99,189,244,.25); background: #0c3152; }
.student-filters button { height: 34px; display: flex; align-items: center; gap: 6px; padding: 0 14px; border: 0; border-radius: 5px; color: #041b21; font-weight: 600; background: linear-gradient(135deg, #64d9ee, #6bd8b2); box-shadow: 0 8px 20px rgba(55,184,204,.13); cursor: pointer; }
.filter-caveat { margin: 10px 0 0; color: #f4c46c; border-color: rgba(244,196,108,.2); background: rgba(122,85,27,.08); }
.student-empty { min-height: 330px; display: flex; flex-direction: column; align-items: center; justify-content: center; color: rgba(238,249,255,.32); text-align: center; }
.student-empty h2 { margin: 11px 0 4px; color: rgba(238,249,255,.72); font-size: 15px; }
.student-empty p { max-width: 560px; margin: 0; font-size: 11px; line-height: 1.7; }
.spinning { animation: spin 1s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
.student-metrics { gap: 12px; }
.student-metric { min-width: 0; min-height: 96px; display: flex; align-items: center; gap: 12px; padding: 14px; border: 1px solid rgba(99,189,244,.16); border-radius: 8px; background: linear-gradient(145deg, rgba(8,34,62,.82), rgba(7,27,51,.64)); box-shadow: inset 0 1px rgba(255,255,255,.02); }
.student-metric .metric-icon { width: 39px; height: 39px; flex: 0 0 auto; display: grid; place-items: center; border-radius: 7px; color: var(--tone); background: color-mix(in srgb, var(--tone) 14%, transparent); }
.student-metric > div { min-width: 0; display: flex; flex-direction: column; }
.student-metric small { color: rgba(238,249,255,.48); font-size: 10px; }
.student-metric strong { margin-top: 3px; color: #f4fbff; font-size: 24px; line-height: 1.1; }
.student-metric strong i { margin-left: 4px; color: rgba(238,249,255,.42); font-size: 10px; font-style: normal; font-weight: 500; }
.student-metric em { overflow: hidden; margin-top: 5px; color: rgba(238,249,255,.36); font-size: 9px; font-style: normal; text-overflow: ellipsis; white-space: nowrap; }
.student-metric.blue { --tone: var(--student-blue); }
.student-metric.cyan { --tone: var(--student-cyan); }
.student-metric.green { --tone: var(--student-green); }
.student-metric.amber { --tone: var(--student-amber); }
.student-analytics-grid { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(300px, .75fr); gap: 12px; }
.student-analytics-grid > .panel { min-height: 275px; padding: 15px; }
.student-chart-panel { background: linear-gradient(145deg, rgba(7,31,58,.72), rgba(7,25,48,.58)); }
.student-trend-chart, .student-radar-chart { width: 100%; height: 220px; }
.panel-head > svg { color: rgba(99,210,227,.7); }
.student-progress-panel, .major-distribution-panel { background: linear-gradient(145deg, rgba(7,31,58,.72), rgba(7,25,48,.58)); }
.progress-list { display: flex; flex-direction: column; gap: 12px; }
.progress-list > div { display: grid; grid-template-columns: 1fr auto; gap: 6px 12px; color: rgba(238,249,255,.6); font-size: 10px; }
.progress-list i { grid-column: 1 / -1; height: 8px; overflow: hidden; border-radius: 4px; background: rgba(255,255,255,.06); }
.progress-list b { display: block; height: 100%; border-radius: 4px; background: linear-gradient(90deg, #58c7eb, #64d7ad); }
.unavailable-row { display: flex; justify-content: space-between; margin-top: 14px; padding-top: 12px; border-top: 1px solid rgba(87,181,213,.1); color: rgba(238,249,255,.4); font-size: 10px; }
.unavailable-row strong { color: #f1bd63; }
.status-distribution { margin-top: 16px; padding-top: 13px; border-top: 1px solid rgba(87,181,213,.1); }
.status-title { display: flex; justify-content: space-between; margin-bottom: 11px; color: rgba(238,249,255,.56); font-size: 10px; }
.status-title em { color: #f4c46c; font-size: 9px; font-style: normal; }
.status-row { --status-tone: #64d6ad; display: grid; grid-template-columns: 58px 1fr 32px; align-items: center; gap: 8px; margin-top: 8px; color: rgba(238,249,255,.48); font-size: 9px; }
.status-row.attention { --status-tone: #f0bd65; }
.status-row.risk { --status-tone: #ee7882; }
.status-row b { background: var(--status-tone); }
.status-row strong { color: rgba(238,249,255,.68); font-size: 9px; text-align: right; }
.major-bars { display: flex; flex-direction: column; gap: 12px; }
.major-bars > div { display: grid; grid-template-columns: 92px 1fr 52px; align-items: center; gap: 9px; color: rgba(238,249,255,.56); font-size: 9px; }
.major-bars i { height: 9px; overflow: hidden; border-radius: 5px; background: rgba(255,255,255,.055); }
.major-bars b { display: block; height: 100%; border-radius: inherit; background: linear-gradient(90deg, #5b89ed, #61d7e7); }
.major-bars strong { color: rgba(238,249,255,.72); font-size: 9px; text-align: right; }
.demo-insight { display: flex; align-items: flex-start; gap: 8px; margin-top: 17px; padding: 10px; border: 1px solid rgba(244,189,91,.16); border-radius: 6px; color: rgba(238,249,255,.52); background: rgba(112,78,25,.09); font-size: 9px; line-height: 1.65; }
.demo-insight svg { flex: 0 0 auto; color: #f0bd65; }
.demo-insight span { display: flex; flex-direction: column; }
.demo-insight strong { color: #f3c875; font-size: 9px; }
.comparison-panel { padding: 15px; background: linear-gradient(145deg, rgba(7,31,58,.72), rgba(7,25,48,.58)); }
.table-wrap { max-height: 430px; overflow: auto; }
table { width: 100%; border-collapse: collapse; font-size: 10px; }
th, td { padding: 10px; border-bottom: 1px solid rgba(87,181,213,.09); text-align: left; }
th { position: sticky; top: 0; z-index: 1; color: rgba(238,249,255,.4); font-weight: 500; background: #092744; }
td { color: rgba(238,249,255,.7); }
.level-pill { display: inline-flex; padding: 3px 6px; border-radius: 4px; color: #72d9ec; background: rgba(63,177,208,.1); }
.attention-value { color: #f2c36e; }
.student-table-footer { display: flex; align-items: center; gap: 6px; padding-top: 11px; color: rgba(238,249,255,.34); font-size: 9px; }
.student-table-footer svg { color: #66cfe3; }

/* 大屏画像视觉层：限定在当前页面，不影响概览、分析与独立子系统。 */
.portrait-page {
  --portrait-cyan: #55d8f4;
  --portrait-blue: #5b8cff;
  --portrait-violet: #8b75ff;
  --portrait-green: #62dfae;
  --portrait-amber: #ffd166;
  --portrait-coral: #ff7b72;
  position: relative;
  isolation: isolate;
  gap: 18px;
  padding: 2px;
  color: #f2f8ff;
}
.portrait-page::before {
  content: '';
  position: fixed;
  inset: 0;
  z-index: -1;
  pointer-events: none;
  background-image:
    linear-gradient(rgba(75, 178, 224, .025) 1px, transparent 1px),
    linear-gradient(90deg, rgba(75, 178, 224, .025) 1px, transparent 1px);
  background-size: 32px 32px;
}
.page-header {
  position: relative;
  min-height: 90px;
  align-items: center;
  padding: 15px 18px 16px 20px;
  overflow: hidden;
  border: 1px solid rgba(92, 195, 239, .2);
  border-radius: 8px;
  background: linear-gradient(105deg, rgba(10, 46, 82, .86), rgba(20, 43, 86, .58) 55%, rgba(49, 35, 99, .34));
  box-shadow: inset 0 1px rgba(255,255,255,.035), 0 10px 32px rgba(0, 8, 28, .18);
}
.page-header::before {
  content: '';
  position: absolute;
  inset: 0 auto 0 0;
  width: 4px;
  background: linear-gradient(180deg, var(--portrait-cyan), var(--portrait-violet), var(--portrait-amber));
  box-shadow: 0 0 18px rgba(85,216,244,.7);
}
.page-header::after {
  content: 'PORTRAIT  /  DATA VISION';
  position: absolute;
  right: 22px;
  bottom: 8px;
  color: rgba(150, 213, 244, .11);
  font: 600 10px/1 var(--zg-font);
  letter-spacing: 2.4px;
}
.eyebrow { color: #72e4f8; font-size: 12px; letter-spacing: 0; }
h1 { margin-top: 5px; font-size: 30px; line-height: 1.05; text-shadow: 0 0 24px rgba(73, 193, 239, .22); }
.page-header p { margin-top: 7px; color: rgba(223,241,255,.58); font-size: 13px; }
.page-tabs { z-index: 1; padding: 5px; border-color: rgba(103,205,242,.25); background: rgba(3,20,43,.6); box-shadow: inset 0 0 20px rgba(32,142,197,.06); }
.page-tabs button { min-height: 41px; padding: 0 16px; font-size: 13px; }
.page-tabs button.active { color: #e9fbff; border-color: rgba(89,218,244,.52); background: linear-gradient(135deg, rgba(34,140,187,.34), rgba(94,82,195,.23)); box-shadow: inset 0 0 18px rgba(85,216,244,.08), 0 0 16px rgba(72,190,230,.08); }
.view-section { gap: 16px; }
.source-bar { min-height: 58px; padding: 12px 16px; border-radius: 8px; border-color: rgba(98,223,174,.28); background: linear-gradient(90deg, rgba(29,112,91,.18), rgba(16,49,79,.38)); }
.source-bar > svg { width: 20px; height: 20px; }
.source-bar strong { font-size: 14px; }
.source-bar span { margin-top: 1px; font-size: 11px; }
.source-bar button { min-height: 34px; padding: 0 12px; font-size: 12px; }
.sub-tabs { padding: 5px; }
.sub-tabs button { min-height: 38px; font-size: 13px; }
.scope-note, .privacy-note { padding: 12px 15px; font-size: 12px; }
.metric-grid { gap: 14px; }
:deep(.metric-card) {
  position: relative;
  min-height: 112px;
  overflow: hidden;
  padding: 17px 19px;
  border-color: color-mix(in srgb, var(--metric-tone) 30%, transparent);
  border-radius: 8px;
  background: linear-gradient(145deg, color-mix(in srgb, var(--metric-tone) 12%, rgba(8,33,61,.9)), rgba(5,23,48,.72));
  box-shadow: inset 0 1px rgba(255,255,255,.035), 0 12px 28px rgba(0,7,24,.12);
}
:deep(.metric-card)::before {
  content: '';
  position: absolute;
  inset: 0 auto 0 0;
  width: 3px;
  background: var(--metric-tone);
  box-shadow: 0 0 18px var(--metric-tone);
}
:deep(.metric-card)::after {
  content: '';
  position: absolute;
  top: 15px;
  right: 15px;
  width: 34px;
  height: 34px;
  border: 1px solid color-mix(in srgb, var(--metric-tone) 45%, transparent);
  border-radius: 50%;
  box-shadow: inset 0 0 0 7px color-mix(in srgb, var(--metric-tone) 7%, transparent), 0 0 16px color-mix(in srgb, var(--metric-tone) 18%, transparent);
}
.metric-grid > :deep(.metric-card:nth-child(1)) { --metric-tone: var(--portrait-cyan); }
.metric-grid > :deep(.metric-card:nth-child(2)) { --metric-tone: var(--portrait-violet); }
.metric-grid > :deep(.metric-card:nth-child(3)) { --metric-tone: var(--portrait-green); }
.metric-grid > :deep(.metric-card:nth-child(4)) { --metric-tone: var(--portrait-amber); }
:deep(.metric-card > span) { color: rgba(228,244,255,.74); font-size: 13px; }
:deep(.metric-card > div) { margin-top: 8px; }
:deep(.metric-card strong) { color: #fff; font-size: 30px; line-height: 1; text-shadow: 0 0 18px color-mix(in srgb, var(--metric-tone) 35%, transparent); }
:deep(.metric-card i) { font-size: 12px; }
.panel {
  position: relative;
  overflow: hidden;
  border-color: rgba(91, 184, 226, .19);
  background: linear-gradient(145deg, rgba(8,35,65,.78), rgba(5,22,47,.76));
  box-shadow: inset 0 1px rgba(255,255,255,.025), 0 12px 32px rgba(0,7,24,.13);
}
.panel::before, .panel::after {
  content: '';
  position: absolute;
  z-index: 2;
  width: 18px;
  height: 18px;
  pointer-events: none;
}
.panel::before { top: 0; left: 0; border-top: 2px solid rgba(84,215,243,.65); border-left: 2px solid rgba(84,215,243,.65); }
.panel::after { right: 0; bottom: 0; border-right: 2px solid rgba(139,117,255,.46); border-bottom: 2px solid rgba(139,117,255,.46); }
.panel-head { position: relative; z-index: 3; margin-bottom: 14px; }
.panel-head h2 { margin-bottom: 5px; color: #f5fbff; font-size: 17px; font-weight: 650; }
.panel-head p { color: rgba(223,241,255,.66); font-size: 12px; }
.visual-overview { grid-template-columns: minmax(0, 1.18fr) minmax(320px, .82fr); gap: 14px; align-items: stretch; }
.visual-overview .panel { min-height: 392px; padding: 18px; display: flex; flex-direction: column; }
.trend-panel { display: flex; flex-direction: column; padding: 18px; }
.trend-panel .achievement-chart { height: 240px; }
.teacher-detail-stack { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
.teacher-detail-stack .detail-panel { flex: 0 0 auto; }
.teacher-detail-stack .radar-panel { flex: 1; display: flex; flex-direction: column; padding: 18px; }
.teacher-detail-stack .teacher-radar { height: 300px; }
.teacher-signal-panel .analysis-callout { margin-top: auto; }
.origin-panel, .radar-panel, .teacher-signal-panel, .trend-panel { background: linear-gradient(150deg, rgba(9,38,69,.88), rgba(6,24,49,.8)); }
.origin-map { height: 300px; }
.teacher-radar { height: 300px; }
.achievement-chart { width: 100%; height: 245px; }
.map-meta { gap: 16px; margin: 6px 0 7px; font-size: 11px; }
.map-meta strong { font-size: 13px; }
.map-note { font-size: 11px; color: rgba(214,238,255,.55); line-height: 1.55; }
.trend-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 14px; }
.trend-summary { position: static; display: flex; flex-direction: column; align-items: flex-end; gap: 1px; }
.trend-summary strong { color: var(--portrait-amber); font-size: 28px; line-height: 1; text-shadow: 0 0 18px rgba(255,209,102,.28); }
.trend-summary span { color: rgba(220,240,255,.6); font-size: 11px; }
.teacher-layout { gap: 14px; min-height: 560px; }
.directory-panel, .detail-panel, .title-panel, .keyword-panel { padding: 18px; }
.filters { grid-template-columns: 1fr 130px 145px; gap: 9px; margin-bottom: 12px; }
.filters input, .filters select, .history-picker select, .student-filters select { height: 39px; font-size: 12px; }
.teacher-list { max-height: 560px; gap: 6px; }
.teacher-list > button { min-height: 57px; padding: 9px 10px; }
.teacher-list > button.active { border-color: rgba(104,219,244,.38); background: linear-gradient(90deg, rgba(37,137,171,.25), rgba(94,77,174,.12)); box-shadow: inset 3px 0 #5ad7f2; }
.avatar { width: 36px; height: 36px; color: #78e1f5; background: linear-gradient(145deg, rgba(38,139,174,.28), rgba(99,77,184,.18)); }
.teacher-line strong { font-size: 13px; }
.teacher-line small, .profile-state { font-size: 10px; }
.detail-avatar { width: 64px; height: 64px; border-color: rgba(121,132,255,.4); background: linear-gradient(145deg, rgba(42,139,175,.29), rgba(104,74,180,.22)); box-shadow: 0 0 24px rgba(96,185,232,.12); }
.teacher-detail-head h2 { font-size: 22px; }
.teacher-detail-head p, .teacher-detail-head a { font-size: 12px; }
.public-fields { gap: 10px; margin: 19px 0; }
.public-fields div { padding: 13px; }
.public-fields dt { font-size: 11px; }
.public-fields dd { font-size: 12px; }
.research-block { padding: 15px; border-left-color: var(--portrait-violet); background: linear-gradient(90deg, rgba(71,64,155,.14), rgba(27,95,117,.08)); }
.research-block h3, .research-block p { font-size: 12px; }
.title-bars { gap: 13px 24px; }
.title-bars > div { grid-template-columns: 92px 1fr 55px; font-size: 12px; }
.title-bars > div > div { height: 10px; }
.title-bars > div:nth-child(4n + 1) i { background: linear-gradient(90deg, #4f8dff, #55d8f4); }
.title-bars > div:nth-child(4n + 2) i { background: linear-gradient(90deg, #8b75ff, #cf7cff); }
.title-bars > div:nth-child(4n + 3) i { background: linear-gradient(90deg, #42c99a, #79e3af); }
.title-bars > div:nth-child(4n) i { background: linear-gradient(90deg, #ff9b5f, #ffd166); }
.title-bars strong { font-size: 11px; }
.keyword-cloud { gap: 10px 12px; min-height: 72px; }
.keyword-cloud span { border-radius: 5px; border-color: rgba(108,197,235,.2); background: linear-gradient(135deg, rgba(38,135,169,.14), rgba(103,78,177,.1)); font-size: calc(11px * var(--weight)); }

.student-view { --student-blue: #5b8cff; --student-cyan: #55d8f4; --student-green: #62dfae; --student-amber: #ffd166; }
.student-filter-panel { padding: 17px 18px; }
.student-filter-head strong { font-size: 14px; }
.student-filter-head span, .student-filters label span { font-size: 11px; }
.student-filters button { height: 39px; padding: 0 17px; color: #041b2a; background: linear-gradient(135deg, #55d8f4, #62dfae); }
.student-metrics { gap: 14px; }
.student-metric {
  position: relative;
  min-height: 116px;
  padding: 17px;
  border-color: color-mix(in srgb, var(--tone) 29%, transparent);
  background: linear-gradient(145deg, color-mix(in srgb, var(--tone) 11%, rgba(8,34,62,.9)), rgba(5,23,49,.75));
}
.student-metric::after { content: ''; position: absolute; inset: auto 16px 0; height: 2px; background: linear-gradient(90deg, transparent, var(--tone), transparent); box-shadow: 0 0 14px var(--tone); }
.student-metric .metric-icon { width: 48px; height: 48px; border-radius: 8px; box-shadow: inset 0 0 18px color-mix(in srgb, var(--tone) 10%, transparent); }
.student-metric small { font-size: 12px; }
.student-metric strong { margin-top: 5px; font-size: 30px; text-shadow: 0 0 18px color-mix(in srgb, var(--tone) 26%, transparent); }
.student-metric strong i { font-size: 12px; }
.student-metric em { margin-top: 7px; font-size: 10px; }
.student-metric.cyan { --tone: var(--portrait-violet); }
.student-analytics-grid { grid-template-columns: minmax(0, 1.35fr) minmax(330px, .65fr); gap: 14px; }
.student-analytics-grid > .panel { min-height: 360px; padding: 18px; }
.student-chart-panel, .student-progress-panel, .major-distribution-panel, .comparison-panel { background: linear-gradient(145deg, rgba(8,37,68,.82), rgba(6,24,50,.73)); }
.radar-chart-panel { background: linear-gradient(145deg, rgba(27,39,83,.76), rgba(7,25,51,.74)); }
.student-trend-chart, .student-radar-chart { height: 285px; }
.progress-list { gap: 17px; }
.progress-list > div { gap: 8px 14px; font-size: 12px; }
.progress-list i { height: 10px; }
.progress-list > div:nth-child(1) b { background: linear-gradient(90deg, #4f8dff, #55d8f4); box-shadow: 0 0 12px rgba(85,216,244,.25); }
.progress-list > div:nth-child(2) b { background: linear-gradient(90deg, #8b75ff, #c77dff); box-shadow: 0 0 12px rgba(139,117,255,.24); }
.progress-list > div:nth-child(3) b { background: linear-gradient(90deg, #42c99a, #7ae3af); box-shadow: 0 0 12px rgba(98,223,174,.24); }
.status-distribution { margin-top: 21px; padding-top: 17px; }
.status-title, .status-row { font-size: 11px; }
.status-row { grid-template-columns: 70px 1fr 38px; gap: 10px; margin-top: 11px; }
.status-row i { height: 9px; }
.status-row strong, .status-title em { font-size: 10px; }
.major-bars { gap: 17px; }
.major-bars > div { grid-template-columns: 110px 1fr 62px; gap: 11px; font-size: 11px; }
.major-bars i { height: 11px; }
.major-bars > div:nth-child(5n + 1) b { background: linear-gradient(90deg, #4f8dff, #55d8f4); }
.major-bars > div:nth-child(5n + 2) b { background: linear-gradient(90deg, #8b75ff, #c77dff); }
.major-bars > div:nth-child(5n + 3) b { background: linear-gradient(90deg, #42c99a, #7ae3af); }
.major-bars > div:nth-child(5n + 4) b { background: linear-gradient(90deg, #ff8a65, #ffd166); }
.major-bars > div:nth-child(5n) b { background: linear-gradient(90deg, #ef6f92, #ff8fbd); }
.major-bars strong { font-size: 11px; }
.demo-insight { margin-top: 22px; padding: 13px; border-color: rgba(255,209,102,.24); background: linear-gradient(90deg, rgba(126,86,27,.14), rgba(85,54,126,.1)); font-size: 11px; }
.demo-insight strong { font-size: 11px; }
.comparison-panel { padding: 18px; }
table { font-size: 12px; }
th, td { padding: 13px 12px; }
th { color: rgba(229,245,255,.6); background: #0a2c4d; }
tbody tr:hover { background: rgba(76,164,205,.08); }
.student-table-footer { font-size: 10px; }
@media (max-width: 1000px) {
  .teacher-layout, .student-analytics-grid { grid-template-columns: 1fr; }
  .visual-overview { grid-template-columns: 1fr; }
  .metric-grid { grid-template-columns: repeat(2, 1fr); }
  .student-filters { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 680px) {
  .page-header { align-items: flex-start; flex-direction: column; }
  .page-tabs { width: 100%; }
  .page-tabs button { flex: 1; justify-content: center; }
  .student-source-bar { align-items: flex-start; flex-wrap: wrap; }
  .student-source-bar > div { min-width: 210px; }
  .demo-badge { margin-left: 27px; }
  .filters, .student-filters { grid-template-columns: 1fr; }
  .title-bars, .score-bars { grid-template-columns: 1fr; }
  .metric-grid { grid-template-columns: 1fr 1fr; }
  .student-metric { min-height: 92px; padding: 11px; }
  .student-metric .metric-icon { width: 34px; height: 34px; }
  .student-metric strong { font-size: 21px; }
  .student-filter-head > div { align-items: flex-start; flex-direction: column; gap: 2px; }
  .student-analytics-grid > .panel { min-height: 260px; }
  .comparison-panel { padding: 12px; }
  .teacher-layout { min-height: auto; }
  .page-header { min-height: auto; padding: 15px; }
  .page-header::after { display: none; }
  h1 { font-size: 26px; }
  .visual-overview .panel { min-height: 330px; }
  .origin-map, .teacher-radar, .achievement-chart, .student-trend-chart, .student-radar-chart { height: 245px; }
}

/* 画像与分析扩展：沿用现有大屏骨架，强化图表层级和对象联动。 */
.teacher-signal-panel { background: linear-gradient(150deg, rgba(9,38,69,.88), rgba(6,24,49,.8)); }
.visual-overview { grid-template-columns: minmax(0, 1.18fr) minmax(320px, .82fr); }
.teacher-scatter { width: 100%; height: 252px; }
.analysis-callout { display: flex; align-items: flex-start; gap: 8px; margin-top: 8px; padding: 10px 12px; border: 1px solid rgba(232,184,95,.24); border-radius: 6px; color: rgba(238,249,255,.74); background: rgba(77,58,27,.14); font-size: 12px; line-height: 1.6; }
.analysis-callout svg { flex: 0 0 auto; color: #e8b85f; }
.analysis-callout span { display: flex; flex-direction: column; }
.analysis-callout strong { color: #f2c66e; }
.teacher-analysis-panel { padding: 18px; }
.analysis-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
.analysis-grid > div { padding: 15px; border: 1px solid rgba(91,184,226,.13); border-radius: 6px; background: rgba(8,35,65,.55); }
.analysis-grid span { color: rgba(238,249,255,.48); font-size: 11px; }
.analysis-grid strong { display: block; margin: 6px 0 10px; color: #f6fbff; font-size: 21px; }
.analysis-grid i { display: block; height: 7px; overflow: hidden; border-radius: 4px; background: rgba(255,255,255,.06); }
.analysis-grid b { display: block; height: 100%; border-radius: inherit; background: linear-gradient(90deg, #4ed7e4, #63d6b5); }
.analysis-grid p { margin: 0; color: rgba(238,249,255,.45); font-size: 10px; line-height: 1.6; }
.student-structure-panel { grid-column: 1 / -1; background: linear-gradient(145deg, rgba(10,45,72,.86), rgba(8,27,52,.78)); }
.student-structure-chart, .student-heatmap-chart, .student-box-chart { width: 100%; height: 285px; }
.student-detail-grid { display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(340px, .65fr); gap: 14px; }
.student-detail-grid > .panel { min-height: 330px; padding: 18px; }
.student-profile-cards { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 9px; }
.student-profile-card { min-height: 72px; display: grid; grid-template-columns: 42px minmax(0, 1fr) auto; align-items: center; gap: 10px; padding: 10px; border: 1px solid rgba(91,184,226,.15); border-radius: 6px; color: #eef9ff; background: rgba(9,39,69,.62); cursor: pointer; text-align: left; }
.student-profile-card:hover { border-color: rgba(85,216,244,.42); background: rgba(25,75,103,.48); transform: translateY(-1px); }
.profile-avatar { width: 38px; height: 38px; display: grid; place-items: center; border-radius: 50%; color: #c9f7ff; background: linear-gradient(145deg, rgba(78,215,228,.35), rgba(85,92,177,.36)); font-weight: 700; }
.profile-copy { min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.profile-copy strong { font-size: 12px; }
.profile-copy small { overflow: hidden; color: rgba(238,249,255,.44); font-size: 9px; text-overflow: ellipsis; white-space: nowrap; }
.profile-score { display: flex; flex-direction: column; align-items: flex-end; gap: 5px; }
.profile-score b { color: #e8b85f; font-size: 16px; }
.profile-score em { padding: 2px 6px; border-radius: 8px; color: #63d6b5; background: rgba(99,214,181,.1); font-size: 8px; font-style: normal; }
.profile-score em.medium { color: #e8b85f; background: rgba(232,184,95,.1); }
.profile-score em.high { color: #f07c78; background: rgba(240,124,120,.1); }
.insight-stack { display: flex; flex-direction: column; gap: 10px; }
.insight-stack p { position: relative; margin: 0; padding: 12px 12px 12px 30px; border: 1px solid rgba(78,215,228,.12); border-radius: 6px; color: rgba(238,249,255,.68); background: rgba(8,38,64,.55); font-size: 11px; line-height: 1.65; }
.insight-stack p span { position: absolute; top: 17px; left: 13px; width: 7px; height: 7px; border-radius: 50%; background: #4ed7e4; box-shadow: 0 0 10px rgba(78,215,228,.7); }
.warning-link { margin-top: 15px; display: inline-flex; align-items: center; gap: 7px; min-height: 36px; padding: 0 12px; border: 1px solid rgba(232,184,95,.32); border-radius: 5px; color: #f2c66e; background: rgba(104,72,24,.14); cursor: pointer; }
.student-drawer-backdrop { position: fixed; inset: 0; z-index: 420; background: rgba(2,10,22,.72); }
.student-drawer { position: absolute; top: 0; right: 0; width: min(470px, 92vw); height: 100%; overflow-y: auto; padding: 28px; border-left: 1px solid rgba(78,215,228,.3); background: #0a2239; box-shadow: -20px 0 60px rgba(0,0,0,.36); }
.drawer-close { position: absolute; top: 16px; right: 16px; width: 32px; height: 32px; border: 1px solid rgba(255,255,255,.1); border-radius: 50%; color: #fff; background: rgba(255,255,255,.04); cursor: pointer; font-size: 20px; }
.student-drawer h2 { margin: 7px 0 3px; font-size: 24px; }
.student-drawer > p { color: rgba(238,249,255,.52); font-size: 12px; }
.drawer-metrics { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin: 22px 0 14px; }
.drawer-metrics div { padding: 13px; border: 1px solid rgba(91,184,226,.15); border-radius: 6px; background: rgba(8,39,67,.7); }
.drawer-metrics strong, .drawer-metrics span { display: block; }
.drawer-metrics strong { color: #f3c66d; font-size: 19px; }
.drawer-metrics span { margin-top: 4px; color: rgba(238,249,255,.42); font-size: 9px; }
.drawer-status { display: flex; align-items: center; gap: 7px; padding: 11px; border: 1px solid rgba(99,214,181,.22); border-radius: 6px; color: #84e4c5; background: rgba(42,116,91,.12); font-size: 11px; }
.drawer-status.medium { color: #e8b85f; border-color: rgba(232,184,95,.24); background: rgba(108,76,28,.12); }
.drawer-status.high { color: #f28b87; border-color: rgba(240,124,120,.25); background: rgba(118,44,46,.12); }
.student-drawer h3 { margin: 24px 0 14px; font-size: 14px; }
.growth-timeline { position: relative; margin: 0; padding: 0 0 0 20px; list-style: none; }
.growth-timeline::before { content: ''; position: absolute; top: 4px; bottom: 5px; left: 4px; width: 1px; background: rgba(78,215,228,.3); }
.growth-timeline li { position: relative; display: flex; flex-direction: column; gap: 3px; padding: 0 0 20px 10px; }
.growth-timeline li::before { content: ''; position: absolute; top: 4px; left: -20px; width: 9px; height: 9px; border-radius: 50%; background: #4ed7e4; box-shadow: 0 0 10px rgba(78,215,228,.6); }
.growth-timeline b { color: #6ddce8; font-size: 9px; }
.growth-timeline span { font-size: 12px; }
.growth-timeline small { color: rgba(238,249,255,.42); font-size: 10px; }
@media (max-width: 1000px) {
  .student-detail-grid, .analysis-grid { grid-template-columns: 1fr; }
  .visual-overview { grid-template-columns: 1fr; }
  .student-structure-panel { grid-column: auto; }
}
@media (max-width: 680px) {
  .student-profile-cards { grid-template-columns: 1fr; }
  .student-structure-chart, .student-heatmap-chart, .student-box-chart, .teacher-scatter { height: 245px; }
}

/* 1920×1080 主视图：压缩说明性占位，让图表成为首屏主体。 */
.portrait-page {
  --portrait-cyan: #4cc9d7;
  --portrait-blue: #5b8def;
  --portrait-violet: #5b8def;
  --portrait-green: #46c2a8;
  --portrait-amber: #e5b85c;
  gap: 12px;
}
.page-header {
  min-height: 58px;
  align-items: center;
  padding: 0 4px 10px;
  border: 0;
  border-bottom: 1px solid rgba(88, 186, 215, .16);
  border-radius: 0;
  background: transparent;
  box-shadow: none;
}
.page-header::before, .page-header::after { display: none; }
.page-title { display: flex; align-items: baseline; gap: 14px; }
.page-title h1 { margin: 0; font-size: 24px; text-shadow: none; }
.page-title span { color: rgba(223, 241, 255, .45); font-size: 11px; }
.header-actions { display: flex; align-items: center; gap: 8px; }
.header-refresh {
  width: 38px;
  height: 38px;
  display: grid;
  place-items: center;
  border: 1px solid rgba(76, 201, 215, .22);
  border-radius: 6px;
  color: rgba(215, 246, 250, .72);
  background: rgba(7, 34, 58, .62);
  cursor: pointer;
}
.page-tabs { padding: 3px; }
.page-tabs button { min-height: 38px; padding: 0 14px; }
.page-tabs button.active {
  border-color: rgba(76, 201, 215, .4);
  background: rgba(48, 126, 158, .22);
  box-shadow: inset 0 0 16px rgba(76, 201, 215, .06);
}
.view-section { gap: 12px; }
.panel { background: linear-gradient(145deg, rgba(8, 35, 64, .78), rgba(6, 25, 49, .74)); }
.panel::before { border-color: rgba(76, 201, 215, .55); }
.panel::after { border-color: rgba(91, 141, 239, .34); }
.metric-grid { gap: 12px; }
:deep(.metric-card) { min-height: 92px; padding: 14px 16px; }
:deep(.metric-card)::after { display: none; }
:deep(.metric-card strong) { font-size: 27px; }

.student-filter-panel {
  display: grid;
  grid-template-columns: 128px minmax(0, 1fr);
  align-items: end;
  gap: 16px;
  padding: 12px 14px;
}
.student-filter-head { min-height: 54px; margin: 0; flex-direction: column; align-items: flex-start; justify-content: space-between; }
.student-filter-head > div { display: block; }
.filter-reset { padding: 4px 7px; }
.student-filters { gap: 10px; }
.student-filters select, .student-filters button { height: 36px; }
.student-metric { min-height: 92px; padding: 13px 15px; }
.student-metric::after { opacity: .58; }
.student-metric .metric-icon { width: 42px; height: 42px; }
.student-metric strong { font-size: 27px; }
.student-metric.blue { --tone: #5b8def; }
.student-metric.cyan { --tone: #4cc9d7; }
.student-metric.green { --tone: #46c2a8; }
.student-metric.amber { --tone: #e5b85c; }

.student-analytics-grid {
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: 12px;
}
.student-analytics-grid > .panel { min-height: 318px; padding: 14px 16px; }
.student-structure-panel { grid-column: span 7; background: linear-gradient(145deg, rgba(8, 39, 67, .84), rgba(7, 27, 51, .74)); }
.trend-chart-panel { grid-column: span 5; }
.radar-chart-panel { grid-column: span 4; background: linear-gradient(145deg, rgba(12, 40, 70, .82), rgba(7, 27, 51, .74)); }
.student-progress-panel { grid-column: span 4; }
.major-distribution-panel { grid-column: span 4; }
.heatmap-panel { grid-column: span 7; }
.boxplot-panel { grid-column: span 5; }
.student-structure-chart, .student-trend-chart, .student-radar-chart, .student-heatmap-chart, .student-box-chart { height: 252px; }
.panel-head { margin-bottom: 9px; }
.panel-head h2 { margin-bottom: 3px; font-size: 15px; }
.demo-insight { border-color: rgba(70, 194, 168, .18); background: rgba(34, 103, 91, .1); }
.demo-insight svg, .demo-insight strong { color: #67cfb7; }
.student-detail-grid { grid-template-columns: minmax(0, 2fr) minmax(320px, 1fr); }

@media (max-width: 1300px) {
  .student-analytics-grid { grid-template-columns: repeat(6, minmax(0, 1fr)); }
  .student-structure-panel, .trend-chart-panel, .heatmap-panel, .boxplot-panel { grid-column: span 6; }
  .radar-chart-panel, .student-progress-panel, .major-distribution-panel { grid-column: span 3; }
  .student-filter-panel { grid-template-columns: 1fr; }
  .student-filter-head { min-height: auto; flex-direction: row; align-items: center; }
}
@media (max-width: 760px) {
  .page-title span { display: none; }
  .student-analytics-grid { grid-template-columns: 1fr; }
  .student-analytics-grid > .panel { grid-column: auto; }
}


.cross-query-row { display: flex; gap: 10px; margin: 8px 0 10px; align-items: center; }
.cross-input { flex: 1; height: 38px; padding: 0 12px; border-radius: 6px; border: 1px solid rgba(100,216,241,.35); background: rgba(6,24,48,.55); color: #eaf7ff; font-size: 14px; outline: none; }
.cross-input:focus { border-color: #5fd8f4; }
.cross-btn { height: 38px; padding: 0 16px; border: 1px solid rgba(100,216,241,.5); border-radius: 6px; background: rgba(24,102,126,.45); color: #dff7ff; font-size: 14px; cursor: pointer; }
.cross-btn:hover { background: rgba(32,130,158,.6); }
.cross-candidates { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 4px 0 6px; }
.cross-candidates-label { font-size: 12px; color: rgba(210,238,255,.72); }
.cross-chip { padding: 5px 10px; border: 1px solid rgba(100,216,241,.32); border-radius: 14px; background: rgba(24,102,126,.2); color: #c9f5ff; font-size: 12px; cursor: pointer; }
.cross-chip:hover, .cross-chip.active { border-color: #5fd8f4; background: rgba(32,130,158,.38); color: #ffffff; }
/* ===== 2026-12-24 视觉焕新：多色极光 + 热力 / 词云可视化 ===== */
.portrait-page {
  --portrait-cyan: #22d3ee;
  --portrait-blue: #4f8dff;
  --portrait-violet: #a78bfa;
  --portrait-green: #34d399;
  --portrait-amber: #fbbf24;
  --portrait-coral: #fb7185;
}
.portrait-page::before {
  background-image:
    radial-gradient(900px 480px at 4% -8%, rgba(34, 211, 238, .14), transparent 62%),
    radial-gradient(820px 460px at 96% 2%, rgba(167, 139, 250, .18), transparent 64%),
    radial-gradient(760px 500px at 52% 108%, rgba(244, 114, 182, .1), transparent 62%),
    linear-gradient(rgba(94, 190, 235, .028) 1px, transparent 1px),
    linear-gradient(90deg, rgba(94, 190, 235, .028) 1px, transparent 1px);
  background-size: auto, auto, auto, 34px 34px, 34px 34px;
}
.panel {
  border-color: rgba(129, 169, 255, .2);
  background: linear-gradient(150deg, rgba(11, 38, 76, .84), rgba(8, 22, 54, .78));
  box-shadow: inset 0 1px rgba(255, 255, 255, .035), 0 14px 36px rgba(0, 7, 24, .18);
}
.panel::before { border-color: rgba(34, 211, 238, .75); }
.panel::after { border-color: rgba(167, 139, 250, .58); }
.panel-head h2 {
  background: linear-gradient(90deg, #f6fcff 0%, #bce9ff 58%, #c4b5fd 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}
.panel-head > svg { color: #c084fc; }
:deep(.metric-card) {
  background: linear-gradient(145deg, color-mix(in srgb, var(--metric-tone) 17%, rgba(10, 34, 70, .92)), rgba(7, 23, 56, .8));
  box-shadow: inset 0 1px rgba(255, 255, 255, .045), 0 14px 30px rgba(0, 7, 24, .16);
}
:deep(.metric-card)::after {
  border-color: color-mix(in srgb, var(--metric-tone) 50%, transparent);
  box-shadow: inset 0 0 0 7px color-mix(in srgb, var(--metric-tone) 8%, transparent), 0 0 18px color-mix(in srgb, var(--metric-tone) 28%, transparent);
}
:deep(.metric-card strong) {
  color: #fff;
  text-shadow: 0 0 20px color-mix(in srgb, var(--metric-tone) 48%, transparent);
}
.page-tabs button.active {
  border-color: rgba(167, 139, 250, .55);
  background: linear-gradient(135deg, rgba(34, 211, 238, .24), rgba(167, 139, 250, .26));
  box-shadow: inset 0 0 18px rgba(167, 139, 250, .1), 0 0 18px rgba(96, 165, 250, .14);
}
.teacher-list > button.active {
  border-color: rgba(129, 140, 248, .5);
  background: linear-gradient(90deg, rgba(34, 211, 238, .2), rgba(167, 139, 250, .16));
  box-shadow: inset 3px 0 #22d3ee, 0 0 16px rgba(96, 165, 250, .1);
}
.avatar {
  color: #7dd3fc;
  background: linear-gradient(145deg, rgba(34, 211, 238, .24), rgba(167, 139, 250, .24));
}
.profile-avatar { background: linear-gradient(145deg, rgba(34, 211, 238, .4), rgba(167, 139, 250, .42)); }
.title-bars > div > div { background: rgba(255, 255, 255, .06); }
.title-bars i { box-shadow: 0 0 10px rgba(96, 165, 250, .25); }
.analysis-grid > div {
  border-color: rgba(129, 140, 248, .18);
  background: linear-gradient(145deg, rgba(12, 40, 78, .66), rgba(8, 25, 56, .55));
}
.analysis-grid b { background: linear-gradient(90deg, #22d3ee, #34d399); }
.keyword-count {
  padding: 2px 8px;
  border: 1px solid rgba(167, 139, 250, .28);
  border-radius: 10px;
  color: #a5b4fc;
  background: rgba(139, 92, 246, .12);
  font-size: 10px;
  letter-spacing: .08em;
  white-space: nowrap;
}
.keyword-cloud-chart { width: 100%; height: 236px; }
.keyword-panel .keyword-cloud { min-height: 0; }
.student-view {
  --student-blue: #4f8dff;
  --student-cyan: #22d3ee;
  --student-green: #34d399;
  --student-amber: #fb923c;
}
.student-metric.blue { --tone: #4f8dff; }
.student-metric.cyan { --tone: #a78bfa; }
.student-metric.green { --tone: #34d399; }
.student-metric.amber { --tone: #fb923c; }
.student-metric {
  background: linear-gradient(145deg, color-mix(in srgb, var(--tone) 16%, rgba(10, 34, 70, .92)), rgba(7, 23, 56, .78));
}
.insight-stack p {
  border-color: rgba(129, 140, 248, .2);
  background: linear-gradient(90deg, rgba(34, 211, 238, .07), rgba(167, 139, 250, .07));
}
.insight-stack p span { background: #c084fc; box-shadow: 0 0 10px rgba(192, 132, 252, .75); }
.warning-link { border-color: rgba(251, 191, 36, .36); }

/* ===== 布局收紧：教师页底部四块改为 2×2 紧凑网格 ===== */
.teacher-insights-grid {
  display: grid;
  grid-template-columns: repeat(12, minmax(0, 1fr));
  gap: 12px;
  align-items: stretch;
}
.teacher-insights-grid > .panel { min-height: 206px; padding: 14px 16px; }
.teacher-insights-grid .trend-panel { grid-column: span 7; display: flex; flex-direction: column; }
.teacher-insights-grid .title-panel { grid-column: span 5; display: flex; flex-direction: column; }
.teacher-insights-grid .title-panel .title-bars { margin-top: auto; margin-bottom: auto; }
.teacher-insights-grid .keyword-panel { grid-column: span 7; display: flex; flex-direction: column; }
.teacher-insights-grid .teacher-analysis-panel { grid-column: span 5; }
.teacher-insights-grid .panel-head { margin-bottom: 7px; }
.teacher-insights-grid .panel-head p { font-size: 11px; }
.teacher-insights-grid .achievement-chart { height: 174px; }
.teacher-insights-grid .keyword-cloud-chart { height: 178px; }
.teacher-insights-grid .trend-summary { padding: 0; }
.teacher-insights-grid .trend-summary strong { font-size: 24px; }
.teacher-insights-grid .title-bars { gap: 11px 22px; margin-top: 8px; }
.teacher-insights-grid .title-bars > div { grid-template-columns: 78px 1fr 50px; }
.teacher-insights-grid .analysis-grid { gap: 9px; margin-top: 6px; }
.teacher-insights-grid .analysis-grid > div { padding: 10px 11px; }
.teacher-insights-grid .analysis-grid strong { margin: 4px 0 8px; font-size: 19px; }
.teacher-insights-grid .analysis-grid p { font-size: 9.5px; line-height: 1.5; }

/* 上部两组面板略收紧，减少无效纵向占地 */
.metric-grid { gap: 10px; }
:deep(.metric-card) { min-height: 80px; padding: 11px 15px; }
:deep(.metric-card > div) { margin-top: 5px; }
:deep(.metric-card strong) { font-size: 25px; }
.visual-overview { gap: 12px; }
.visual-overview .panel { min-height: 356px; padding: 15px 16px; }
.origin-map { height: 238px; }
.teacher-signal-panel .teacher-scatter { height: 218px; }
.teacher-signal-panel .analysis-callout { margin-top: 6px; padding: 8px 10px; font-size: 11px; }
.teacher-layout { min-height: 520px; gap: 12px; }
.teacher-list { max-height: 520px; }
@media (max-width: 1100px) {
  .teacher-insights-grid { grid-template-columns: 1fr; }
  .teacher-insights-grid .trend-panel,
  .teacher-insights-grid .title-panel,
  .teacher-insights-grid .keyword-panel,
  .teacher-insights-grid .teacher-analysis-panel { grid-column: auto; }
}

/* ===== 教师画像布局收拢：检索目录 + 选中教师档案 / 雷达 / 跨系统同屏 ===== */
.teacher-insights-grid .keyword-panel { grid-column: 1 / -1; }
.teacher-insights-grid .keyword-cloud-chart { height: 204px; }
.teacher-workbench {
  display: grid;
  grid-template-columns: 296px minmax(0, 1fr);
  gap: 12px;
  align-items: stretch;
}
.teacher-workbench .directory-panel {
  height: 548px;
  min-height: 0;
  display: flex;
  flex-direction: column;
  padding: 14px 14px 12px;
}
.teacher-workbench .directory-panel .panel-head { margin-bottom: 8px; }
.teacher-workbench .filters { grid-template-columns: 1fr 94px 110px; gap: 6px; margin-bottom: 8px; }
.teacher-workbench .filters label { padding: 0 7px; border-radius: 5px; }
.teacher-workbench .filters input, .teacher-workbench .filters select { height: 34px; font-size: 11px; }
.teacher-workbench .teacher-list { max-height: none; flex: 1; min-height: 0; overflow-y: auto; gap: 4px; }
.teacher-workbench .teacher-list > button { min-height: 45px; padding: 6px 8px; gap: 8px; }
.teacher-workbench .avatar { width: 30px; height: 30px; border-radius: 6px; }
.teacher-workbench .teacher-line strong { font-size: 12.5px; }
.teacher-workbench .teacher-line small { font-size: 9.5px; }
.teacher-workbench .profile-state { padding: 2px 5px; font-size: 9px; }
.teacher-focus { min-width: 0; height: 548px; display: flex; flex-direction: column; gap: 12px; }
.teacher-focus .detail-panel { flex: 0 0 auto; padding: 13px 16px 13px; }
.teacher-focus .teacher-detail-head { padding-bottom: 10px; gap: 10px; }
.teacher-focus .detail-avatar { width: 46px; height: 46px; border-radius: 10px; }
.teacher-focus .teacher-detail-head h2 { margin-bottom: 2px; font-size: 20px; }
.teacher-focus .teacher-detail-head p { font-size: 11px; }
.teacher-focus .teacher-detail-head a { font-size: 11px; white-space: nowrap; }
.teacher-focus .public-fields.teacher-fields {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 7px;
  margin: 11px 0 0;
}
.teacher-focus .teacher-fields > div { padding: 7px 9px; border-radius: 5px; background: rgba(255, 255, 255, .022); }
.teacher-focus .teacher-fields > div.wide { grid-column: 1 / -1; }
.teacher-focus .teacher-fields dt { margin-bottom: 2px; font-size: 10px; }
.teacher-focus .teacher-fields dd { font-size: 11.5px; line-height: 1.5; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.teacher-focus .teacher-fields > div.wide dd { white-space: normal; overflow: visible; }
.teacher-focus-row {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: minmax(0, .92fr) minmax(0, 1.08fr);
  gap: 12px;
}
.teacher-focus-row > .panel {
  min-height: 0;
  padding: 12px 15px 10px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.teacher-focus-row .panel-head { margin-bottom: 6px; }
.teacher-focus-row .panel-head h2 { margin-bottom: 2px; font-size: 15px; }
.teacher-focus-row .panel-head p { font-size: 10.5px; }
.teacher-focus-row .teacher-radar { flex: 1; min-height: 196px; height: auto; width: 100%; }
.teacher-focus-row .radar-panel .map-note { margin-top: 2px; font-size: 9.5px; }
.teacher-focus-row .cross-system-panel { overflow-y: auto; }
.teacher-focus-row .cross-query-row { margin: 4px 0 6px; gap: 8px; }
.teacher-focus-row .cross-input { height: 34px; padding: 0 10px; font-size: 12px; }
.teacher-focus-row .cross-btn { height: 34px; padding: 0 12px; font-size: 12px; }
.teacher-focus-row .cross-candidates { gap: 5px; margin: 2px 0 4px; }
.teacher-focus-row .cross-candidates-label { font-size: 10.5px; }
.teacher-focus-row .cross-chip { padding: 4px 8px; border-radius: 12px; font-size: 11px; }
.teacher-focus-row .public-fields.cross-fields { display: flex; flex-direction: column; gap: 6px; margin: 6px 0 4px; }
.teacher-focus-row .cross-fields > div {
  padding: 7px 9px;
  border: 1px solid rgba(87, 181, 213, .1);
  border-radius: 5px;
  background: rgba(255, 255, 255, .02);
}
.teacher-focus-row .cross-fields dt { margin-bottom: 2px; font-size: 10px; }
.teacher-focus-row .cross-fields dd { font-size: 11px; line-height: 1.55; }
.teacher-focus-row .cross-fields dd span { display: inline-block; margin-right: 8px; }
.teacher-focus-row .map-note { margin-top: 2px; font-size: 10px; }
.cross-idle {
  margin-top: 4px;
  padding: 10px 12px;
  border: 1px dashed rgba(129, 169, 255, .22);
  border-radius: 6px;
  color: rgba(214, 238, 255, .48);
  background: rgba(8, 28, 54, .35);
  font-size: 11px;
  line-height: 1.6;
}
.teacher-focus-row .empty-small.compact,
.teacher-focus .empty-small.compact { padding: 12px 8px; font-size: 11px; }
.teacher-focus .empty-detail.compact { min-height: 150px; }
@media (max-width: 1100px) {
  .teacher-workbench { grid-template-columns: 1fr; }
  .teacher-workbench .directory-panel { height: 420px; }
  .teacher-focus { height: auto; }
  .teacher-focus-row { grid-template-columns: 1fr; }
  .teacher-focus-row .teacher-radar { height: 240px; }
}
/* ===== 2026-12-24 学生画像配色焕新：清透多色体系 ===== */
.view-section.student-view {
  --student-blue: #38bdf8;
  --student-cyan: #a78bfa;
  --student-green: #34d399;
  --student-amber: #fb923c;
}
.student-view .student-metric.blue { --tone: #38bdf8; }
.student-view .student-metric.cyan { --tone: #a78bfa; }
.student-view .student-metric.green { --tone: #34d399; }
.student-view .student-metric.amber { --tone: #fb923c; }
.student-view .student-metric {
  position: relative;
  overflow: hidden;
  min-height: 104px;
  padding: 14px 16px;
  border-radius: 12px;
  border-color: color-mix(in srgb, var(--tone) 38%, transparent);
  background:
    radial-gradient(320px 130px at 4% 0%, color-mix(in srgb, var(--tone) 26%, transparent), transparent 68%),
    linear-gradient(145deg, color-mix(in srgb, var(--tone) 13%, rgba(8, 30, 64, .94)), rgba(5, 18, 44, .88));
  box-shadow: 0 14px 34px rgba(0, 6, 24, .3), inset 0 1px rgba(255, 255, 255, .07);
}
.student-view .student-metric::after {
  inset: auto 14px 0;
  height: 2px;
  opacity: .85;
  background: linear-gradient(90deg, transparent, var(--tone) 30%, #fff 50%, var(--tone) 70%, transparent);
}
.student-view .student-metric .metric-icon {
  width: 46px;
  height: 46px;
  border-radius: 11px;
  color: #fff;
  border: 1px solid color-mix(in srgb, var(--tone) 55%, transparent);
  background: linear-gradient(145deg, color-mix(in srgb, var(--tone) 78%, #0b2448), color-mix(in srgb, var(--tone) 32%, #0b2448));
  box-shadow: 0 8px 20px color-mix(in srgb, var(--tone) 26%, transparent), inset 0 1px rgba(255, 255, 255, .22);
}
.student-view .student-metric small { color: color-mix(in srgb, var(--tone) 42%, #eaf2ff); font-size: 12px; letter-spacing: .03em; }
.student-view .student-metric strong { color: #fff; font-size: 29px; text-shadow: 0 0 22px color-mix(in srgb, var(--tone) 55%, transparent); }
.student-view .student-metric strong i { color: color-mix(in srgb, var(--tone) 55%, #dfeaff); }
.student-view .student-metric em { color: color-mix(in srgb, var(--tone) 45%, #cfe3ff); opacity: .92; }

.student-view .student-analytics-grid > .panel,
.student-view .student-detail-grid > .panel,
.student-view .comparison-panel,
.student-view .student-filter-panel {
  border-radius: 10px;
  box-shadow: inset 0 1px rgba(255, 255, 255, .045), 0 14px 34px rgba(0, 6, 24, .24);
}
.student-view .student-filter-panel {
  border-color: rgba(56, 189, 248, .24);
  background:
    radial-gradient(460px 150px at 0% 0%, rgba(56, 189, 248, .14), transparent 68%),
    radial-gradient(360px 150px at 100% 100%, rgba(167, 139, 250, .13), transparent 65%),
    linear-gradient(135deg, rgba(8, 32, 64, .86), rgba(8, 25, 56, .78));
}
.student-view .student-filter-panel::before { border-color: rgba(56, 189, 248, .8); }
.student-view .student-filter-panel::after { border-color: rgba(232, 121, 249, .5); }
.student-view .filter-reset { border-color: rgba(167, 139, 250, .34); color: #ddd6fe; background: rgba(124, 92, 246, .14); }
.student-view .filter-reset:hover { color: #fff; border-color: rgba(192, 132, 252, .65); background: rgba(139, 92, 246, .24); }
.student-view .student-filters select { border-color: rgba(125, 160, 255, .28); background: linear-gradient(180deg, #0c2e55, #0a2447); }
.student-view .student-filters button { color: #04151f; font-weight: 700; background: linear-gradient(135deg, #38bdf8, #a78bfa 55%, #f472b6); box-shadow: 0 8px 22px rgba(99, 102, 241, .28); }
.student-view .student-filters button:hover { filter: brightness(1.07); }

.student-view .student-structure-panel {
  background: radial-gradient(520px 210px at 6% 0%, rgba(34, 211, 238, .16), transparent 64%), linear-gradient(145deg, rgba(9, 36, 70, .9), rgba(6, 24, 50, .82));
}
.student-view .student-structure-panel::before { border-color: rgba(34, 211, 238, .86); }
.student-view .student-structure-panel::after { border-color: rgba(52, 211, 153, .58); }
.student-view .student-structure-panel .panel-head > svg { color: #22d3ee; }
.student-view .trend-chart-panel {
  background: radial-gradient(470px 200px at 90% 0%, rgba(56, 189, 248, .17), transparent 64%), radial-gradient(320px 160px at 0% 100%, rgba(251, 113, 133, .1), transparent 68%), linear-gradient(145deg, rgba(9, 35, 68, .9), rgba(6, 24, 50, .82));
}
.student-view .trend-chart-panel::before { border-color: rgba(56, 189, 248, .82); }
.student-view .trend-chart-panel::after { border-color: rgba(251, 113, 133, .58); }
.student-view .radar-chart-panel {
  background: radial-gradient(460px 230px at 82% 6%, rgba(192, 132, 252, .22), transparent 64%), linear-gradient(145deg, rgba(20, 30, 76, .9), rgba(8, 22, 52, .84));
}
.student-view .radar-chart-panel::before { border-color: rgba(192, 132, 252, .86); }
.student-view .radar-chart-panel::after { border-color: rgba(244, 114, 182, .58); }
.student-view .radar-chart-panel .panel-head > svg { color: #e879f9; }
.student-view .student-progress-panel {
  background: radial-gradient(420px 210px at 0% 0%, rgba(52, 211, 153, .17), transparent 65%), linear-gradient(145deg, rgba(8, 35, 64, .9), rgba(6, 24, 50, .82));
}
.student-view .student-progress-panel::before { border-color: rgba(52, 211, 153, .82); }
.student-view .student-progress-panel::after { border-color: rgba(163, 230, 53, .5); }
.student-view .student-progress-panel .panel-head > svg { color: #34d399; }
.student-view .major-distribution-panel {
  background: radial-gradient(420px 210px at 100% 0%, rgba(251, 146, 60, .17), transparent 65%), linear-gradient(145deg, rgba(9, 33, 66, .9), rgba(6, 23, 49, .82));
}
.student-view .major-distribution-panel::before { border-color: rgba(251, 146, 60, .84); }
.student-view .major-distribution-panel::after { border-color: rgba(251, 191, 36, .55); }
.student-view .major-distribution-panel .panel-head > svg { color: #fb923c; }
.student-view .heatmap-panel {
  background: radial-gradient(520px 210px at 12% 0%, rgba(244, 114, 182, .15), transparent 64%), radial-gradient(420px 180px at 96% 100%, rgba(34, 211, 238, .13), transparent 66%), linear-gradient(145deg, rgba(9, 34, 68, .9), rgba(6, 23, 48, .82));
}
.student-view .heatmap-panel::before { border-color: rgba(244, 114, 182, .84); }
.student-view .heatmap-panel::after { border-color: rgba(34, 211, 238, .58); }
.student-view .boxplot-panel {
  background: radial-gradient(480px 210px at 90% 0%, rgba(251, 191, 36, .14), transparent 64%), linear-gradient(145deg, rgba(10, 34, 68, .9), rgba(6, 23, 48, .82));
}
.student-view .boxplot-panel::before { border-color: rgba(251, 191, 36, .84); }
.student-view .boxplot-panel::after { border-color: rgba(251, 113, 133, .55); }

.student-view .progress-list > div:nth-child(1) b { background: linear-gradient(90deg, #0ea5e9, #38bdf8, #22d3ee); box-shadow: 0 0 14px rgba(56, 189, 248, .45); }
.student-view .progress-list > div:nth-child(2) b { background: linear-gradient(90deg, #a855f7, #c084fc, #f472b6); box-shadow: 0 0 14px rgba(192, 132, 252, .45); }
.student-view .progress-list > div:nth-child(3) b { background: linear-gradient(90deg, #10b981, #34d399, #a3e635); box-shadow: 0 0 14px rgba(52, 211, 153, .42); }
.student-view .status-row { --status-tone: #34d399; }
.student-view .status-row.attention { --status-tone: #fbbf24; }
.student-view .status-row.risk { --status-tone: #fb7185; }
.student-view .status-row b { background: linear-gradient(90deg, color-mix(in srgb, var(--status-tone) 62%, #ffffff), var(--status-tone)); box-shadow: 0 0 10px color-mix(in srgb, var(--status-tone) 38%, transparent); }
.student-view .major-bars > div:nth-child(5n + 1) b { background: linear-gradient(90deg, #0ea5e9, #38bdf8, #67e8f9); box-shadow: 0 0 12px rgba(56, 189, 248, .4); }
.student-view .major-bars > div:nth-child(5n + 2) b { background: linear-gradient(90deg, #7c3aed, #a78bfa, #e879f9); box-shadow: 0 0 12px rgba(167, 139, 250, .4); }
.student-view .major-bars > div:nth-child(5n + 3) b { background: linear-gradient(90deg, #059669, #34d399, #a3e635); box-shadow: 0 0 12px rgba(52, 211, 153, .38); }
.student-view .major-bars > div:nth-child(5n + 4) b { background: linear-gradient(90deg, #f97316, #fb923c, #fbbf24); box-shadow: 0 0 12px rgba(251, 146, 60, .38); }
.student-view .major-bars > div:nth-child(5n) b { background: linear-gradient(90deg, #e11d48, #fb7185, #f9a8d4); box-shadow: 0 0 12px rgba(251, 113, 133, .38); }
.student-view .demo-insight { border-color: rgba(251, 146, 60, .26); background: linear-gradient(90deg, rgba(251, 146, 60, .13), rgba(168, 85, 247, .1)); color: rgba(238, 245, 255, .72); }
.student-view .demo-insight svg, .student-view .demo-insight strong { color: #fdba74; }

.student-view .student-profiles-panel {
  background: radial-gradient(480px 180px at 0 0, rgba(56, 189, 248, .13), transparent 65%), linear-gradient(145deg, rgba(9, 35, 68, .9), rgba(6, 24, 50, .82));
}
.student-view .student-profiles-panel::before { border-color: rgba(56, 189, 248, .82); }
.student-view .student-profiles-panel::after { border-color: rgba(167, 139, 250, .58); }
.student-view .student-insight-panel {
  background: radial-gradient(440px 180px at 100% 0, rgba(192, 132, 252, .15), transparent 65%), linear-gradient(145deg, rgba(14, 30, 72, .9), rgba(7, 22, 52, .82));
}
.student-view .student-insight-panel::before { border-color: rgba(192, 132, 252, .84); }
.student-view .student-insight-panel::after { border-color: rgba(52, 211, 153, .52); }
.student-view .student-insight-panel .panel-head > svg { color: #e879f9; }
.student-view .student-profile-card {
  border-color: rgba(125, 160, 255, .18);
  background: linear-gradient(135deg, rgba(12, 40, 78, .78), rgba(8, 25, 55, .7));
}
.student-view .student-profile-card:hover { border-color: rgba(56, 189, 248, .5); background: linear-gradient(135deg, rgba(22, 66, 115, .72), rgba(30, 36, 92, .72)); box-shadow: 0 10px 24px rgba(0, 8, 28, .3); }
.student-view .profile-avatar { color: #fff; background: linear-gradient(145deg, #22d3ee, #6366f1 55%, #e879f9); box-shadow: 0 6px 16px rgba(56, 189, 248, .28); }
.student-view .profile-score b { color: #fbbf24; text-shadow: 0 0 14px rgba(251, 191, 36, .35); }
.student-view .comparison-panel {
  background: radial-gradient(520px 180px at 94% 0, rgba(167, 139, 250, .13), transparent 65%), linear-gradient(145deg, rgba(9, 33, 66, .9), rgba(6, 23, 49, .82));
}
.student-view .comparison-panel::before { border-color: rgba(167, 139, 250, .82); }
.student-view .comparison-panel::after { border-color: rgba(56, 189, 248, .55); }
.student-view table th { color: rgba(232, 245, 255, .76); background: linear-gradient(90deg, #0b2e55, #221f62); }
.student-view tbody tr:hover { background: rgba(99, 102, 241, .12); }
.student-view .level-pill { color: #a5f3fc; border: 1px solid rgba(34, 211, 238, .26); background: rgba(34, 211, 238, .14); }
.student-view .attention-value { color: #fdba74; }
.student-view .student-drawer { background: linear-gradient(180deg, #0a2239, #0d1d43 72%, #141a42); border-left-color: rgba(192, 132, 252, .45); }
.student-view .drawer-metrics strong { color: #fbbf24; }
</style>
