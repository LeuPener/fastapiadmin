<template>
  <div :class="['message-group', message.type]">
    <div class="message-avatar">
      <div v-if="message.type === 'user'" class="user-avatar">
        <ElIcon><FaSvgIcon icon="ri:user-3-line" /></ElIcon>
      </div>
      <div v-else class="ai-avatar">
        <ElIcon><ChatDotRound /></ElIcon>
      </div>
    </div>
    <div class="message-content">
      <div class="message-header">
        <strong class="sender-name">
          {{ message.type === "user" ? userName : "FA助手" }}
        </strong>
        <ElButton
          v-if="message.content"
          text
          size="small"
          :icon="CopyDocument"
          class="copy-button"
          @click="handleCopy"
        ></ElButton>
      </div>
      <div class="message-body">
        <div v-if="message.files && message.files.length > 0" class="message-files">
          <div v-for="file in message.files" :key="file.id" class="attached-file">
            <ElIcon class="file-icon"><FaSvgIcon icon="ri:file-text-line" /></ElIcon>
            <span class="file-name">{{ file.name }}</span>
            <span class="file-size">{{ formatFileSize(file.size) }}</span>
          </div>
        </div>
        <ElButton
          v-if="message.content.length > 200"
          text
          size="small"
          :icon="message.collapsed ? ArrowDown : ArrowUp"
          class="fold-button"
          @click="handleToggleFold"
        >
          {{ message.collapsed ? "展开" : "收起" }}
        </ElButton>
        <div class="message-text" :class="{ collapsed: message.collapsed }">
          <FaMarkdownRenderer
            :content="message.content"
            :max-length="message.collapsed ? 200 : undefined"
          />
        </div>

        <!-- 知识库命中：源文件标题可点击查看 -->
        <section
          v-if="message.type === 'assistant' && message.sources?.length"
          class="kb-cite"
          aria-label="知识库源文件"
        >
          <div class="kb-cite__head">
            <span class="kb-cite__mark" aria-hidden="true" />
            <span class="kb-cite__label">知识库引用</span>
            <span class="kb-cite__count">{{ message.sources.length }}</span>
          </div>
          <ul class="kb-cite__list">
            <li v-for="src in message.sources" :key="src.document_id">
              <button
                type="button"
                class="kb-cite__item"
                :title="`查看《${src.title || src.filename}》`"
                @click="openSource(src.document_id, src.title || src.filename, src.filename)"
              >
                <span class="kb-cite__icon" aria-hidden="true">
                  <ElIcon><FaSvgIcon icon="ri:file-text-line" /></ElIcon>
                </span>
                <span class="kb-cite__meta">
                  <span class="kb-cite__title">{{ src.title || src.filename }}</span>
                  <span v-if="src.filename && src.filename !== src.title" class="kb-cite__file">
                    {{ src.filename }}
                  </span>
                </span>
                <span class="kb-cite__action">查看</span>
              </button>
            </li>
          </ul>
        </section>

        <div
          v-if="message.type === 'assistant' && message.loading && !message.content"
          class="typing-indicator"
        >
          <div class="typing-dots">
            <span></span>
            <span></span>
            <span></span>
          </div>
        </div>
      </div>
    </div>

    <ElDrawer
      v-model="sourceVisible"
      size="42%"
      destroy-on-close
      class="kb-source-drawer"
      :with-header="false"
    >
      <div class="kb-drawer">
        <header class="kb-drawer__header">
          <div class="kb-drawer__eyebrow">知识库源文件</div>
          <h3 class="kb-drawer__title">{{ sourceTitle }}</h3>
          <p v-if="sourceFilename" class="kb-drawer__file">{{ sourceFilename }}</p>
          <ElButton class="kb-drawer__close" text @click="sourceVisible = false">关闭</ElButton>
        </header>
        <div v-loading="sourceLoading" class="kb-drawer__body">
          <pre class="kb-drawer__text">{{ sourceContent || "暂无解析内容" }}</pre>
        </div>
      </div>
    </ElDrawer>
  </div>
</template>

<script setup lang="ts">
import { ElMessage } from "element-plus";
import { ChatDotRound, CopyDocument, ArrowDown, ArrowUp } from "@element-plus/icons-vue";
import { useUserStoreHook } from "@stores";
import DocumentAPI from "@/api/module_rag/document";
import type { ChatMessage } from "../types";

interface Props {
  message: ChatMessage;
}

interface Emits {
  (e: "toggle-fold"): void;
}

const props = defineProps<Props>();
const emit = defineEmits<Emits>();

const userStore = useUserStoreHook();

const userName = computed(() => userStore.basicInfo.name || "用户");

