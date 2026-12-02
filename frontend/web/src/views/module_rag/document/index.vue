<!-- RAG 源文件管理：上传 / 列表 / 查看 / 重试 / 删除 -->
<template>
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
        :disabled-search="false"
        :default-expanded="false"
        @search="handleSearch"
        @reset="onResetSearch"
      />
    </template>

    <template #header-left>
      <div class="flex items-center gap-2">
        <ElButton v-auth="'module_rag:document:create'" type="primary" @click="openUploadDialog">
          <ElIcon class="mr-1"><FaSvgIcon icon="ri:upload-2-line" /></ElIcon>
          上传文件
        </ElButton>
        <ElButton
          v-auth="'module_rag:document:delete'"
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
          icon="ri:file-text-line"
          title="暂无源文件"
          description="上传 pdf / docx / md / txt / html 后在这里展示"
        >
          <ElButton
            v-auth="'module_rag:document:create'"
            type="primary"
            size="small"
            @click="openUploadDialog"
          >
            上传文件
          </ElButton>
        </FaEmptyState>
      </template>
      <template #mobile-card="{ row, selected, toggle }">
        <div class="flex items-start justify-between gap-2">
          <ElCheckbox class="mt-0.5 shrink-0" :model-value="selected" @change="toggle" />
          <div class="min-w-0 flex-1">
            <div class="text-sm font-medium truncate">{{ row.title }}</div>
            <div class="mt-0.5 text-xs text-g-600 truncate">{{ row.filename }}</div>
          </div>
          <FaStatusTag type="info" :label="statusLabel(row.status)" />
        </div>
        <div class="mt-2 text-xs text-g-600">
          大小：{{ formatFileSize(row.file_size) }} ·
          {{ formatDateTime(row.created_time) }}
        </div>
        <div class="mobile-card-actions">
          <ElButton
            v-auth="'module_rag:document:query'"
            link
            type="primary"
            size="small"
            @click="openContent(row)"
          >
            查看
          </ElButton>
          <ElButton
            v-if="row.status === 3 || row.status === 0"
            v-auth="'module_rag:document:reindex'"
            link
            type="warning"
            size="small"
            @click="reindexRow(row)"
          >
            重试
          </ElButton>
          <ElButton
            v-auth="'module_rag:document:delete'"
            link
            type="danger"
            size="small"
            @click="deleteRow(row)"
          >
            删除
          </ElButton>
        </div>
      </template>
    </FaTable>

    <!-- 上传弹层 -->
    <ElDialog
      v-model="uploadVisible"
      title="添加知识库源文件"
      width="520px"
      align-center
      destroy-on-close
      :close-on-click-modal="!uploadBusy"
      :close-on-press-escape="!uploadBusy"
      @closed="resetUploadDialog"
    >
      <div class="upload-dialog">
        <p class="upload-dialog__lead">填写标题并选择源文件，索引就绪后即可加入列表。</p>

        <ElForm label-position="top" @submit.prevent>
          <ElFormItem label="标题" required>
            <ElInput
              v-model="uploadTitle"
              maxlength="200"
              show-word-limit
              placeholder="默认取文件名（不含扩展名）"
              :disabled="uploadBusy || uploadPhase === 'ready'"
              clearable
            />
          </ElFormItem>

          <ElFormItem label="上传文件" required>
            <div
              class="upload-drop"
              :class="{
                'is-dragover': dragOver,
                'is-disabled': uploadBusy || uploadPhase === 'ready',
                'has-file': !!uploadFile,
              }"
              @dragenter.prevent="onDragEnter"
              @dragover.prevent="onDragEnter"
              @dragleave.prevent="onDragLeave"
              @drop.prevent="onDrop"
              @click="triggerFilePick"
            >
              <input
                ref="fileInputRef"
                class="hidden-file-input"
                type="file"
                accept=".pdf,.doc,.docx,.md,.txt,.html,.htm,application/pdf,text/plain,text/markdown,text/html"
                :disabled="uploadBusy || uploadPhase === 'ready'"
                @change="onFilePicked"
              />
              <template v-if="!uploadFile">
                <FaSvgIcon icon="ri:upload-cloud-2-line" class="upload-drop__icon" />
                <div class="upload-drop__title">拖拽文件到此处，或点击选择</div>
                <div class="upload-drop__hint">支持 pdf / docx / md / txt / html</div>
              </template>
              <template v-else>
                <FaSvgIcon icon="ri:file-text-line" class="upload-drop__icon is-file" />
                <div class="upload-drop__title truncate">{{ uploadFile.name }}</div>
                <div class="upload-drop__hint">{{ formatFileSize(uploadFile.size) }}</div>
                <ElButton
                  v-if="!uploadBusy && uploadPhase === 'idle'"
                  link
                  type="primary"
                  size="small"
                  class="mt-1"
                  @click.stop="clearPickedFile"
                >
                  更换文件
                </ElButton>
              </template>
            </div>
          </ElFormItem>
        </ElForm>

        <ol class="upload-pipeline" aria-label="索引进度">
          <li
            v-for="step in pipelineSteps"
            :key="step.key"
            class="upload-pipeline__item"
            :class="step.state"
          >
            <span class="upload-pipeline__dot">
              <FaSvgIcon v-if="step.state === 'done'" icon="ri:check-line" />
              <FaSvgIcon v-else-if="step.state === 'active'" icon="ri:loader-4-line" class="spin" />
              <span v-else class="upload-pipeline__num">{{ step.index }}</span>
            </span>
            <div class="min-w-0">
              <div class="upload-pipeline__label">{{ step.label }}</div>
              <div class="upload-pipeline__desc">{{ step.desc }}</div>
            </div>
          </li>
        </ol>

        <ElAlert
          v-if="uploadError"
          type="error"
          show-icon
          :closable="false"
          :title="uploadError"
          class="mt-3"
        />
        <ElAlert
          v-else-if="uploadPhase === 'ready'"
          type="success"
          show-icon
          :closable="false"
          title="索引已完成，可以确定添加"
          class="mt-3"
        />
      </div>

      <template #footer>
        <div class="upload-footer">
          <ElButton :disabled="uploadBusy" @click="uploadVisible = false">取消</ElButton>
          <ElButton
            v-if="uploadPhase === 'idle' || uploadPhase === 'failed'"
            type="primary"
            :disabled="!uploadFile"
            @click="startUpload"
          >
            {{ uploadPhase === "failed" ? "重新上传" : "开始上传" }}
          </ElButton>
          <ElButton
            v-else-if="uploadPhase === 'ready'"
            type="primary"
            @click="confirmUpload"
          >
            确定添加
          </ElButton>
          <ElButton v-else type="primary" disabled :loading="true">
            {{ uploadPhase === "uploading" ? "上传中…" : "处理中…" }}
          </ElButton>
        </div>
      </template>
    </ElDialog>

    <ElDrawer v-model="contentVisible" :title="contentTitle" size="42%" destroy-on-close>
      <div v-loading="contentLoading" class="content-body whitespace-pre-wrap text-sm leading-6">
        {{ contentText || "暂无内容" }}
      </div>
      <template v-if="contentError" #footer>
        <div class="text-xs text-danger">{{ contentError }}</div>
      </template>
    </ElDrawer>
  </FaTablePage>
