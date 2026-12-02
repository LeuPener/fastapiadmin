<template>
  <div v-loading="loading" class="monitor-page usage-page">
    <ElAlert
      v-if="loadError"
      type="error"
      show-icon
      :closable="false"
      title="用量数据加载失败"
      class="mb-0"
    >
      <div class="flex flex-wrap items-center gap-3">
        <span>{{ loadError }}</span>
        <ElButton link type="primary" @click="refresh()">重试</ElButton>
      </div>
    </ElAlert>

    <section class="monitor-head">
      <div class="monitor-head__status">
        <span class="monitor-dot" :class="hasData ? 'is-success' : 'is-warning'" />
        <div class="min-w-0">
          <div class="monitor-head__title">
            <span>Token 用量与费用</span>
            <FaStatusTag
              :label="summary?.cost_available ? '费用可估算' : '仅 Token'"
              :type="summary?.cost_available ? 'success' : 'warning'"
            />
          </div>
          <p class="monitor-head__desc">
            查看区间内调用次数、Token 消耗与估算费用（按配置单价）
          </p>
          <div class="usage-burn" aria-label="费用燃耗">
            <div class="usage-burn__meta">
              <span class="usage-burn__label">区间估算费用</span>
              <strong class="usage-burn__value">{{ costDisplay }}</strong>
            </div>
            <div class="usage-burn__spark">
              <FaLineChart
                :data="sparkData"
                :x-axis-data="trendLabels"
                height="48px"
                :show-axis-label="false"
                :show-axis-line="false"
                :show-split-line="false"
                :show-tooltip="true"
                :smooth="true"
                :show-area-color="true"
                :is-empty="!sparkData.length"
              />
            </div>
          </div>
        </div>
      </div>
      <div class="monitor-head__actions">
        <ElDatePicker
          v-model="range"
          type="daterange"
          value-format="YYYY-MM-DD"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          :clearable="false"
          @change="refresh()"
        />
        <span class="monitor-updated">更新于 {{ updatedAt }}</span>
        <ElButton :icon="Refresh" :loading="refreshing" @click="refresh()">刷新</ElButton>
      </div>
    </section>

    <ElAlert
      v-if="summary && !summary.cost_available && summary.cost_hint"
      type="warning"
      show-icon
      :closable="false"
      :title="summary.cost_hint"
      class="mb-0"
    />

    <section class="monitor-kpis">
      <FaKpiCard
        v-for="kpi in kpis"
        :key="kpi.key"
        :label="kpi.label"
        :value="kpi.value"
        :suffix="kpi.suffix"
        :icon="kpi.icon"
        :detail="kpi.detail"
        :note="kpi.note"
        :level="kpi.level"
      />
    </section>

    <template v-if="!hasData && !loading">
      <FaEmptyState
        icon="ri:funds-box-line"
        title="所选区间暂无用量"
        description="发起 AI 对话或文档索引后，这里会显示 Token 与费用趋势"
      />
    </template>

    <template v-else>
      <ElRow :gutter="16" class="monitor-row">
        <ElCol :xs="24" :lg="14">
          <ElCard shadow="never" class="monitor-panel">
            <template #header>
              <div class="monitor-panel__head">
                <div class="monitor-panel__title">
                  <FaSvgIcon icon="ri:line-chart-line" />
                  <span>按日 Token 趋势</span>
                </div>
              </div>
            </template>
            <FaLineChart
              :data="tokenSeries"
              :x-axis-data="trendLabels"
              height="280px"
              :smooth="true"
              :show-area-color="true"
              :is-empty="!tokenSeries.length"
            />
          </ElCard>
        </ElCol>
        <ElCol :xs="24" :lg="10">
          <ElCard shadow="never" class="monitor-panel">
            <template #header>
              <div class="monitor-panel__head">
                <div class="monitor-panel__title">
                  <FaSvgIcon icon="ri:cpu-line" />
                  <span>按模型拆分</span>
                </div>
              </div>
            </template>
            <div v-if="modelBreakdown.length" class="usage-rank">
              <div v-for="item in modelBreakdown" :key="item.key" class="usage-rank__row">
                <div class="usage-rank__head">
                  <span class="truncate">{{ item.label }}</span>
                  <strong>{{ formatInt(item.total_tokens) }} tok</strong>
                </div>
                <ElProgress
                  :percentage="tokenPercent(item.total_tokens)"
                  :stroke-width="8"
                  :show-text="false"
                />
                <div class="usage-rank__foot">
                  <span>{{ item.call_count }} 次</span>
                  <span>{{ formatCost(item.estimated_cost) }}</span>
                </div>
              </div>
            </div>
            <FaEmptyState v-else icon="ri:cpu-line" title="暂无模型拆分" compact />
          </ElCard>
        </ElCol>
      </ElRow>

      <ElRow :gutter="16" class="monitor-row">
        <ElCol :xs="24" :lg="10">
          <ElCard shadow="never" class="monitor-panel">
            <template #header>
              <div class="monitor-panel__head">
                <div class="monitor-panel__title">
                  <FaSvgIcon icon="ri:user-line" />
                  <span>按用户拆分</span>
                </div>
              </div>
            </template>
            <div v-if="userBreakdown.length" class="usage-rank">
              <div v-for="item in userBreakdown" :key="item.key" class="usage-rank__row">
                <div class="usage-rank__head">
                  <span class="truncate">{{ item.label }}</span>
                  <strong>{{ formatInt(item.total_tokens) }} tok</strong>
                </div>
                <ElProgress
                  :percentage="tokenPercent(item.total_tokens)"
                  :stroke-width="8"
                  :show-text="false"
                  status="success"
                />
              </div>
            </div>
            <FaEmptyState v-else icon="ri:user-line" title="暂无用户拆分" compact />
          </ElCard>
        </ElCol>
        <ElCol :xs="24" :lg="14">
          <ElCard shadow="never" class="monitor-panel">
            <template #header>
              <div class="monitor-panel__head">
                <div class="monitor-panel__title">
                  <FaSvgIcon icon="ri:list-check-2" />
                  <span>最近明细</span>
                </div>
              </div>
            </template>
            <ElTable :data="listItems" stripe size="small" empty-text="暂无明细">
              <ElTableColumn prop="created_time" label="时间" min-width="160" />
              <ElTableColumn prop="username" label="用户" min-width="100" />
              <ElTableColumn prop="scene" label="场景" width="100" />
              <ElTableColumn prop="model" label="模型" min-width="140" show-overflow-tooltip />
              <ElTableColumn prop="total_tokens" label="Token" width="90" />
              <ElTableColumn label="费用" width="100">
                <template #default="{ row }">
                  {{ formatCost(row.estimated_cost) }}
                </template>
              </ElTableColumn>
            </ElTable>
          </ElCard>
        </ElCol>
      </ElRow>
    </template>
  </div>