const sourceVisible = ref(false);
const sourceLoading = ref(false);
const sourceTitle = ref("源文件");
const sourceFilename = ref("");
const sourceContent = ref("");

const handleToggleFold = () => {
  emit("toggle-fold");
};

async function openSource(documentId: number, title: string, filename?: string) {
  sourceVisible.value = true;
  sourceLoading.value = true;
  sourceTitle.value = title || "源文件";
  sourceFilename.value = filename && filename !== title ? filename : "";
  sourceContent.value = "";
  try {
    const res = await DocumentAPI.getDocumentContent(documentId);
    sourceContent.value = res.data?.data?.content || "暂无解析内容";
  } catch (e) {
    console.error(e);
    sourceContent.value = "无法加载源文件（可能已删除或无权限）";
  } finally {
    sourceLoading.value = false;
  }
}

const handleCopy = async () => {
  try {
    await navigator.clipboard.writeText(props.message.content);
    ElMessage.success("已复制到剪贴板");
  } catch {
    const textArea = document.createElement("textarea");
    textArea.value = props.message.content;
    document.body.appendChild(textArea);
    textArea.select();
    document.execCommand("copy");
    document.body.removeChild(textArea);
    ElMessage.success("已复制到剪贴板");
  }
};

const formatFileSize = (bytes: number): string => {
  if (bytes === 0) return "0 B";
  const k = 1024;
  const sizes = ["B", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return Math.round((bytes / Math.pow(k, i)) * 100) / 100 + " " + sizes[i];
};
</script>

<style lang="scss" scoped>
.message-group {
  display: flex;
  gap: 16px;
  margin-bottom: 16px;

  .message-avatar {
    flex-shrink: 0;

    .user-avatar {
      display: flex;
      align-items: center;
      justify-content: center;
      width: 32px;
      height: 32px;
      font-size: 14px;
      color: white;
      background: var(--el-color-primary);
      border-radius: 6px;
    }

    .ai-avatar {
      display: flex;
      align-items: center;
      justify-content: center;
      width: 32px;
      height: 32px;
      font-size: 14px;
      color: white;
      background: var(--el-color-success);
      border-radius: 6px;
    }
  }

  .message-content {
    flex: 1;
    min-width: 0;

    .message-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 8px;

      .sender-name {
        font-size: 14px;
        font-weight: 600;
        color: var(--el-text-color-primary);
      }

      .copy-button {
        padding: 4px;
        font-size: 12px;
        color: var(--el-text-color-secondary);

        &:hover {
          color: var(--el-color-primary);
        }
      }
    }

    .message-actions {
      display: flex;
      gap: 8px;
      margin-top: 8px;
    }

    .message-body {
      .message-files {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-bottom: 12px;

        .attached-file {
          display: flex;
          gap: 6px;
          align-items: center;
          padding: 8px 12px;
          font-size: 12px;
          background: var(--el-fill-color-light);
          border-radius: 6px;

          .file-icon {
            font-size: 16px;
            color: var(--el-color-primary);
          }

          .file-name {
            max-width: 120px;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
          }

          .file-size {
            color: var(--el-text-color-secondary);
          }
        }
      }

      .fold-button {
        padding: 0;
        margin-bottom: 8px;
        font-size: 12px;
        color: var(--el-text-color-secondary);

        &:hover {
          color: var(--el-color-primary);
        }
      }

      .message-text {
        font-size: 16px;
        line-height: 1.6;
        color: var(--el-text-color-primary);
        transition:
          max-height 0.25s ease,
          opacity 0.2s ease;

        &.collapsed {
          position: relative;
          max-height: 120px;
          overflow: hidden;

          &::after {
            position: absolute;
            right: 0;
            bottom: 0;
            left: 0;
            height: 60px;
            content: "";
            background: linear-gradient(
              transparent,
              var(--chat-area-bg, var(--el-bg-color-overlay))
            );
          }
        }
      }

      .typing-indicator {
        display: flex;
        align-items: center;
        padding: 8px 0;

        .typing-dots {
          display: flex;
          gap: 4px;

          span {
            width: 8px;
            height: 8px;
            background: var(--el-text-color-secondary);
            border-radius: 50%;
            animation: typing 1.4s infinite ease-in-out;

            &:nth-child(1) {
              animation-delay: 0s;
            }

            &:nth-child(2) {
              animation-delay: 0.2s;
            }

            &:nth-child(3) {
              animation-delay: 0.4s;
            }
          }
        }
      }
    }
  }

  &.user {
    flex-direction: row-reverse;

    .message-content {
      display: flex;
      flex-direction: column;
      align-items: flex-end;

      .message-header {
        .sender-name {
          text-align: right;
        }
      }

      .message-actions {
        justify-content: flex-end;
      }

      .message-body .message-text {
        padding: 10px 14px;
        background: var(--el-color-primary-light-9);
        border: 1px solid var(--el-border-color-light);
        border-radius: 12px;

        &.collapsed::after {
          background: linear-gradient(transparent, var(--el-color-primary-light-9));
        }
      }
    }
  }

  &.assistant {
    .message-content {
      display: flex;
      flex-direction: column;
      align-items: flex-start;
    }
  }
}