</template>

<script setup lang="ts">
import DocumentAPI, {
  type DocumentPageQuery,
  type DocumentTable,
} from "@/api/module_rag/document";
import type { SearchFormItem } from "@/components/forms/fa-search-bar/index.vue";
import { ElMessage, ElMessageBox } from "element-plus";
import {
  formatDateTime,
  renderTableOperationCell,
  resolveStatusColumns,
  type TableOperationAction,
} from "@utils";

defineOptions({ name: "RagDocument", inheritAttrs: false });

type SearchForm = { keyword?: string };
type UploadPhase = "idle" | "uploading" | "processing" | "ready" | "failed";

const ALLOWED_EXT = new Set([".pdf", ".doc", ".docx", ".md", ".txt", ".html", ".htm"]);
const POLL_INTERVAL_MS = 1500;
const POLL_MAX_MS = 120_000;

const showSearchBar = ref(true);
const searchForm = ref<SearchForm>({ keyword: undefined });
const fileInputRef = ref<HTMLInputElement | null>(null);
const faTableRef = ref<{ elTableRef?: { clearSelection: () => void } } | null>(null);

const contentVisible = ref(false);
const contentLoading = ref(false);
const contentTitle = ref("文档内容");
const contentText = ref("");
const contentError = ref("");

const uploadVisible = ref(false);
const uploadTitle = ref("");
const uploadFile = ref<File | null>(null);
const uploadPhase = ref<UploadPhase>("idle");
const uploadError = ref("");
const uploadDocId = ref<number | null>(null);
const dragOver = ref(false);
let pollTimer: ReturnType<typeof setTimeout> | null = null;
let pollStartedAt = 0;

