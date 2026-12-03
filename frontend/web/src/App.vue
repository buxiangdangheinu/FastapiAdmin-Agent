<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import { getAgentInfo, getConversation, listConversations, streamChat } from './api'

const quickQuestions = ['今天是星期几？', '2026 年 12 月 1 日是星期几？']
const toolNames = {
  search_calendar: '日历查询',
  weather_search_tool: '天气查询',
  exchange_rate_tool: '汇率查询',
}

const conversations = ref([])
const turns = ref([])
const currentId = ref(null)
const info = ref(null)
const draft = ref('')
const pending = ref(null)
const error = ref('')
const loading = ref(true)
const sidebarOpen = ref(false)
const timeline = ref(null)
const composer = ref(null)
const busy = computed(() => loading.value || pending.value !== null)

const modelLabel = computed(() => {
  if (!info.value) return '后端连接'
  return info.value.mode === 'demo' ? '本地演示' : (info.value.model || info.value.provider)
})

async function scrollToLatest() {
  await nextTick()
  if (timeline.value) timeline.value.scrollTop = timeline.value.scrollHeight
}

function focusComposer() {
  nextTick(() => composer.value?.focus())
}

async function openConversation(id) {
  if (busy.value) return
  loading.value = true
  error.value = ''
  sidebarOpen.value = false
  try {
    const conversation = await getConversation(id)
    currentId.value = conversation.id
    turns.value = conversation.turns
    scrollToLatest()
  } catch (failure) {
    error.value = failure.message
  } finally {
    loading.value = false
  }
}

function newConversation() {
  if (busy.value) return
  currentId.value = null
  turns.value = []
  draft.value = ''
  error.value = ''
  sidebarOpen.value = false
  focusComposer()
}

async function send(question = draft.value) {
  question = question.trim()
  if (busy.value || !question) return
  error.value = ''
  draft.value = ''
  pending.value = { question, answer: '', tools: [] }
  scrollToLatest()

  try {
    const reply = await streamChat(question, currentId.value, ({ type, data }) => {
      if (type === 'delta') pending.value.answer += data
      if (type === 'tool') pending.value.tools.push(data)
      scrollToLatest()
    })
    currentId.value = reply.conversation.id
    turns.value.push(reply.turn)
    conversations.value = [
      reply.conversation,
      ...conversations.value.filter(({ id }) => id !== currentId.value),
    ]
  } catch (failure) {
    draft.value = question
    error.value = failure.message
  } finally {
    pending.value = null
    scrollToLatest()
    focusComposer()
  }
}

function onComposerKey(event) {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing && event.keyCode !== 229) {
    event.preventDefault()
    send()
  }
}

async function loadWorkspace() {
  loading.value = true
  error.value = ''
  try {
    const [agent, savedConversations] = await Promise.all([getAgentInfo(), listConversations()])
    info.value = agent
    conversations.value = savedConversations
    if (savedConversations.length) {
      const latest = await getConversation(savedConversations[0].id)
      currentId.value = latest.id
      turns.value = latest.turns
    }
  } catch (failure) {
    error.value = failure.message
  } finally {
    loading.value = false
    scrollToLatest()
  }
}

onMounted(loadWorkspace)
</script>

