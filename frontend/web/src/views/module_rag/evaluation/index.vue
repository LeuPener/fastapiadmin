<!-- RAG 评测：题集维护 + 跑批 + 报告 -->
<template>
  <div class="eval-page">
    <ElTabs v-model="activeTab" class="eval-tabs">
      <ElTabPane label="题集" name="cases">
        <FaTablePage
          v-model:show-search-bar="showSearchBar"
          v-model:columns="columnChecks"
          :loading="loading"
          @refresh="refreshData"
        >
          <template #search>
            <FaSearchBar
              v-show="showSearchBar"
              v-model="searchForm"
              :items="searchItems"
              :is-expand="false"
              :show-expand="false"
              :show-reset="true"
              :show-search="true"
              @search="handleSearch"
              @reset="onResetSearch"
            />
          </template>

          <template #header-left>
            <div class="flex flex-wrap items-center gap-2">
              <ElButton
                v-auth="'module_rag:evaluation:create'"
                type="primary"
                @click="openCaseDialog()"
              >
                新建用例
              </ElButton>
              <ElButton
                v-auth="'module_rag:evaluation:execute'"
                type="success"
                plain
                @click="openRunDialog"
              >
                跑批评测
              </ElButton>
              <ElButton
                v-auth="'module_rag:evaluation:delete'"
                type="danger"
                plain
                :disabled="!selectedIds.length"
                :loading="batchDeleting"
                @click="handleBatchDelete"
              >
                删除
              </ElButton>
            </div>
          </template>

          <FaTable
            mobile-cards
            ref="faTableRef"
            row-key="id"
            :loading="loading"
            :error="error"
            :data="data"
            :columns="columns"
            :pagination="pagination"
            @retry="getData"
            @selection-change="onTableSelectionChange"
            @pagination:size-change="handleSizeChange"
            @pagination:current-change="handleCurrentChange"
          >
            <template #empty>
              <FaEmptyState
                icon="ri:questionnaire-line"
                title="暂无评测用例"
                description="先添加问题与 gold 文档，再跑检索 / 生成评测"
              >
                <ElButton
                  v-auth="'module_rag:evaluation:create'"
                  type="primary"
                  size="small"
                  @click="openCaseDialog()"
                >
                  新建用例
                </ElButton>
              </FaEmptyState>
            </template>
            <template #mobile-card="{ row, selected, toggle }">
              <div class="flex items-start justify-between gap-2">
                <ElCheckbox class="mt-0.5 shrink-0" :model-value="selected" @change="toggle" />
                <div class="min-w-0 flex-1 text-sm font-medium line-clamp-2">{{ row.question }}</div>
                <FaStatusTag :type="row.enabled ? 'success' : 'info'" :label="row.enabled ? '启用' : '停用'" />
              </div>
              <div class="mt-2 text-xs text-g-600">
                gold: {{ formatGold(row.gold_targets) }}
              </div>
              <div class="mobile-card-actions">
                <ElButton link type="primary" size="small" @click="openCaseDialog(row)">编辑</ElButton>
                <ElButton link type="danger" size="small" @click="deleteRow(row)">删除</ElButton>
              </div>
            </template>
          </FaTable>
        </FaTablePage>
      </ElTabPane>

      <ElTabPane label="运行报告" name="runs">
        <div class="runs-panel">
          <div class="flex items-center justify-between mb-3 gap-2 flex-wrap">
            <p class="text-sm text-g-600 m-0">查看历史跑批汇总与逐题明细</p>
            <ElButton :loading="runsLoading" @click="loadRuns">刷新</ElButton>
          </div>

          <ElTable
            v-loading="runsLoading"
            :data="runs"
            stripe
            row-key="id"
            empty-text="暂无运行记录"
            @row-click="(row: EvalRunTable) => openRunDetail(row)"
          >
            <ElTableColumn prop="id" label="ID" width="72" />
            <ElTableColumn prop="modes" label="模式" width="110" />
            <ElTableColumn prop="case_count" label="题数" width="72" />
            <ElTableColumn label="Hit@K" width="90">
              <template #default="{ row }">{{ fmtScore(row.hit_at_k) }}</template>
            </ElTableColumn>
            <ElTableColumn label="MRR" width="90">
              <template #default="{ row }">{{ fmtScore(row.mrr) }}</template>
            </ElTableColumn>
            <ElTableColumn label="Faith." width="90">
              <template #default="{ row }">{{ fmtScore(row.faithfulness_avg) }}</template>
            </ElTableColumn>
            <ElTableColumn label="Relev." width="90">
              <template #default="{ row }">{{ fmtScore(row.relevancy_avg) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="status" label="状态" width="100" />
            <ElTableColumn prop="created_time" label="时间" min-width="160" />
          </ElTable>

          <div v-if="activeRun" class="run-detail mt-4">
            <ElAlert
              v-if="activeRun.error_message"
              type="error"
              :title="activeRun.error_message"
              show-icon
              :closable="false"
              class="mb-3"
            />
            <div class="kpi-row">
              <div class="kpi"><span>Hit@K</span><strong>{{ fmtScore(activeRun.hit_at_k) }}</strong></div>
              <div class="kpi"><span>MRR</span><strong>{{ fmtScore(activeRun.mrr) }}</strong></div>
              <div class="kpi"><span>Faithfulness</span><strong>{{ fmtScore(activeRun.faithfulness_avg) }}</strong></div>
              <div class="kpi"><span>Relevancy</span><strong>{{ fmtScore(activeRun.relevancy_avg) }}</strong></div>
              <div class="kpi"><span>Correctness</span><strong>{{ fmtScore(activeRun.correctness_avg) }}</strong></div>
            </div>
            <ElTable :data="activeRun.items || []" stripe size="small" class="mt-3" empty-text="无明细">
              <ElTableColumn prop="case_id" label="用例" width="72" />
              <ElTableColumn prop="question" label="问题" min-width="160" show-overflow-tooltip />
              <ElTableColumn label="命中" width="72">
                <template #default="{ row }">
                  <span v-if="row.hit == null">—</span>
                  <FaStatusTag v-else :type="row.hit ? 'success' : 'danger'" :label="row.hit ? '是' : '否'" />
                </template>
              </ElTableColumn>
              <ElTableColumn prop="rank" label="排名" width="72" />
              <ElTableColumn prop="generated_answer" label="生成答案" min-width="160" show-overflow-tooltip />
              <ElTableColumn prop="reference_answer" label="参考答案" min-width="140" show-overflow-tooltip />
              <ElTableColumn label="F/R/C" width="120">
                <template #default="{ row }">
                  {{ fmtScore(row.faithfulness) }}/{{ fmtScore(row.relevancy) }}/{{ fmtScore(row.correctness) }}
                </template>
              </ElTableColumn>
              <ElTableColumn prop="judge_error" label="Judge错误" min-width="120" show-overflow-tooltip />
            </ElTable>
          </div>
        </div>
      </ElTabPane>
    </ElTabs>

    <!-- 用例编辑 -->
    <ElDialog
      v-model="caseDialogVisible"
      :title="editingCaseId ? '编辑用例' : '新建用例'"
      width="640px"
      align-center
      destroy-on-close
    >
      <ElForm label-position="top" @submit.prevent>
        <ElFormItem label="问题" required>
          <ElInput v-model="caseForm.question" type="textarea" :rows="2" maxlength="2000" show-word-limit />
        </ElFormItem>
        <ElFormItem label="Gold 目标（检索命中文档）">
          <div class="gold-list">
            <div v-for="(g, idx) in goldRows" :key="idx" class="gold-row">
              <ElInputNumber
                v-model="g.document_id"
                :min="1"
                :controls="false"
                placeholder="文档 ID"
                class="gold-row__doc"
              />
              <ElInputNumber
                v-model="g.chunk_index"
                :min="0"
                :controls="false"
                placeholder="分块(可选)"
                class="gold-row__chunk"
              />
              <ElButton link type="danger" @click="removeGoldRow(idx)">删除</ElButton>
            </div>
            <ElButton type="primary" link @click="addGoldRow">+ 添加目标</ElButton>
            <p class="gold-hint">填写知识库文档 ID；分块序号可选。仅生成评测可不填。</p>
          </div>
        </ElFormItem>
        <ElFormItem label="参考答案（生成评测 / Judge Correctness）">
          <ElInput v-model="caseForm.reference_answer" type="textarea" :rows="3" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="caseForm.remark" maxlength="500" show-word-limit />
        </ElFormItem>
        <ElFormItem label="启用">
          <ElSwitch v-model="caseForm.enabled" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="caseDialogVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="caseSaving" @click="saveCase">保存</ElButton>
      </template>
    </ElDialog>

    <!-- 跑批 -->
    <ElDialog v-model="runDialogVisible" title="跑批评测" width="520px" align-center destroy-on-close>
      <ElAlert
        type="warning"
        show-icon
        :closable="false"
        title="生成评测与 Judge 会额外调用大模型，产生费用与耗时；单次建议 ≤50 题。"
        class="mb-3"
      />
      <ElForm label-position="top">
        <ElFormItem label="模式">
          <ElRadioGroup v-model="runForm.modes">
            <ElRadioButton value="retrieval">仅检索</ElRadioButton>
            <ElRadioButton value="generation">仅生成</ElRadioButton>
            <ElRadioButton value="both">检索+生成</ElRadioButton>
          </ElRadioGroup>
        </ElFormItem>
        <ElFormItem label="Top K">
          <ElInputNumber v-model="runForm.top_k" :min="1" :max="50" />
        </ElFormItem>
        <ElFormItem label="启用 Judge">
          <ElSwitch
            v-model="runForm.judge_enabled"
            :disabled="runForm.modes === 'retrieval'"
          />
          <span class="ml-2 text-xs text-g-600">仅生成 / both 时生效</span>
        </ElFormItem>
        <ElFormItem v-if="selectedIds.length" label="范围">
          <FaStatusTag type="info" :label="`已选 ${selectedIds.length} 题（否则跑全部启用用例）`" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="runDialogVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="runSubmitting" @click="submitRun">开始跑批</ElButton>
      </template>
    </ElDialog>
  </div>
