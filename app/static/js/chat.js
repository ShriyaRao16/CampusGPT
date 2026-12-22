(function () {
  const root = document.getElementById("chat");
  if (!root) return;

  const mode = root.dataset.mode;
  let conversationId = root.dataset.conversationId ? Number(root.dataset.conversationId) : null;
  const urls = { send: root.dataset.sendUrl, conversations: root.dataset.conversationsUrl };
  const convUrl = (id) => `${urls.conversations}/${id}`;

  const log = document.getElementById("chatLog");
  const welcome = document.getElementById("chatWelcome");
  const form = document.getElementById("chatForm");
  const input = document.getElementById("chatInput");
  const sendBtn = document.getElementById("sendBtn");
  const deleteBtn = document.getElementById("clearBtn");
  const historyList = document.getElementById("historyList");
  const historyToggle = document.getElementById("historyToggle");
  const historyBackdrop = document.getElementById("historyBackdrop");

  const MODE_ICONS = {
    study: "bi-book", coding: "bi-code-slash", career: "bi-briefcase", productivity: "bi-calendar-check",
  };

  // ---------- Safe text formatting: escape HTML first, then add simple formatting ----------
  function escapeHtml(s) {
    return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }
  function formatInline(html) {
    return html
      .replace(/^#{1,6}\s*(.+)$/gm, "<strong>$1</strong>")
      .replace(/`([^`\n]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>")
      .replace(/^\s*[-*] (.+)$/gm, "• $1");
  }
  function render(text) {
    // Splitting on ``` blocks: odd positions are code, even positions are normal text.
    return text.split(/```(?:\w*)\n?([\s\S]*?)```/g)
      .map((part, i) => (i % 2 ? `<pre><code>${escapeHtml(part)}</code></pre>` : formatInline(escapeHtml(part))))
      .join("");
  }

  // ---------- Chat window helpers ----------
  function scrollDown() { log.scrollTop = log.scrollHeight; }

  function addMessage(role, text) {
    welcome.style.display = "none";
    const row = document.createElement("div");
    row.className = `msg msg-${role}`;
    const bubble = document.createElement("div");
    bubble.className = "bubble";
    if (role === "model") bubble.innerHTML = render(text);
    else bubble.textContent = text;   // user text is never treated as HTML
    row.appendChild(bubble);
    log.appendChild(row);
    scrollDown();
    return row;
  }

  function showTyping() {
    const row = document.createElement("div");
    row.className = "msg msg-model";
    row.innerHTML = '<div class="bubble typing"><span></span><span></span><span></span></div>';
    log.appendChild(row);
    scrollDown();
    return row;
  }

  function setBusy(busy) {
    sendBtn.disabled = busy;
    input.disabled = busy;
    root.classList.toggle("thinking", busy);   // makes the orb in the input box pulse
  }

  function autoGrow() {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 140) + "px";
  }

  // ---------- History panel ----------
  function groupLabel(isoDate) {
    const d = new Date(isoDate);
    const now = new Date();
    const startOf = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate());
    const days = Math.round((startOf(now) - startOf(d)) / 86400000);
    if (days <= 0) return "Today";
    if (days === 1) return "Yesterday";
    if (days <= 7) return "Previous 7 days";
    return "Older";
  }

  function renderHistory(conversations) {
    historyList.innerHTML = "";
    if (!conversations.length) {
      const empty = document.createElement("p");
      empty.className = "history-empty";
      empty.textContent = "No chats yet";
      historyList.appendChild(empty);
      return;
    }
    let currentGroup = null;
    conversations.forEach((c) => {
      const label = groupLabel(c.updated_at);
      if (label !== currentGroup) {
        currentGroup = label;
        const heading = document.createElement("div");
        heading.className = "history-group";
        heading.textContent = label;
        historyList.appendChild(heading);
      }

      const item = document.createElement("div");
      item.className = "history-item" + (c.id === conversationId ? " active" : "");

      const link = document.createElement("a");
      link.className = "h-link";
      link.href = `${location.pathname}?c=${c.id}`;
      const icon = document.createElement("i");
      icon.className = `bi ${MODE_ICONS[c.mode] || "bi-chat-dots"} h-icon`;
      const title = document.createElement("span");
      title.className = "h-title";
      title.textContent = c.title;       // textContent: titles can never inject HTML
      link.append(icon, title);

      const del = document.createElement("button");
      del.type = "button";
      del.className = "h-del";
      del.title = "Delete chat";
      del.setAttribute("aria-label", "Delete chat");
      del.innerHTML = '<i class="bi bi-x-lg"></i>';
      del.addEventListener("click", () => deleteConversation(c.id));

      item.append(link, del);
      historyList.appendChild(item);
    });
  }

  async function loadConversationList() {
    try {
      const res = await fetch(urls.conversations);
      const data = await res.json();
      renderHistory(data.conversations || []);
    } catch (err) {
      /* the history list is optional; chatting still works without it */
    }
  }

  async function deleteConversation(id) {
    if (!confirm("Delete this conversation?")) return;
    try {
      const res = await fetch(convUrl(id), { method: "DELETE" });
      if (!res.ok) throw new Error("delete failed");
    } catch (err) {
      alert("Could not delete the conversation. Please try again.");
      return;
    }
    if (id === conversationId) location.href = `${location.pathname}?mode=${mode}`;
    else loadConversationList();
  }

  async function loadMessages() {
    if (!conversationId) return;
    try {
      const res = await fetch(convUrl(conversationId));
      const data = await res.json();
      (data.messages || []).forEach((m) => addMessage(m.role, m.content));
    } catch (err) {
      addMessage("error", "Could not load this conversation.");
    }
  }

  // ---------- Talking to the backend ----------
  async function send(message) {
    message = message.trim();
    if (!message) return;                       // empty-message guard (backend checks too)
    addMessage("user", message);
    input.value = "";
    autoGrow();
    setBusy(true);
    const typing = showTyping();

    try {
      const res = await fetch(urls.send, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode, message, conversation_id: conversationId }),
      });
      const data = await res.json().catch(() => ({}));
      typing.remove();
      if (res.ok) {
        addMessage("model", data.reply);
        if (!conversationId) {                  // the server just created a new chat
          conversationId = data.conversation_id;
          history.replaceState(null, "", `${location.pathname}?c=${conversationId}`);
          deleteBtn.hidden = false;
        }
        loadConversationList();                 // refresh the side panel
      } else {
        addMessage("error", data.error || "Something went wrong. Please try again.");
      }
    } catch (err) {
      typing.remove();
      addMessage("error", "Network error. Check your connection and try again.");
    } finally {
      setBusy(false);
      input.focus();
    }
  }

  // ---------- Events ----------
  form.addEventListener("submit", (e) => { e.preventDefault(); send(input.value); });

  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(input.value); }
  });
  input.addEventListener("input", autoGrow);

  document.querySelectorAll(".starter").forEach((btn) =>
    btn.addEventListener("click", () => send(btn.querySelector(".starter-text").textContent))
  );

  deleteBtn.addEventListener("click", () => { if (conversationId) deleteConversation(conversationId); });

  if (historyToggle) {
    historyToggle.addEventListener("click", () => document.body.classList.toggle("history-open"));
  }
  if (historyBackdrop) {
    historyBackdrop.addEventListener("click", () => document.body.classList.remove("history-open"));
  }

  // ---------- Start ----------
  (async function init() {
    deleteBtn.hidden = !conversationId;
    loadConversationList();
    await loadMessages();
    const prefill = root.dataset.prefill;
    if (prefill && !conversationId) {
      history.replaceState(null, "", `${location.pathname}?mode=${mode}`);   // a refresh won't resend it
      send(prefill);
    } else {
      input.focus();
    }
  })();
})();