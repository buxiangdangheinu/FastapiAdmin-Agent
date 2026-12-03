const uploadForm = document.querySelector("#upload-form");
const questionForm = document.querySelector("#question-form");
const fileInput = document.querySelector("#document-file");
const questionInput = document.querySelector("#question");
const uploadStatus = document.querySelector("#upload-status");
const questionStatus = document.querySelector("#question-status");
const documentList = document.querySelector("#document-list");
const documentStatus = document.querySelector("#document-status");
const conversationList = document.querySelector("#conversation-list");
const conversationStatus = document.querySelector("#conversation-status");
const conversationTitle = document.querySelector("#question-title");
const newConversationButton = document.querySelector("#new-conversation");
const deleteConversationButton = document.querySelector("#delete-conversation");
const historyEmpty = document.querySelector("#history-empty");
const transcript = document.querySelector("#history");
const askButton = document.querySelector("#ask-button");
const searchButton = document.querySelector("#search-button");
const searchResult = document.querySelector("#search-result");
const searchEmpty = document.querySelector("#search-empty");
const searchSources = document.querySelector("#search-sources");

let currentConversation = null;
let conversations = [];
let busy = false;

function setStatus(element, message, error = false) {
  element.textContent = message;
  element.dataset.error = String(error);
}

async function requestRag(path, method, payload) {
  const options = { method };
  if (payload !== undefined) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(payload);
  }
  const response = await fetch("/api/rag" + path, options);
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    const detail = typeof data?.detail === "string" ? data.detail : data?.detail?.[0]?.msg;
    throw new Error(detail ?? ("请求失败（HTTP " + response.status + "）。"));
  }
  return response;
}

async function api(path, method = "GET", payload) {
  const response = await requestRag(path, method, payload);
  return response.status === 204 ? undefined : response.json();
}

async function refreshDocuments() {
  try {
    const documents = await api("/documents");
    const entries = documents.map((documentInfo) => {
      const item = document.createElement("li");
      const filename = document.createElement("span");
      filename.textContent = documentInfo.filename;
      const metadata = document.createElement("small");
      metadata.textContent = documentInfo.chunk_count + " 个片段";
      item.append(filename, metadata);
      return item;
    });
    documentList.replaceChildren(...entries);
    documentStatus.textContent = documents.length ? "" : "还没有导入资料。";
  } catch (error) {
    documentStatus.textContent = error.message;
  }
}

uploadForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = fileInput.files[0];
  const button = uploadForm.querySelector("button");
  if (!file) {
    setStatus(uploadStatus, "请选择要导入的资料。", true);
    return;
  }
  if (file.size > 200_003) {
    setStatus(uploadStatus, "文件超过大小限制。", true);
    return;
  }

  button.disabled = true;
  setStatus(uploadStatus, "正在分块并生成向量…");
  try {
    const bytes = await file.arrayBuffer();
    let content;
    try {
      content = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    } catch {
      throw new Error("请将文件保存为 UTF-8 编码后再导入。");
    }
    const imported = await api("/documents", "POST", { filename: file.name, content });
    setStatus(uploadStatus, imported.duplicate
      ? "相同内容已存在于「" + imported.document.filename + "」。"
      : "已导入 " + imported.document.chunk_count + " 个片段。");
    uploadForm.reset();
    await refreshDocuments();
  } catch (error) {
    setStatus(uploadStatus, error.message, true);
  } finally {
    button.disabled = false;
  }
});

function renderSources(container, sources, showSimilarity = false) {
  const entries = sources.map((source) => {
    const details = document.createElement("details");
    const title = document.createElement("summary");
    title.textContent = "[" + source.number + "] " + source.filename + " · 第 " + source.chunk + " 段";
    if (showSimilarity) {
      title.textContent += " · 相似度 " + source.similarity.toFixed(3);
    }
    const excerpt = document.createElement("p");
    excerpt.textContent = source.text;
    details.append(title, excerpt);
    return details;
  });
  container.replaceChildren(...entries);
}

function addTurn(question) {
  const article = document.createElement("article");
  article.className = "turn";
  const questionText = document.createElement("p");
  questionText.className = "user-message";
  questionText.textContent = question;
  const answerBox = document.createElement("div");
  answerBox.className = "answer-box";
  const answer = document.createElement("p");
  answer.className = "answer";
  const sources = document.createElement("div");
  sources.className = "sources";
  answerBox.append(answer, sources);
  article.append(questionText, answerBox);
  transcript.append(article);
  historyEmpty.hidden = true;
  return { article, answer, sources };
}

function scrollTranscript() {
  transcript.scrollTop = transcript.scrollHeight;
}

function renderConversations() {
  const entries = conversations.map((conversation) => {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = conversation.title;
    button.dataset.conversationId = conversation.id;
    button.setAttribute("aria-pressed", String(conversation.id === currentConversation));
    button.disabled = busy;
    item.append(button);
    return item;
  });
  conversationList.replaceChildren(...entries);
  conversationStatus.textContent = entries.length ? "" : "暂无会话。";
}