</template>

<script setup lang="ts">
import EvaluationAPI, {
  type EvalCaseForm,
  type EvalCaseTable,
  type EvalMode,
  type EvalRunTable,
  type GoldTarget,
} from "@/api/module_rag/evaluation";
import type { SearchFormItem } from "@/components/forms/fa-search-bar/index.vue";
import FaSearchBar from "@/components/forms/fa-search-bar/index.vue";
import {
  renderTableOperationCell,
  resolveStatusColumns,
  type TableOperationAction,
} from "@utils";
import { ElMessage, ElMessageBox } from "element-plus";

defineOptions({ name: "RagEvaluation", inheritAttrs: false });

const activeTab = ref("cases");
const showSearchBar = ref(true);
const searchForm = ref<{ keyword?: string; enabled?: boolean }>({
  keyword: undefined,
  enabled: undefined,
});

const searchItems = computed<SearchFormItem[]>(() => [
  {
    label: "关键字",
    key: "keyword",
    type: "input",
    placeholder: "问题关键字",
    clearable: true,
    span: 8,
  },
]);

const { selectedIds, batchDeleting, onTableSelectionChange } = useTableSelection<EvalCaseTable>();

function formatGold(targets?: GoldTarget[] | null) {
  if (!targets?.length) return "—";
  return targets
    .map((t) => (t.chunk_index == null ? `doc:${t.document_id}` : `doc:${t.document_id}#${t.chunk_index}`))
    .join(", ");
}