<template>
  <div class="workspace">
    <button
      v-if="sidebarOpen"
      class="sidebar-scrim"
      type="button"
      aria-label="关闭会话侧栏"
      @click="sidebarOpen = false"
    />
    <aside id="conversation-sidebar" class="sidebar" :class="{ 'sidebar-open': sidebarOpen }">
      <div class="brand">
        <span class="brand-mark" aria-hidden="true">✦</span>
        <div>
          <p class="brand-name">FastAPI Agent</p>
          <p class="brand-caption">智能对话工作台</p>
        </div>
      </div>

      <div class="sidebar-actions">
        <button class="new-chat" type="button" :disabled="busy" @click="newConversation">
          <span aria-hidden="true">＋</span> 新建对话
        </button>
        <a class="new-chat workspace-link" href="/rag">知识库问答</a>
      </div>

      <section class="conversation-list" aria-labelledby="history-heading">
        <h2 id="history-heading">最近会话</h2>
        <p v-if="!conversations.length" class="empty-history">暂无会话</p>
        <button
          v-for="conversation in conversations"
          :key="conversation.id"
          class="conversation-button"
          :class="{ selected: conversation.id === currentId }"
          :aria-current="conversation.id === currentId ? 'true' : undefined"
          :disabled="busy"
          :title="conversation.title"
          type="button"
          @click="openConversation(conversation.id)"
        >{{ conversation.title }}</button>
      </section>
    </aside>

    <main class="chat">
      <header class="chat-header">
        <div class="chat-heading">
          <button
            class="sidebar-toggle"
            type="button"
            aria-label="切换会话侧栏"
            aria-controls="conversation-sidebar"
            :aria-expanded="sidebarOpen"
            @click="sidebarOpen = !sidebarOpen"
          >☰</button>
          <h1>智能助手</h1>
        </div>
        <span class="model-pill" :class="{ online: info?.mode === 'model' }">
          <span class="status-dot" aria-hidden="true" />
          {{ modelLabel }}
        </span>
      </header>

      <div ref="timeline" class="timeline" aria-label="对话内容">
        <div v-if="!turns.length && !pending" class="welcome">
          <div class="welcome-mark" aria-hidden="true">✦</div>
          <h2>今天想查什么？</h2>
          <p>{{ info?.mode === 'demo' ? '试试查询日期，再接着问它的前一天或后一天。' : '输入一个问题，助手会按需调用工具。' }}</p>
          <div class="quick-questions">
            <button
              v-for="question in quickQuestions"
              :key="question"
              type="button"
              :disabled="busy"
              @click="send(question)"
            >{{ question }}</button>
          </div>
        </div>

        <div v-else class="turns">
          <article v-for="(turn, index) in turns" :key="turn.created_at + index" class="turn">
            <div class="user-message">
              <span class="message-label">你</span>
              <p>{{ turn.question }}</p>
            </div>
            <div class="assistant-message">
              <div class="assistant-meta">
                <span class="message-label">助手</span>
                <span v-for="tool in turn.tools" :key="tool" class="tool-label">{{ toolNames[tool] || tool }}</span>
              </div>
              <p>{{ turn.answer }}</p>
            </div>
          </article>

          <article v-if="pending" class="turn">
            <div class="user-message">
              <span class="message-label">你</span>
              <p>{{ pending.question }}</p>
            </div>
            <div class="assistant-message" aria-live="polite">
              <div class="assistant-meta">
                <span class="message-label">助手</span>
                <span v-for="tool in pending.tools" :key="tool" class="tool-label">{{ toolNames[tool] || tool }}</span>
              </div>
              <p>{{ pending.answer || '正在处理…' }}</p>
            </div>
          </article>
        </div>
      </div>

      <div class="composer-area">
        <div v-if="error" class="composer-error" role="alert">
          {{ error }}
          <button v-if="!info" type="button" :disabled="loading" @click="loadWorkspace">重新连接</button>
        </div>
        <form class="composer" @submit.prevent="send()">
          <textarea
            ref="composer"
            v-model="draft"
            rows="2"
            maxlength="4000"
            placeholder="输入你的问题…"
            aria-label="输入你的问题"
            :disabled="busy"
            @keydown="onComposerKey"
          />
          <button class="send-button" type="submit" :disabled="busy || !draft.trim()">
            {{ pending ? '发送中' : '发送' }}
            <span v-if="!pending" aria-hidden="true">↑</span>
          </button>
        </form>
        <p class="composer-hint">Enter 发送 · Shift + Enter 换行</p>
      </div>
    </main>
  </div>
</template>