</template>

<script setup lang="ts">
import { Refresh } from "@element-plus/icons-vue";
import {
  AiUsageAPI,
  type UsageBreakdownItem,
  type UsageListItem,
  type UsageSummary,
  type UsageTrendPoint,
} from "@/api/module_ai/usage";

defineOptions({ name: "AiUsageDashboard" });

function defaultRange(): [string, string] {
  const end = new Date();
  const start = new Date();
  start.setDate(end.getDate() - 6);
  const fmt = (d: Date) => d.toISOString().slice(0, 10);
  return [fmt(start), fmt(end)];
}

const range = ref<[string, string]>(defaultRange());
const loading = ref(false);
const refreshing = ref(false);
const loadError = ref("");
const updatedAt = ref("-");
const summary = ref<UsageSummary | null>(null);
const trend = ref<UsageTrendPoint[]>([]);
const modelBreakdown = ref<UsageBreakdownItem[]>([]);
const userBreakdown = ref<UsageBreakdownItem[]>([]);
const listItems = ref<UsageListItem[]>([]);

const hasData = computed(() => (summary.value?.call_count || 0) > 0);
const trendLabels = computed(() =>
  trend.value.map((t) => String(t.day ?? "").slice(5))
);
const tokenSeries = computed(() => trend.value.map((t) => t.total_tokens || 0));
const sparkData = computed(() =>
  trend.value.map((t) => (t.estimated_cost == null ? t.total_tokens || 0 : t.estimated_cost))
);

const costDisplay = computed(() => {
  if (!summary.value) return "—";
  if (!summary.value.cost_available || summary.value.estimated_cost == null) return "未配置单价";
  const cur = summary.value.currency || "CNY";
  return `${cur} ${summary.value.estimated_cost.toFixed(4)}`;
});