function fmtScore(v?: number | null) {
  if (v == null || Number.isNaN(v)) return "—";
  return Number(v).toFixed(3);
}

function buildRowActions(row: EvalCaseTable): TableOperationAction[] {
  return [
    {
      key: "edit",
      label: "编辑",
      artType: "edit",
      perm: "module_rag:evaluation:create",
      run: () => openCaseDialog(row),
    },
    {
      key: "delete",
      label: "删除",
      artType: "delete",
      perm: "module_rag:evaluation:delete",
      run: () => void deleteRow(row),
    },
  ];
}

const {
  columns,
  columnChecks,
  data,
  loading,
  error,
  pagination,
  getData,
  replaceSearchParams,
  resetSearchParams,
  handleSizeChange,
  handleCurrentChange,
  refreshData,
  refreshCreate,
  refreshUpdate,
  refreshRemove,
} = useTable({
  core: {
    apiFn: EvaluationAPI.listCase,
    apiParams: { page_no: 1, page_size: 10, keyword: undefined },
    columnsFactory: resolveStatusColumns(() => [
      { type: "selection", width: 48, fixed: "left" },
      { type: "globalIndex", width: 56, label: "序号" },
      { prop: "question", label: "问题", minWidth: 200, showOverflowTooltip: true },
      {
        prop: "gold_targets",
        label: "Gold",
        minWidth: 140,
        formatter: (row: EvalCaseTable) => formatGold(row.gold_targets),
      },
      {
        prop: "reference_answer",
        label: "参考答案",
        minWidth: 140,
        showOverflowTooltip: true,
        formatter: (row: EvalCaseTable) => row.reference_answer || "—",
      },
      {
        prop: "enabled",
        label: "启用",
        width: 80,
        formatter: (row: EvalCaseTable) => (row.enabled ? "是" : "否"),
      },
      {
        prop: "operation",
        label: "操作",
        width: 140,
        fixed: "right",
        formatter: (row: EvalCaseTable) => renderTableOperationCell(buildRowActions(row)),
      },
    ]),
  },
});

