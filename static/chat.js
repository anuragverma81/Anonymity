
(() => {
    "use strict";

    // ==========================================
    // 1. DOM INITIALIZATION
    // ==========================================

    const messagesEl = document.getElementById("messages");
    const inputEl = document.getElementById("message");
    const sendBtn = document.getElementById("send-btn");
    const onlineEl = document.getElementById("online");
    const typingEl = document.getElementById("typing");

    if (!messagesEl || !inputEl || !sendBtn) {
        console.error("Chat initialization failed: missing DOM elements.");
        return;
    }

    if (typeof window.io !== "function") {
        console.error("Socket.IO client library is missing.");
        return;
    }

    // ==========================================
    // 2. STATE
    // ==========================================

    let typingTimer = null;
    let isTyping = false;
    let sending = false;

    const typers = new Set();
    const renderedMessages = new Set();

    // ==========================================
    // 3. SAFE TEXT HANDLING
    // ==========================================

    function escapeHtml(value) {
        return String(value ?? "")
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    // ==========================================
    // 4. DATE FORMATTING
    // ==========================================

    function fmtTime(value) {
        if (!value) return "";

        let date;

        if (typeof value === "number") {
            date = new Date(value);
        } else {
            const normalized = String(value).trim();

            // SQL-style timestamps without timezone are
            // interpreted as local time.
            date = new Date(
                /^\d{4}-\d{2}-\d{2} \d{2}:\d{2}/.test(normalized)
                    ? normalized.replace(" ", "T")
                    : normalized
            );
        }

        if (Number.isNaN(date.getTime())) return "";

        return date.toLocaleString();
    }

    // ==========================================
    // 5. SCROLL MANAGEMENT
    // ==========================================

    function scrollToBottom() {
        messagesEl.scrollTop = messagesEl.scrollHeight;
    }

    // ==========================================
    // 6. MESSAGE RENDERING
    // ==========================================

    function append(data) {
        if (!data || typeof data !== "object") return;

        const message = data.message;

        if (
            !data.system &&
            (typeof message !== "string" || !message.trim())
        ) {
            return;
        }

        // Prevent duplicate messages using server IDs.
        const messageId = data.id ?? data.message_id;

        if (messageId != null) {
            const id = String(messageId);

            if (renderedMessages.has(id)) return;

            renderedMessages.add(id);
        }

        const wrap = document.createElement("div");

        wrap.className = "msg" + (
            data.system ? " system" : ""
        );

        if (messageId != null) {
            wrap.dataset.messageId = String(messageId);
        }

        const body = document.createElement("div");
        body.className = "body";
        body.textContent = message ?? "";

        if (data.system) {
            wrap.appendChild(body);
        } else {
            const meta = document.createElement("div");
            meta.className = "meta";

            const name = document.createElement("span");
            name.className = "name";
            name.textContent = data.name || "Community member";

            const time = document.createElement("span");
            time.textContent = fmtTime(data.time);

            meta.append(
                name,
                document.createTextNode(" · "),
                time
            );

            wrap.append(meta, body);
        }

        messagesEl.appendChild(wrap);

        scrollToBottom();
    }

    // ==========================================
    // 7. LOAD INITIAL MESSAGE HISTORY
    // ==========================================

    const initialMessages = Array.isArray(
        window.__INITIAL_MESSAGES__
    ) ? window.__INITIAL_MESSAGES__ : [];

    initialMessages.forEach(append);

    // ==========================================
    // 8. SOCKET.IO CONNECTION
    // ==========================================

    const socket = window.io({
        reconnection: true,
        reconnectionAttempts: Infinity,
        reconnectionDelay: 1000,
        reconnectionDelayMax: 5000,
        timeout: 20000,
        transports: ["websocket", "polling"]
    });

    socket.on("connect", () => {
        console.log("Chat connected:", socket.id);

        document.documentElement.dataset.chatStatus =
            "connected";

        sendBtn.disabled = false;

        // Reset stale typing indicators.
        typers.clear();
        renderTyping();
    });

    socket.on("disconnect", reason => {
        console.warn("Chat disconnected:", reason);

        document.documentElement.dataset.chatStatus =
            "disconnected";

        sendBtn.disabled = true;

        clearTimeout(typingTimer);
        isTyping = false;

        typers.clear();
        renderTyping();
    });

    socket.on("connect_error", error => {
        console.error("Socket connection error:", error.message);
    });

    socket.io.on("reconnect", attempt => {
        console.log("Reconnected after attempts:", attempt);
    });

    // ==========================================
    // 9. RECEIVE REAL-TIME MESSAGES
    // ==========================================

    socket.on("message", data => {
        console.log("Incoming message:", data);

        append(data);
    });

    // ==========================================
    // 10. RECEIVE SYSTEM MESSAGES
    // ==========================================

    socket.on("system", data => {
        console.log("System event:", data);

        if (!data) return;

        append({
            message: data.message,
            system: true
        });
    });

    // ==========================================
    // 11. ONLINE USERS
    // ==========================================

    socket.on("presence", data => {
        console.log("Presence update:", data);

        if (onlineEl && data?.online != null) {
            onlineEl.textContent = data.online;
        }
    });

    // ==========================================
    // 12. TYPING INDICATOR
    // ==========================================

    function renderTyping() {
        if (!typingEl) return;

        const names = [...typers];

        if (!names.length) {
            typingEl.textContent = "";
            return;
        }

        if (names.length === 1) {
            typingEl.textContent =
                `${names[0]} is typing…`;
        } else {
            typingEl.textContent =
                `${names.slice(0, 2).join(", ")}${
                    names.length > 2 ? " and others" : ""
                } are typing…`;
        }
    }

    socket.on("typing", data => {
        if (!data?.name) return;

        const name = String(data.name);

        if (data.isTyping) {
            typers.add(name);
        } else {
            typers.delete(name);
        }

        renderTyping();
    });

    // ==========================================
    // 13. SEND TYPING EVENTS
    // ==========================================

    function emitTyping(status) {
        if (!socket.connected || isTyping === status) return;

        isTyping = status;

        socket.emit("typing", {
            isTyping: status
        });
    }

    inputEl.addEventListener("input", () => {
        emitTyping(true);

        clearTimeout(typingTimer);

        typingTimer = setTimeout(() => {
            emitTyping(false);
        }, 1200);
    });

    inputEl.addEventListener("blur", () => {
        clearTimeout(typingTimer);
        emitTyping(false);
    });

    // ==========================================
    // 14. SEND MESSAGE
    // ==========================================

    function sendMessage() {
        const value = inputEl.value.trim();

        if (!value || sending) return;

        if (!socket.connected) {
            console.warn("Cannot send: socket disconnected.");
            return;
        }

        sending = true;
        sendBtn.disabled = true;

        console.log("Sending message:", value);

        socket.emit("message", {
            data: value
        });

        inputEl.value = "";

        clearTimeout(typingTimer);
        emitTyping(false);

        sending = false;
        sendBtn.disabled = false;

        inputEl.focus();
    }

    // ==========================================
    // 15. BUTTON AND ENTER EVENTS
    // ==========================================

    sendBtn.addEventListener("click", event => {
        event.preventDefault();
        sendMessage();
    });

    inputEl.addEventListener("keydown", event => {
        if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            sendMessage();
        }
    });

    // ==========================================
    // 16. INITIAL STATUS
    // ==========================================

    sendBtn.disabled = !socket.connected;

    console.log("Chat application initialized successfully.");

})();
