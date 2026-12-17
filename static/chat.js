(() => {
  const messagesEl = document.getElementById("messages");
  const inputEl = document.getElementById("message");
  const sendBtn = document.getElementById("send-btn");
  const onlineEl = document.getElementById("online");
  const typingEl = document.getElementById("typing");

  const escapeHtml = (s) => s
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");

  const fmtTime = (t) => {
    const d = new Date((t || "").replace(" ", "T") + "Z");
    return isNaN(d) ? "" : d.toLocaleString();
  };

  const append = ({ name, message, time, system }) => {
    const wrap = document.createElement("div");
    wrap.className = "msg" + (system ? " system" : "");
    wrap.innerHTML = system
      ? `<div class="body">${escapeHtml(message)}</div>`
      : `<div class="meta"><span class="name">${escapeHtml(name)}</span> · ${escapeHtml(fmtTime(time))}</div>
         <div class="body">${escapeHtml(message)}</div>`;
    messagesEl.appendChild(wrap);
    messagesEl.scrollTop = messagesEl.scrollHeight;
  };

  // Load history rendered server-side.
  (window.__INITIAL_MESSAGES__ || []).forEach(append);

  const socket = io({ transports: ["websocket", "polling"] });

  socket.on("message", append);
  socket.on("system", (d) => append({ ...d, system: true }));
  socket.on("presence", (d) => { if (onlineEl) onlineEl.textContent = d.online; });

  // Typing indicator
  let typingTimer;
  const typers = new Set();
  const renderTyping = () => {
    if (!typingEl) return;
    if (!typers.size) { typingEl.textContent = ""; return; }
    const list = [...typers];
    typingEl.textContent = list.length === 1
      ? `${list[0]} is typing…`
      : `${list.slice(0, 2).join(", ")}${list.length > 2 ? " and others" : ""} are typing…`;
  };
  socket.on("typing", ({ name, isTyping }) => {
    if (isTyping) typers.add(name); else typers.delete(name);
    renderTyping();
  });

  inputEl.addEventListener("input", () => {
    socket.emit("typing", { isTyping: true });
    clearTimeout(typingTimer);
    typingTimer = setTimeout(() => socket.emit("typing", { isTyping: false }), 1200);
  });

  const send = () => {
    const v = inputEl.value.trim();
    if (!v) return;
    socket.emit("message", { data: v });
    inputEl.value = "";
    socket.emit("typing", { isTyping: false });
  };
  sendBtn.addEventListener("click", send);
  inputEl.addEventListener("keydown", (e) => { if (e.key === "Enter") send(); });
})();