function handleSearch() {
  replaceSearchParams({ ...searchForm.value });
}
function onResetSearch() {
  searchForm.value = { keyword: undefined, enabled: undefined };
  resetSearchParams();
}

async function handleBatchDelete() {
  if (!selectedIds.value.length) return;
  await ElMessageBox.confirm(`确认删除选中的 ${selectedIds.value.length} 条用例？`, "提示", {
    type: "warning",
  });
  batchDeleting.value = true;
  try {
    await EvaluationAPI.deleteCase(selectedIds.value);
    ElMessage.success("删除成功");
    refreshRemove();
  } finally {
    batchDeleting.value = false;
  }
}

async function deleteRow(row: EvalCaseTable) {
  if (!row.id) return;
  await ElMessageBox.confirm("确认删除该用例？", "提示", { type: "warning" });
  await EvaluationAPI.deleteCase([row.id]);
  ElMessage.success("删除成功");
  refreshRemove();
}

const caseDialogVisible = ref(false);
const caseSaving = ref(false);
const editingCaseId = ref<number | null>(null);
const caseForm = ref<EvalCaseForm>({
  question: "",
  gold_targets: [],
  reference_answer: "",
  enabled: true,
  remark: "",
});

type GoldRow = { document_id: number | undefined; chunk_index: number | undefined };
const goldRows = ref<GoldRow[]>([{ document_id: undefined, chunk_index: undefined }]);

function addGoldRow() {
  goldRows.value.push({ document_id: undefined, chunk_index: undefined });
}
function removeGoldRow(idx: number) {
  goldRows.value.splice(idx, 1);
  if (!goldRows.value.length) addGoldRow();
}

function openCaseDialog(row?: EvalCaseTable) {
  if (row?.id) {
    editingCaseId.value = row.id;
    caseForm.value = {
      question: row.question || "",
      gold_targets: row.gold_targets || [],
      reference_answer: row.reference_answer || "",
      enabled: row.enabled !== false,
      remark: row.remark || "",
    };
    const targets = row.gold_targets || [];
    goldRows.value = targets.length
      ? targets.map((t) => ({
          document_id: t.document_id,
          chunk_index: t.chunk_index == null ? undefined : t.chunk_index,
        }))
      : [{ document_id: undefined, chunk_index: undefined }];
  } else {
    editingCaseId.value = null;
    caseForm.value = {
      question: "",
      gold_targets: [],
      reference_answer: "",
      enabled: true,
      remark: "",
    };
    goldRows.value = [{ document_id: undefined, chunk_index: undefined }];
  }
  caseDialogVisible.value = true;
}