const uploadBusy = computed(
  () => uploadPhase.value === "uploading" || uploadPhase.value === "processing"
);

const pipelineSteps = computed(() => {
  const phase = uploadPhase.value;
  // ready 用 4：三步全部 done，避免第 3 步落在 active 一直转圈
  const rank =
    phase === "idle"
      ? 0
      : phase === "uploading"
        ? 1
        : phase === "processing"
          ? 2
          : phase === "ready"
            ? 4
            : phase === "failed"
              ? 2
              : 0;

  const stateOf = (step: number) => {
    if (phase === "ready") return "done" as const;
    if (phase === "failed" && step === 2) return "failed" as const;
    if (rank > step) return "done" as const;
    if (rank === step) return "active" as const;
    return "pending" as const;
  };

  return [
    {
      key: "upload",
      index: "1",
      label: "上传文件",
      desc: rank >= 1 ? "源文件已落盘" : "选择并提交文件",
      state: stateOf(1),
    },
    {
      key: "index",
      index: "2",
      label: "处理中",
      desc:
        phase === "failed"
          ? "索引失败，可重试"
          : phase === "ready"
            ? "解析 / 切分 / 向量化完成"
            : rank >= 2
              ? "解析 / 切分 / 向量化"
              : "等待上传完成",
      state: stateOf(2),
    },
    {
      key: "ready",
      index: "3",
      label: "就绪",
      desc: phase === "ready" ? "可加入知识库列表" : "索引完成后可确定",
      state: stateOf(3),
    },
  ];
});

const { selectedIds, batchDeleting, onTableSelectionChange } =
  useTableSelection<DocumentTable>();

const searchItems = computed<SearchFormItem[]>(() => [
  {
    label: "关键字",
    key: "keyword",
    type: "input",
    placeholder: "标题或文件名",
    clearable: true,
    span: 8,
  },
]);

function statusLabel(status?: number) {
  return ({ 0: "已上传", 1: "处理中", 2: "就绪", 3: "失败" } as Record<number, string>)[
    status ?? 0
  ];
}