@keyframes typing {
  0%,
  60%,
  100% {
    transform: translateY(0);
  }

  30% {
    transform: translateY(-4px);
  }
}

/* 知识库引用条：贴合后台主色与表面变量，标题为主操作 */
.kb-cite {
  width: 100%;
  max-width: 520px;
  margin-top: 14px;
  padding: 12px 12px 10px;
  background: var(--el-fill-color-blank, var(--el-bg-color));
  border: 1px solid var(--el-border-color-lighter);
  border-radius: var(--fa-radius-md, 10px);
  box-shadow: var(--fa-shadow-card, 0 1px 2px rgb(16 24 40 / 4%));
}

.kb-cite__head {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-bottom: 10px;
}

.kb-cite__mark {
  width: 3px;
  height: 14px;
  background: var(--el-color-primary);
  border-radius: 2px;
}

.kb-cite__label {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.02em;
  color: var(--el-text-color-secondary);
}

.kb-cite__count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  margin-left: auto;
  font-size: 11px;
  font-weight: 600;
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border-radius: 999px;
}

.kb-cite__list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 0;
  margin: 0;
  list-style: none;
}

.kb-cite__item {
  display: flex;
  gap: 10px;
  align-items: center;
  width: 100%;
  padding: 8px 10px;
  text-align: left;
  cursor: pointer;
  background: var(--el-fill-color-light);
  border: 1px solid transparent;
  border-radius: 8px;
  transition:
    border-color 0.15s ease,
    background-color 0.15s ease,
    transform 0.15s ease;

  &:hover {
    background: var(--el-color-primary-light-9);
    border-color: var(--el-color-primary-light-5);
  }

  &:focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 1px;
  }

  @media (prefers-reduced-motion: reduce) {
    transition: none;
  }
}

.kb-cite__icon {
  display: inline-flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  color: var(--el-color-primary);
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 7px;
}

.kb-cite__meta {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.kb-cite__title {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 13px;
  font-weight: 600;
  color: var(--el-text-color-primary);
  white-space: nowrap;
}

.kb-cite__file {
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 11px;
  color: var(--el-text-color-secondary);
  white-space: nowrap;
}

.kb-cite__action {
  flex-shrink: 0;
  font-size: 12px;
  font-weight: 500;
  color: var(--el-color-primary);
  opacity: 0.9;
}

.kb-drawer {
  display: flex;
  flex-direction: column;
  height: 100%;
}

.kb-drawer__header {
  position: relative;
  padding: 4px 8px 16px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.kb-drawer__eyebrow {
  margin-bottom: 6px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: var(--el-color-primary);
  text-transform: uppercase;
}

.kb-drawer__title {
  margin: 0;
  font-size: 18px;
  font-weight: 650;
  line-height: 1.35;
  color: var(--el-text-color-primary);
}

.kb-drawer__file {
  margin: 6px 0 0;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.kb-drawer__close {
  position: absolute;
  top: 0;
  right: 0;
}

.kb-drawer__body {
  flex: 1;
  min-height: 200px;
  padding: 16px 8px;
  overflow: auto;
}

.kb-drawer__text {
  margin: 0;
  font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
  font-size: 13px;
  line-height: 1.7;
  color: var(--el-text-color-regular);
  word-break: break-word;
  white-space: pre-wrap;
}
</style>

<!-- 暗色下覆盖 highlight.js 亮色主题，避免代码块发白底 -->
<style lang="scss">
html.dark .chat-messages .message-text .markdown-content {
  pre.hljs,
  code.hljs {
    color: var(--el-text-color-regular) !important;
    background: var(--el-fill-color) !important;
  }

  .hljs-comment,
  .hljs-quote {
    color: var(--el-text-color-secondary) !important;
  }

  .hljs-keyword,
  .hljs-selector-tag,
  .hljs-built_in {
    color: var(--el-color-primary) !important;
  }

  .hljs-string,
  .hljs-title,
  .hljs-attr {
    color: var(--el-color-success) !important;
  }

  .hljs-number,
  .hljs-literal {
    color: var(--el-color-warning) !important;
  }
}
</style>