async function saveCase() {
  if (!caseForm.value.question?.trim()) {
    ElMessage.warning("请填写问题");
    return;
  }
  const gold: GoldTarget[] = [];
  for (const row of goldRows.value) {
    if (row.document_id == null || Number.isNaN(Number(row.document_id))) continue;
    const docId = Number(row.document_id);
    if (docId < 1) {
      ElMessage.error("文档 ID 必须是大于 0 的整数");
      return;
    }
    const entry: GoldTarget = { document_id: docId };
    if (row.chunk_index != null && !Number.isNaN(Number(row.chunk_index))) {
      entry.chunk_index = Number(row.chunk_index);
    }
    gold.push(entry);
  }
  caseSaving.value = true;
  try {
    const body: EvalCaseForm = {
      ...caseForm.value,
      gold_targets: gold,
      reference_answer: caseForm.value.reference_answer || null,
    };
    if (editingCaseId.value) {
      await EvaluationAPI.updateCase(editingCaseId.value, body);
      ElMessage.success("更新成功");
      refreshUpdate();
    } else {
      await EvaluationAPI.createCase(body);
      ElMessage.success("创建成功");
      refreshCreate();
    }
    caseDialogVisible.value = false;
  } finally {
    caseSaving.value = false;
  }
}

const runDialogVisible = ref(false);
const runSubmitting = ref(false);
const runForm = ref<{ modes: EvalMode; top_k: number; judge_enabled: boolean }>({
  modes: "retrieval",
  top_k: 5,
  judge_enabled: false,
});

function openRunDialog() {
  runForm.value = { modes: "retrieval", top_k: 5, judge_enabled: false };
  runDialogVisible.value = true;
}

async function submitRun() {
  runSubmitting.value = true;
  try {
    const res = await EvaluationAPI.runEval({
      modes: runForm.value.modes,
      top_k: runForm.value.top_k,
      judge_enabled: runForm.value.modes === "retrieval" ? false : runForm.value.judge_enabled,
      case_ids: selectedIds.value.length ? selectedIds.value : null,
    });
    const run = res.data?.data;
    ElMessage.success(run?.status === "completed" ? "跑批完成" : `跑批结束：${run?.status || "unknown"}`);
    runDialogVisible.value = false;
    activeTab.value = "runs";
    await loadRuns();
    if (run?.id) await openRunDetail(run);
  } catch (e: unknown) {
    const msg = e instanceof Error ? e.message : "跑批失败";
    ElMessage.error(msg);
  } finally {
    runSubmitting.value = false;
  }
}

const runsLoading = ref(false);
const runs = ref<EvalRunTable[]>([]);
const activeRun = ref<EvalRunTable | null>(null);

async function loadRuns() {
  runsLoading.value = true;
  try {
    const res = await EvaluationAPI.listRun({ page_no: 1, page_size: 20 });
    runs.value = res.data?.data?.items || [];
  } finally {
    runsLoading.value = false;
  }
}

async function openRunDetail(row: EvalRunTable) {
  if (!row.id) return;
  const res = await EvaluationAPI.getRunDetail(row.id);
  activeRun.value = res.data?.data ?? null;
}

watch(activeTab, (v) => {
  if (v === "runs" && !runs.value.length) void loadRuns();
});
</script>

<style scoped>
.eval-page {
  height: 100%;
  padding: 12px 16px 16px;
  box-sizing: border-box;
}
.eval-tabs {
  height: 100%;
}
.runs-panel {
  padding: 4px 2px 12px;
}
.kpi-row {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}
.kpi {
  min-width: 110px;
  padding: 10px 14px;
  border-radius: 8px;
  background: var(--el-fill-color-light);
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.kpi span {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.kpi strong {
  font-size: 18px;
}
.gold-list {
  width: 100%;
}
.gold-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.gold-row__doc {
  width: 160px;
}
.gold-row__chunk {
  width: 140px;
}
.gold-hint {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
</style>