const kpis = computed(() => {
  const s = summary.value;
  return [
    {
      key: "calls",
      label: "调用次数",
      value: formatInt(s?.call_count || 0),
      icon: "ri:chat-smile-2-line",
      detail: "区间合计",
      note: "chat + embedding",
      level: "primary" as const,
    },
    {
      key: "tokens",
      label: "合计 Token",
      value: formatInt(s?.total_tokens || 0),
      icon: "ri:hashtag",
      detail: `输入 ${formatInt(s?.prompt_tokens || 0)}`,
      note: `输出 ${formatInt(s?.completion_tokens || 0)}`,
      level: "success" as const,
    },
    {
      key: "cost",
      label: "估算费用",
      value:
        s?.cost_available && s.estimated_cost != null ? s.estimated_cost.toFixed(4) : "—",
      suffix: s?.cost_available ? s.currency || "" : "",
      icon: "ri:money-cny-circle-line",
      detail: s?.cost_available ? "按配置单价" : "需配置单价",
      note: s?.cost_hint || "",
      level: (s?.cost_available ? "warning" : "danger") as "warning" | "danger",
    },
    {
      key: "mix",
      label: "场景占比",
      value: formatInt(s?.chat_tokens || 0),
      suffix: " chat",
      icon: "ri:pie-chart-2-line",
      detail: `embedding ${formatInt(s?.embedding_tokens || 0)}`,
      note: "Token 口径",
      level: "" as const,
    },
  ];
});

function formatInt(n: number) {
  return new Intl.NumberFormat("zh-CN").format(n || 0);
}

function formatCost(v: number | null | undefined) {
  if (v == null) return "—";
  return v.toFixed(4);
}

function tokenPercent(tokens: number) {
  const max = Math.max(...modelBreakdown.value.map((i) => i.total_tokens), 1);
  return Math.round((tokens / max) * 100);
}

function queryParams() {
  const [date_from, date_to] = range.value;
  return { date_from, date_to };
}

async function refresh() {
  refreshing.value = true;
  loading.value = true;
  loadError.value = "";
  try {
    const params = queryParams();
    const [s, t, m, u, list] = await Promise.all([
      AiUsageAPI.summary(params),
      AiUsageAPI.trend(params),
      AiUsageAPI.breakdown({ ...params, by: "model" }),
      AiUsageAPI.breakdown({ ...params, by: "user" }),
      AiUsageAPI.list({ ...params, page_no: 1, page_size: 20 }),
    ]);
    summary.value = s.data?.data ?? null;
    trend.value = t.data?.data || [];
    modelBreakdown.value = m.data?.data || [];
    userBreakdown.value = u.data?.data || [];
    listItems.value = list.data?.data?.items || [];
    updatedAt.value = new Date().toLocaleTimeString("zh-CN", { hour12: false });
  } catch (e: any) {
    loadError.value = e?.message || "请求失败";
  } finally {
    loading.value = false;
    refreshing.value = false;
  }
}

onMounted(() => {
  refresh();
});
</script>

<style scoped lang="scss">
.usage-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 16px;
}

.monitor-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 16px;
  border-radius: 12px;
  border: 1px solid var(--fa-border-subtle);
  background: var(--fa-surface);
}

.monitor-head__status {
  display: flex;
  gap: 12px;
  min-width: 0;
  flex: 1;
}

.monitor-dot {
  width: 10px;
  height: 10px;
  margin-top: 8px;
  border-radius: 999px;
  background: var(--fa-gray-400);
  flex-shrink: 0;

  &.is-success {
    background: var(--fa-success);
  }
  &.is-warning {
    background: var(--fa-warning);
  }
  &.is-danger {
    background: var(--fa-danger);
  }
}

.monitor-head__title {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  font-weight: 600;
  color: var(--fa-text-1);
}

.monitor-head__desc {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--fa-text-3);
}

.monitor-head__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
}

.monitor-updated {
  font-size: 12px;
  color: var(--fa-text-3);
}

.usage-burn {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 16px;
  margin-top: 12px;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--fa-surface-2);
}

.usage-burn__label {
  display: block;
  font-size: 12px;
  color: var(--fa-text-3);
}

.usage-burn__value {
  display: block;
  margin-top: 2px;
  font-size: 20px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
  color: var(--el-color-primary);
}

.usage-burn__spark {
  flex: 1;
  min-width: 160px;
  max-width: 360px;
}

.monitor-kpis {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.monitor-row {
  row-gap: 16px;
}

.monitor-panel {
  border-radius: 12px;
  border-color: var(--fa-border-subtle);
  background: var(--fa-surface);
  width: 100%;
  height: 100%;
}

.monitor-panel__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.monitor-panel__title {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 15px;
  font-weight: 600;
  color: var(--fa-text-1);
}

.usage-rank {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.usage-rank__row {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.usage-rank__head,
.usage-rank__foot {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  font-size: 13px;
}

.usage-rank__head {
  color: var(--fa-text-1);
}

.usage-rank__foot {
  color: var(--fa-text-3);
  font-size: 12px;
}

@media (max-width: 1100px) {
  .monitor-kpis {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .monitor-kpis {
    grid-template-columns: 1fr;
  }
}
</style>
