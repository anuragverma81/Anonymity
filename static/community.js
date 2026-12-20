
document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    // ==========================================
    // 1. INITIALIZATION
    // ==========================================

    if (typeof window.io !== "function") {
        console.error("Socket.IO client library is missing.");
        return;
    }

    const feed = document.querySelector("#community-feed");
    const commentsList = document.querySelector("#comments-list");

    const postId = commentsList?.dataset.postId || null;

    const socket = window.io({
        reconnection: true,
        reconnectionAttempts: Infinity,
        reconnectionDelay: 1000,
        reconnectionDelayMax: 5000,
        timeout: 20000,
        transports: ["websocket", "polling"]
    });

    console.log("Community realtime system initialized.");

    // ==========================================
    // 2. NOTIFICATIONS
    // ==========================================

    let notificationContainer = document.querySelector(
        "#notification-container"
    );

    if (!notificationContainer) {
        notificationContainer = document.createElement("div");
        notificationContainer.id = "notification-container";

        Object.assign(notificationContainer.style, {
            position: "fixed",
            top: "80px",
            right: "20px",
            zIndex: "9999",
            width: "min(350px, calc(100vw - 40px))"
        });

        document.body.appendChild(notificationContainer);
    }

    function showNotification(message) {
        const toast = document.createElement("div");

        toast.className = "alert alert-info shadow mb-2";
        toast.textContent = message;

        notificationContainer.appendChild(toast);

        setTimeout(() => toast.remove(), 5000);
    }

    socket.on("comment_count_updated", function (data) {
    console.log("Comment count updated:", data);

    const postCard = document.querySelector(
        `[data-post-id="${data.post_id}"]`
    );

    if (!postCard) return;

    const countElement = postCard.querySelector(".comment-count");

    if (countElement) {
        countElement.textContent = data.comment_count;
    }
});

    // ==========================================
    // 3. HELPER FUNCTIONS
    // ==========================================

    function createElement(tag, className = "", text = "") {
        const element = document.createElement(tag);

        if (className) {
            element.className = className;
        }

        element.textContent = text;

        return element;
    }

    function formatDate(value) {
        if (!value) return "";

        const date = new Date(value);

        return Number.isNaN(date.getTime())
            ? String(value)
            : date.toLocaleString();
    }

    function findByDataId(container, attribute, id) {
        if (!container || id == null) return null;

        return Array.from(
            container.querySelectorAll(`[${attribute}]`)
        ).find(element =>
            element.getAttribute(attribute) === String(id)
        );
    }

    function validObject(data) {
        return data !== null &&
            typeof data === "object" &&
            !Array.isArray(data);
    }

    // ==========================================
    // 4. RENDER NEW POSTS
    // ==========================================

    function renderPost(post) {
        if (!feed || !validObject(post) || post.id == null) {
            return;
        }

        // Prevent duplicate posts.
        if (findByDataId(feed, "data-post-id", post.id)) {
            return;
        }

        const authorId = post.user_id ?? post.author_id;

        const identityCode =
            post.identity_code || "Community member";

        feed.querySelector(".empty-state")?.remove();

        const article = createElement(
            "article",
            "card post-card mb-3"
        );

        article.dataset.postId = post.id;

        const body = createElement("div", "card-body");

        // Author
        const header = createElement(
            "div",
            "d-flex align-items-center gap-2 mb-3"
        );

        const avatar = createElement(
            "div",
            "avatar",
            identityCode.charAt(0)
        );

        const authorInfo = createElement("div");

        const profileLink = createElement(
            "a",
            "profile-link fw-semibold",
            identityCode
        );

        profileLink.href =
            `/u/${encodeURIComponent(identityCode)}`;

        const date = createElement(
            "div",
            "small text-secondary",
            formatDate(post.created_at)
        );

        authorInfo.append(profileLink, date);
        header.append(avatar, authorInfo);

        // Content
        const content = createElement(
            "p",
            "post-content",
            post.content || ""
        );

        // Actions
        const actions = createElement("div", "post-actions");

        const commentLink = createElement(
            "a",
            "",
            `Comment · ${Number(post.comment_count || 0)}`
        );

        commentLink.href = `/posts/${post.id}`;

        actions.appendChild(commentLink);

        const currentUserId = feed.dataset.currentUserId;

        if (
            currentUserId &&
            authorId != null &&
            String(authorId) !== String(currentUserId)
        ) {
            const privateForm = document.createElement("form");

            privateForm.method = "post";
            privateForm.action =
                `/posts/${post.id}/private-reply`;

            const privateButton = createElement(
                "button",
                "link-button",
                "Private reply"
            );

            privateButton.type = "submit";

            privateForm.appendChild(privateButton);
            actions.appendChild(privateForm);
        }

        const viewLink = createElement("a", "", "View post");

        viewLink.href = `/posts/${post.id}`;

        actions.appendChild(viewLink);

        body.append(header, content, actions);
        article.appendChild(body);

        const firstPost = feed.querySelector(".post-card");

        if (firstPost) {
            firstPost.before(article);
        } else {
            feed.appendChild(article);
        }

        console.log("New post rendered:", post.id);
    }

    // ==========================================
    // 5. RENDER NEW COMMENTS
    // ==========================================

    function renderComment(comment) {
        if (
            !commentsList ||
            !validObject(comment) ||
            comment.id == null
        ) {
            return;
        }

        // Only display comments belonging to this post.
        if (
            postId &&
            String(comment.post_id) !== String(postId)
        ) {
            return;
        }

        // Prevent duplicates.
        if (
            findByDataId(
                commentsList,
                "data-comment-id",
                comment.id
            )
        ) {
            return;
        }

        const identityCode =
            comment.identity_code || "Community member";

        commentsList.querySelector(
            ".empty-comments"
        )?.remove();

        const row = createElement("div", "comment-row");

        row.dataset.commentId = comment.id;

        const avatar = createElement(
            "div",
            "avatar avatar-sm",
            identityCode.charAt(0)
        );

        const bubble = createElement("div", "comment-bubble");

        const profileLink = createElement(
            "a",
            "profile-link fw-semibold",
            identityCode
        );

        profileLink.href =
            `/u/${encodeURIComponent(identityCode)}`;

        const content = createElement(
            "p",
            "mb-0 mt-1",
            comment.content || ""
        );

        bubble.append(profileLink, content);

        row.append(avatar, bubble);

        commentsList.appendChild(row);

        updateCommentCount(comment.comment_count);

        console.log("New comment rendered:", comment.id);
    }

    // ==========================================
    // 6. COMMENT COUNTER
    // ==========================================

    function updateCommentCount(serverCount = null) {
        const countElement =
            document.querySelector("#comment-count");

        if (!countElement || !commentsList) return;

        const existingCount =
            commentsList.querySelectorAll(
                "[data-comment-id]"
            ).length;

        const count =
            serverCount !== null &&
            Number.isFinite(Number(serverCount))
                ? Number(serverCount)
                : existingCount;

        countElement.textContent = count;
    }

    // ==========================================
    // 7. SOCKET CONNECTION
    // ==========================================

    function joinPostRoom() {
        if (!postId) return;

        socket.emit(
            "join_post",
            { post_id: Number(postId) },
            response => {
                if (response?.success) {
                    console.log(
                        "Successfully joined post room:",
                        postId
                    );
                } else {
                    console.error(
                        "Failed to join post room:",
                        response
                    );
                }
            }
        );
    }

    socket.on("connect", () => {
        console.log("Socket connected:", socket.id);

        showNotification("Connected to the community.");

        joinPostRoom();
    });

    socket.on("connect_error", error => {
        console.error(
            "Socket connection error:",
            error.message
        );
    });

    socket.on("disconnect", reason => {
        console.warn("Socket disconnected:", reason);
    });

    socket.io.on("reconnect", attempt => {
        console.log(
            "Socket reconnected. Attempts:",
            attempt
        );

        joinPostRoom();
    });

    // ==========================================
    // 8. REAL-TIME POST EVENTS
    // ==========================================

    socket.on("new_post", post => {
        console.log("Received new post:", post);

        renderPost(post);
    });

    // ==========================================
    // 9. REAL-TIME COMMENT EVENTS
    // ==========================================

    socket.on("new_comment", comment => {
        console.log("Received new comment:", comment);

        renderComment(comment);
    });

    // ==========================================
    // 10. NOTIFICATION EVENTS
    // ==========================================

    socket.on("notification", notification => {
        console.log("Notification received:", notification);

        if (!notification) return;

        showNotification(
            notification.message ||
            "You have a new notification."
        );

        document.dispatchEvent(
            new CustomEvent("community-notification", {
                detail: notification
            })
        );
    });

    // ==========================================
    // 11. ONLINE PRESENCE
    // ==========================================

    socket.on("presence", data => {
        console.log("Presence update:", data);

        const onlineElement =
            document.querySelector("#online");

        if (onlineElement && data?.online != null) {
            onlineElement.textContent = data.online;
        }
    });

    // ==========================================
    // 12. SYSTEM EVENTS
    // ==========================================

    socket.on("system", data => {
        console.log("System event:", data);
    });

    // ==========================================
    // 13. CONNECTION STATUS
    // ==========================================

    socket.on("connect", () => {
        document.documentElement.dataset.socketStatus =
            "connected";
    });

    socket.on("disconnect", () => {
        document.documentElement.dataset.socketStatus =
            "disconnected";
    });

});
