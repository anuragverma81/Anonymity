
document.addEventListener("DOMContentLoaded", function () {
    // Check that Socket.IO is loaded.
    if (typeof io === "undefined") {
        console.error("Socket.IO is not loaded. Check base.html.");
        return;
    }

    const socket = io();

    const feed = document.querySelector("#community-feed");
    const commentsList = document.querySelector("#comments-list");

    const postId = commentsList
        ? commentsList.dataset.postId
        : null;

    // --------------------------------------------------
    // HELPER FUNCTIONS
    // --------------------------------------------------

    function createElement(tag, className, text) {
        const element = document.createElement(tag);

        if (className) {
            element.className = className;
        }

        if (text !== undefined) {
            element.textContent = text;
        }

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

    function postAlreadyExists(id) {
        return document.querySelector(
            `[data-post-id="${CSS.escape(String(id))}"]`
        );
    }

    function commentAlreadyExists(id) {
        return document.querySelector(
            `[data-comment-id="${CSS.escape(String(id))}"]`
        );
    }

    // --------------------------------------------------
    // LIVE POST RENDERING
    // --------------------------------------------------

    function renderPost(post) {
        if (!feed || !post || post.id == null) return;

        if (postAlreadyExists(post.id)) return;

        const emptyState = feed.querySelector(".empty-state");

        if (emptyState) {
            emptyState.remove();
        }

        const article = createElement("article", "card post-card mb-3");
        article.dataset.postId = post.id;

        const body = createElement("div", "card-body");

        const header = createElement(
            "div",
            "d-flex align-items-center gap-2 mb-3"
        );

        const avatar = createElement(
            "div",
            "avatar",
            (post.identity_code || "?").charAt(0)
        );

        const authorInfo = createElement("div");

        const profileLink = createElement(
            "a",
            "profile-link fw-semibold",
            post.identity_code || "Community member"
        );

        profileLink.href = `/u/${encodeURIComponent(post.identity_code || "")}`;

        const date = createElement(
            "div",
            "small text-secondary",
            formatDate(post.created_at)
        );

        authorInfo.append(profileLink, date);
        header.append(avatar, authorInfo);

        const content = createElement("p", "post-content", post.content || "");

        const actions = createElement("div", "post-actions");

        const commentLink = createElement(
            "a",
            "",
            "Comment · 0"
        );

        commentLink.href = `/posts/${post.id}`;

        const viewLink = createElement("a", "", "View post");
        viewLink.href = `/posts/${post.id}`;

        actions.append(commentLink);

        const currentUserId = feed.dataset.currentUserId;

        if (
            currentUserId &&
            String(post.user_id) !== String(currentUserId)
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
    }

    // --------------------------------------------------
    // LIVE COMMENT RENDERING
    // --------------------------------------------------

    function renderComment(comment) {
        if (!commentsList || !comment || comment.id == null) return;

        if (commentAlreadyExists(comment.id)) return;

        const emptyMessage = commentsList.querySelector(".empty-comments");

        if (emptyMessage) {
            emptyMessage.remove();
        }

        const row = createElement("div", "comment-row");
        row.dataset.commentId = comment.id;

        const avatar = createElement(
            "div",
            "avatar avatar-sm",
            (comment.identity_code || "?").charAt(0)
        );

        const bubble = createElement("div", "comment-bubble");

        const profileLink = createElement(
            "a",
            "profile-link fw-semibold",
            comment.identity_code || "Community member"
        );

        profileLink.href = `/u/${encodeURIComponent(comment.identity_code || "")}`;

        const content = createElement(
            "p",
            "mb-0 mt-1",
            comment.content || ""
        );

        bubble.append(profileLink, content);
        row.append(avatar, bubble);

        commentsList.appendChild(row);

        const countElement = document.querySelector("#comment-count");

        if (countElement) {
            const currentCount = Number(countElement.textContent) || 0;
            countElement.textContent = currentCount + 1;
        }
    }

    // --------------------------------------------------
    // SOCKET.IO EVENTS
    // --------------------------------------------------

    socket.on("connect", function () {
        console.log("Socket.IO connected:", socket.id);

        // Join the room for this post's public comments.
        if (postId) {
            socket.emit("join_post", {
                post_id: Number(postId)
            });
        }
    });

    socket.on("connect_error", function (error) {
        console.error("Socket.IO connection error:", error.message);
    });

    socket.on("new_post", function (post) {
        console.log("New post received:", post);
        renderPost(post);
    });

    socket.on("new_comment", function (comment) {
        console.log("New comment received:", comment);

        if (
            postId &&
            String(comment.post_id) === String(postId)
        ) {
            renderComment(comment);
        }
    });

    socket.on("disconnect", function (reason) {
        console.warn("Socket.IO disconnected:", reason);
    });
});