function formatFileSize(size?: number) {
  const n = Number(size || 0);
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(2)} MB`;
}

function buildRowActions(row: DocumentTable): TableOperationAction[] {
  const actions: TableOperationAction[] = [
    {
      key: "view",
      label: "查看",
      artType: "view",
      perm: "module_rag:document:query",
      run: () => void openContent(row),
    },
  ];
  if (row.status === 3 || row.status === 0) {
    actions.push({
      key: "reindex",
      label: "重试",
      artType: "edit",
      perm: "module_rag:document:reindex",
      run: () => void reindexRow(row),
    });
  }
  actions.push({
    key: "delete",
    label: "删除",
    artType: "delete",
    perm: "module_rag:document:delete",
    run: () => void deleteRow(row),
  });
  return actions;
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
  refreshRemove,
} = useTable({
  core: {
    apiFn: DocumentAPI.listDocument,
    apiParams: { page_no: 1, page_size: 10, keyword: undefined },
    columnsFactory: resolveStatusColumns(() => [
      { type: "selection", width: 48, fixed: "left" },
      { type: "globalIndex", width: 56, label: "序号" },
      { prop: "title", label: "标题", minWidth: 140, showOverflowTooltip: true },
      { prop: "filename", label: "源文件名", minWidth: 180, showOverflowTooltip: true },
      {
        prop: "file_size",
        label: "大小",
        width: 100,
        formatter: (row: DocumentTable) => formatFileSize(row.file_size),
      },
      {
        prop: "chunk_count",
        label: "分块",
        width: 72,
        formatter: (row: DocumentTable) => String(row.chunk_count ?? 0),
      },
      {
        prop: "status",
        label: "状态",
        width: 96,
        status: {
          0: { type: "info", text: "已上传" },
          1: { type: "warning", text: "处理中" },
          2: { type: "success", text: "就绪" },
          3: { type: "danger", text: "失败" },
        },
      },
      {
        prop: "created_time",
        label: "上传时间",
        width: 190,
        formatter: (row: DocumentTable) => formatDateTime(row.created_time),
        sortable: true,
        showOverflowTooltip: true,
      },
      {
        prop: "operation",
        label: "操作",
        width: 180,
        fixed: "right",
        align: "center",
        formatter: (row: DocumentTable) =>
          renderTableOperationCell(buildRowActions(row), {
            wrapperClass: "inline-flex items-center justify-center gap-1",
          }),
      },
    ]),
  },
});

function handleSearch() {
  replaceSearchParams({
    keyword: searchForm.value.keyword || undefined,
  } as DocumentPageQuery);
  void getData();
}

function onResetSearch() {
  searchForm.value = { keyword: undefined };
  resetSearchParams();
  void getData();
}

function openUploadDialog() {
  resetUploadDialog();
  uploadVisible.value = true;
}

async function resetUploadDialog() {
  const shouldRefresh = uploadDocId.value != null;
  stopPolling();
  uploadTitle.value = "";
  uploadFile.value = null;
  uploadPhase.value = "idle";
  uploadError.value = "";
  uploadDocId.value = null;
  dragOver.value = false;
  if (fileInputRef.value) fileInputRef.value.value = "";
  // 上传已落库但未点「确定」时关闭弹层，仍刷新列表以免漏显
  if (shouldRefresh) await refreshCreate();
}

function triggerFilePick() {
  if (uploadBusy.value || uploadPhase.value === "ready") return;
  fileInputRef.value?.click();
}

function fileExt(name: string) {
  const i = name.lastIndexOf(".");
  return i >= 0 ? name.slice(i).toLowerCase() : "";
}

function acceptFile(file: File | undefined | null) {
  if (!file) return;
  const ext = fileExt(file.name);
  if (!ALLOWED_EXT.has(ext)) {
    ElMessage.warning("文件类型不支持，请上传 pdf / docx / md / txt / html");
    return;
  }
  uploadFile.value = file;
  uploadError.value = "";
  if (uploadPhase.value === "failed") uploadPhase.value = "idle";
  if (!uploadTitle.value.trim()) {
    const stem = file.name.replace(/\.[^.]+$/, "");
    uploadTitle.value = stem.slice(0, 200);
  }
}

function onFilePicked(event: Event) {
  const input = event.target as HTMLInputElement;
  acceptFile(input.files?.[0]);
}

function clearPickedFile() {
  uploadFile.value = null;
  if (fileInputRef.value) fileInputRef.value.value = "";
}

function onDragEnter() {
  if (uploadBusy.value || uploadPhase.value === "ready") return;
  dragOver.value = true;
}

function onDragLeave() {
  dragOver.value = false;
}

function onDrop(event: DragEvent) {
  dragOver.value = false;
  if (uploadBusy.value || uploadPhase.value === "ready") return;
  acceptFile(event.dataTransfer?.files?.[0]);
}

function stopPolling() {
  if (pollTimer) {
    clearTimeout(pollTimer);
    pollTimer = null;
  }
}

function schedulePoll() {
  stopPolling();
  pollTimer = setTimeout(() => void pollStatus(), POLL_INTERVAL_MS);
}

async function pollStatus() {
  const id = uploadDocId.value;
  if (!id) return;
  if (Date.now() - pollStartedAt > POLL_MAX_MS) {
    uploadPhase.value = "failed";
    uploadError.value = "索引超时，请关闭后在列表中点击「重试」";
    return;
  }
  try {
    const res = await DocumentAPI.getDocumentContent(id);
    const payload = res.data?.data;
    const status = payload?.status;
    if (status === 2) {
      uploadPhase.value = "ready";
      uploadError.value = "";
      return;
    }
    if (status === 3) {
      uploadPhase.value = "failed";
      uploadError.value = payload?.error_message || "索引失败，请重试";
      return;
    }
    uploadPhase.value = "processing";
    schedulePoll();
  } catch (e) {
    console.error(e);
    schedulePoll();
  }
}

async function startUpload() {
  if (!uploadFile.value) {
    ElMessage.warning("请先选择文件");
    return;
  }
  uploadPhase.value = "uploading";
  uploadError.value = "";
  try {
    const form = new FormData();
    form.append("file", uploadFile.value);
    const title = uploadTitle.value.trim();
    if (title) form.append("title", title);
    const res = await DocumentAPI.uploadDocument(form);
    const doc = res.data?.data;
    uploadDocId.value = doc?.id ?? null;
    if (!uploadDocId.value) {
      uploadPhase.value = "failed";
      uploadError.value = "上传成功但未返回文档 ID";
      return;
    }
    if (doc?.status === 2) {
      uploadPhase.value = "ready";
      return;
    }
    if (doc?.status === 3) {
      uploadPhase.value = "failed";
      uploadError.value = doc.error_message || "索引失败";
      return;
    }
    uploadPhase.value = "processing";
    pollStartedAt = Date.now();
    schedulePoll();
  } catch (e: any) {
    console.error(e);
    uploadPhase.value = "failed";
    uploadError.value = e?.message || "上传失败，请重试";
  }
}

async function confirmUpload() {
  if (uploadPhase.value !== "ready") return;
  uploadVisible.value = false;
  ElMessage.success("已添加到知识库");
  await refreshCreate();
}

async function openContent(row: DocumentTable) {
  if (!row.id) return;
  contentVisible.value = true;
  contentLoading.value = true;
  contentTitle.value = row.title || row.filename || "文档内容";
  contentText.value = "";
  contentError.value = row.error_message || "";
  try {
    const res = await DocumentAPI.getDocumentContent(row.id);
    const payload = res.data?.data;
    contentText.value = payload?.content || "暂无解析内容";
    contentError.value = payload?.error_message || "";
  } catch (e) {
    console.error(e);
    contentText.value = "加载失败";
  } finally {
    contentLoading.value = false;
  }
}

async function reindexRow(row: DocumentTable) {
  if (!row.id) return;
  try {
    await DocumentAPI.reindexDocument(row.id);
    ElMessage.success("已提交重新索引");
    await refreshData();
  } catch (e) {
    console.error(e);
  }
}

async function deleteRow(row: DocumentTable) {
  if (!row.id) return;
  try {
    await ElMessageBox.confirm(`确认删除「${row.filename || row.title}」？`, "删除确认", {
      type: "warning",
    });
  } catch {
    return;
  }
  await DocumentAPI.deleteDocument([row.id]);
  ElMessage.success("删除成功");
  faTableRef.value?.elTableRef?.clearSelection();
  await refreshRemove();
}

async function handleBatchDelete() {
  if (!selectedIds.value.length) return;
  try {
    await ElMessageBox.confirm(`确认删除选中的 ${selectedIds.value.length} 个文件？`, "删除确认", {
      type: "warning",
    });
  } catch {
    return;
  }
  batchDeleting.value = true;
  try {
    await DocumentAPI.deleteDocument(selectedIds.value as number[]);
    ElMessage.success("删除成功");
    faTableRef.value?.elTableRef?.clearSelection();
    await refreshRemove();
  } finally {
    batchDeleting.value = false;
  }
}

onBeforeUnmount(() => stopPolling());
</script>

<style scoped lang="scss">
.hidden-file-input {
  display: none;
}

.content-body {
  min-height: 200px;
  color: var(--el-text-color-primary);
}

.upload-dialog {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.upload-dialog__lead {
  margin: 0 0 12px;
  font-size: 13px;
  line-height: 1.5;
  color: var(--fa-text-3, var(--el-text-color-secondary));
}

.upload-drop {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  width: 100%;
  min-height: 132px;
  padding: 20px 16px;
  cursor: pointer;
  border: 1px dashed var(--fa-border-subtle, var(--el-border-color));
  border-radius: 12px;
  background: var(--fa-surface-2, var(--el-fill-color-light));
  transition:
    border-color 0.18s ease,
    background 0.18s ease,
    box-shadow 0.18s ease;

  &:hover:not(.is-disabled) {
    border-color: var(--el-color-primary);
    background: color-mix(in srgb, var(--el-color-primary) 6%, transparent);
  }

  &.is-dragover {
    border-color: var(--el-color-primary);
    box-shadow: inset 0 0 0 1px var(--el-color-primary);
  }

  &.has-file {
    border-style: solid;
    background: var(--fa-surface, var(--el-bg-color));
  }

  &.is-disabled {
    cursor: default;
    opacity: 0.85;
  }
}

.upload-drop__icon {
  font-size: 28px;
  color: var(--el-color-primary);
  margin-bottom: 4px;

  &.is-file {
    color: var(--fa-text-2, var(--el-text-color-regular));
  }
}

.upload-drop__title {
  max-width: 100%;
  font-size: 14px;
  font-weight: 600;
  color: var(--fa-text-1, var(--el-text-color-primary));
}

.upload-drop__hint {
  font-size: 12px;
  color: var(--fa-text-3, var(--el-text-color-secondary));
}

.upload-pipeline {
  display: flex;
  flex-direction: column;
  gap: 0;
  margin: 16px 0 0;
  padding: 12px 14px;
  list-style: none;
  border-radius: 12px;
  border: 1px solid var(--fa-border-subtle, var(--el-border-color-lighter));
  background: var(--fa-surface, var(--el-bg-color));
}

.upload-pipeline__item {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  padding: 10px 0;
  position: relative;

  &:not(:last-child)::after {
    content: "";
    position: absolute;
    left: 13px;
    top: 36px;
    bottom: -2px;
    width: 1px;
    background: var(--fa-border-subtle, var(--el-border-color-lighter));
  }

  &.done .upload-pipeline__dot {
    color: #fff;
    background: var(--el-color-success);
    border-color: var(--el-color-success);
  }

  &.active .upload-pipeline__dot {
    color: #fff;
    background: var(--el-color-primary);
    border-color: var(--el-color-primary);
  }

  &.failed .upload-pipeline__dot {
    color: #fff;
    background: var(--el-color-danger);
    border-color: var(--el-color-danger);
  }

  &.pending {
    opacity: 0.55;
  }
}

.upload-pipeline__dot {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  flex-shrink: 0;
  border-radius: 999px;
  border: 1px solid var(--fa-border-subtle, var(--el-border-color));
  background: var(--fa-surface-2, var(--el-fill-color-light));
  color: var(--fa-text-2, var(--el-text-color-regular));
  font-size: 14px;
  z-index: 1;
}

.upload-pipeline__num {
  font-size: 12px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}

.upload-pipeline__label {
  font-size: 13px;
  font-weight: 600;
  color: var(--fa-text-1, var(--el-text-color-primary));
}

.upload-pipeline__desc {
  margin-top: 2px;
  font-size: 12px;
  color: var(--fa-text-3, var(--el-text-color-secondary));
}

.upload-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.spin {
  animation: upload-spin 0.9s linear infinite;
}

@keyframes upload-spin {
  to {
    transform: rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .spin {
    animation: none;
  }
}
</style>
