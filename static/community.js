
document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    // ==================================================
    // INITIALIZATION
    // ==================================================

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
        timeout: 20000
    });

    console.log("Community JavaScript initialized.");

    // ==================================================
    // NOTIFICATION CONTAINER
    // ==================================================

    let notificationContainer = document.querySelector(
        "#notification-container"
    );

    if (!notificationContainer) {
        notificationContainer = document.createElement("div");
        notificationContainer.id = "notification-container";

        notificationContainer.style.position = "fixed";
        notificationContainer.style.top = "80px";
        notificationContainer.style.right = "20px";
        notificationContainer.style.zIndex = "9999";
        notificationContainer.style.width = "min(350px, calc(100vw - 40px))";

        document.body.appendChild(notificationContainer);
    }

    function showNotification(message) {
        const toast = document.createElement("div");

        toast.className = "alert alert-info shadow mb-2";
        toast.textContent = message;

        notificationContainer.appendChild(toast);

        setTimeout(() => {
            toast.remove();
        }, 5000);
    }

    // ==================================================
    // HELPERS
    // ==================================================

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

        if (Number.isNaN(date.getTime())) {
            return String(value);
        }

        return date.toLocaleString();
    }

    function findByDataId(container, attribute, id) {
        if (!container) return null;

        return Array.from(
            container.querySelectorAll(`[${attribute}]`)
        ).find(element => {
            return element.getAttribute(attribute) === String(id);
        });
    }

    // ==================================================
    // POST RENDERING
    // ==================================================

    function renderPost(post) {
        if (!feed || !post || post.id == null) return;

        if (findByDataId(feed, "data-post-id", post.id)) {
            return;
        }

        const authorId = post.user_id ?? post.author_id;
        const identityCode = post.identity_code || "Community member";

        const emptyState = feed.querySelector(".empty-state");

        if (emptyState) {
            emptyState.remove();
        }

        const article = createElement("article", "card post-card mb-3");
        article.dataset.postId = post.id;

        const body = createElement("div", "card-body");

        // Author information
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

        profileLink.href = `/u/${encodeURIComponent(identityCode)}`;

        const date = createElement(
            "div",
            "small text-secondary",
            formatDate(post.created_at)
        );

        authorInfo.append(profileLink, date);
        header.append(avatar, authorInfo);

        // Post content
        const content = createElement(
            "p",
            "post-content",
            post.content || ""
        );

        // Post actions
        const actions = createElement("div", "post-actions");

        const commentLink = createElement(
            "a",
            "",
            `Comment · ${Number(post.comment_count || 0)}`
        );

        commentLink.href = `/posts/${post.id}`;

        const viewLink = createElement("a", "", "View post");
        viewLink.href = `/posts/${post.id}`;

        actions.appendChild(commentLink);

        const currentUserId = feed.dataset.currentUserId;

        if (
            currentUserId &&
            authorId != null &&
            String(authorId) !== String(currentUserId)
        ) {
            const privateForm = document.createElement("form");

            privateForm.method = "post";
            privateForm.action = `/posts/${post.id}/private-reply`;

            const privateButton = createElement(
                "button",
                "link-button",
                "Private reply"
            );

            privateForm.appendChild(privateButton);
            actions.appendChild(privateForm);
        }

        actions.appendChild(viewLink);

        body.append(header, content, actions);
        article.appendChild(body);

        const firstPost = feed.querySelector(".post-card");

        if (firstPost) {
            firstPost.before(article);
        } else {
            feed.appendChild(article);
        }

        console.log("Post rendered:", post.id);
    }

    // ==================================================
    // COMMENT RENDERING
    // ==================================================

    function renderComment(comment) {
        if (!commentsList || !comment || comment.id == null) {
            return;
        }

        if (findByDataId(commentsList, "data-comment-id", comment.id)) {
            return;
        }

        const identityCode = comment.identity_code || "Community member";

        const emptyMessage = commentsList.querySelector(".empty-comments");

        if (emptyMessage) {
            emptyMessage.remove();
        }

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

        profileLink.href = `/u/${encodeURIComponent(identityCode)}`;

        const content = createElement(
            "p",
            "mb-0 mt-1",
            comment.content || ""
        );

        bubble.append(profileLink, content);
        row.append(avatar, bubble);

        commentsList.appendChild(row);

        updateCommentCount();

        console.log("Comment rendered:", comment.id);
    }

    function updateCommentCount() {
        const countElement = document.querySelector("#comment-count");

        if (!countElement || !commentsList) return;

        countElement.textContent = commentsList.querySelectorAll(
            "[data-comment-id]"
        ).length;
    }

    // ==================================================
    // SOCKET CONNECTION
    // ==================================================

    socket.on("connect", () => {
        console.log("Socket.IO connected:", socket.id);

        showNotification("Connected to the community.");

        if (postId) {
            socket.emit("join_post", {
                post_id: Number(postId)
            });

            console.log("Requested post room:", postId);
        }
    });

    socket.on("connect_error", error => {
        console.error("Socket connection failed:", error.message);
    });

    socket.on("disconnect", reason => {
        console.warn("Socket disconnected:", reason);
    });

    socket.io.on("reconnect", attempt => {
        console.log("Socket reconnected after attempts:", attempt);
    });

    // ==================================================
    // NEW POST EVENT
    // ==================================================

    socket.on("new_post", post => {
        console.log("Received new_post:", post);

        renderPost(post);
    });

    // ==================================================
    // NEW COMMENT EVENT
    // ==================================================

    socket.on("new_comment", comment => {
        console.log("Received new_comment:", comment);

        if (
            postId &&
            String(comment.post_id) === String(postId)
        ) {
            renderComment(comment);
        }
    });

    // ==================================================
    // NOTIFICATION EVENT
    // ==================================================

    socket.on("notification", notification => {
        console.log("Received notification:", notification);

        if (!notification) return;

        showNotification(
            notification.message || "You have a new notification."
        );

        document.dispatchEvent(
            new CustomEvent("community-notification", {
                detail: notification
            })
        );
    });

    // ==================================================
    // PRESENCE EVENT
    // ==================================================

    socket.on("presence", data => {
        console.log("Community presence:", data);

        const onlineElement = document.querySelector("#online");

        if (onlineElement && data) {
            onlineElement.textContent = data.online;
        }
    });

    // ==================================================
    // SYSTEM EVENT
    // ==================================================

    socket.on("system", data => {
        console.log("Community system event:", data);
    });

});