async function refreshConversations() {
  try {
    conversations = await api("/conversations");
    const selected = conversations.find((conversation) => conversation.id === currentConversation);
    if (selected) {
      conversationTitle.textContent = selected.title;
    }
    renderConversations();
  } catch (error) {
    conversationStatus.textContent = error.message;
    throw error;
  }
}

function activateConversation(conversation) {
  currentConversation = conversation?.id ?? null;
  const url = new URL(location.href);
  if (currentConversation) {
    url.searchParams.set("conversation", currentConversation);
  } else {
    url.searchParams.delete("conversation");
  }
  window.history.replaceState(null, "", url);
  conversationTitle.textContent = conversation?.title ?? "新对话";
  deleteConversationButton.hidden = currentConversation === null;
  transcript.replaceChildren();
  historyEmpty.hidden = false;
  for (const turn of conversation?.turns ?? []) {
    const entry = addTurn(turn.question);
    entry.answer.textContent = turn.answer;
    renderSources(entry.sources, turn.sources);
  }
  renderConversations();
  scrollTranscript();
}

async function createConversation() {
  const conversation = await api("/conversations", "POST");
  conversations.unshift(conversation);
  activateConversation(conversation);
}

function setBusy(value) {
  busy = value;
  for (const control of [askButton, searchButton, newConversationButton, deleteConversationButton]) {
    control.disabled = value;
  }
  for (const button of conversationList.querySelectorAll("button")) {
    button.disabled = value;
  }
}

async function runConversationAction(action) {
  if (busy) {
    return;
  }
  setBusy(true);
  searchResult.hidden = true;
  setStatus(questionStatus, "");
  try {
    await action();
  } catch (error) {
    setStatus(questionStatus, error.message, true);
  } finally {
    setBusy(false);
  }
}

async function* turnEvents(path, question) {
  const response = await requestRag(path, "POST", { question });
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) {
        break;
      }
      buffer += value;
      const lines = buffer.split("\n");
      buffer = lines.pop();
      for (const line of lines) {
        if (line.trim()) {
          yield JSON.parse(line);
        }
      }
    }
    if (buffer.trim()) {
      yield JSON.parse(buffer);
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}

async function sendQuestion(question) {
  if (!currentConversation) {
    await createConversation();
  }
  const entry = addTurn(question);
  scrollTranscript();
  setStatus(questionStatus, "正在检索资料…");
  let saved = false;
  try {
    for await (const event of turnEvents("/conversations/" + currentConversation + "/chat", question)) {
      if (event.event === "sources") {
        renderSources(entry.sources, event.sources);
        setStatus(questionStatus, "正在生成回答…");
      } else if (event.event === "delta") {
        entry.answer.textContent += event.text;
        scrollTranscript();
      } else if (event.event === "done") {
        saved = true;
        entry.answer.textContent = event.turn.answer;
        renderSources(entry.sources, event.turn.sources);
        break;
      } else if (event.event === "error") {
        throw new Error(event.message);
      }
    }
    if (!saved) {
      throw new Error("连接中断，无法确认本轮回答是否保存。");
    }
  } catch (error) {
    entry.article.remove();
    historyEmpty.hidden = transcript.childElementCount > 0;
    throw error;
  }
  if (questionInput.value.trim() === question) {
    questionInput.value = "";
  }
  setStatus(questionStatus, "本轮问答已保存。");
  await refreshConversations();
}

function readQuestion() {
  const question = questionInput.value.trim();
  if (!question) {
    setStatus(questionStatus, "请输入问题。", true);
    questionInput.focus();
  }
  return question;
}

questionForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const question = readQuestion();
  if (question) {
    runConversationAction(() => sendQuestion(question));
  }
});

searchButton.addEventListener("click", () => {
  const question = readQuestion();
  if (question) {
    runConversationAction(async () => {
      setStatus(questionStatus, "正在检索资料…");
      const sources = await api("/search", "POST", { question });
      renderSources(searchSources, sources, true);
      searchEmpty.hidden = sources.length > 0;
      searchResult.hidden = false;
      setStatus(questionStatus, "");
    });
  }
});

newConversationButton.addEventListener("click", () => {
  runConversationAction(createConversation);
});

conversationList.addEventListener("click", (event) => {
  const selected = event.target.closest("button[data-conversation-id]");
  if (selected) {
    runConversationAction(async () => {
      activateConversation(await api("/conversations/" + selected.dataset.conversationId));
    });
  }
});

deleteConversationButton.addEventListener("click", () => {
  if (!busy && currentConversation && window.confirm("删除当前会话及其聊天记录？")) {
    runConversationAction(async () => {
      await api("/conversations/" + currentConversation, "DELETE");
      activateConversation(null);
      await refreshConversations();
      if (conversations.length) {
        activateConversation(await api("/conversations/" + conversations[0].id));
      }
    });
  }
});

refreshDocuments();
runConversationAction(async () => {
  await refreshConversations();
  const requested = new URLSearchParams(location.search).get("conversation");
  const initial = conversations.find((conversation) => conversation.id === requested) ?? conversations[0];
  activateConversation(initial ? await api("/conversations/" + initial.id) : null);
});
