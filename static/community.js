
(() => {
    const feed = document.getElementById("community-feed");
    const commentsList = document.getElementById("comments-list");

    // Do nothing on pages without a feed or comment section.
    if (!feed && !commentsList) return;

    const socket = io({
        transports: ["websocket", "polling"]
    });

    const escapeUrl = (value) => encodeURIComponent(value);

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

    function addPost(post) {
        if (!feed || !post.id) return;

        if (feed.querySelector(`[data-post-id="${post.id}"]`)) {
            return;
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
            post.identity_code
        );

        profileLink.href = `/u/${escapeUrl(post.identity_code)}`;

        const date = createElement(
            "div",
            "small text-secondary",
            post.created_at || ""
        );

        authorInfo.append(profileLink, date);
        header.append(avatar, authorInfo);

        const content = createElement(
            "p",
            "post-content",
            post.content
        );

        const actions = createElement("div", "post-actions");

        const commentLink = createElement(
            "a",
            "",
            `Comment · ${post.comment_count || 0}`
        );

        commentLink.href = `/posts/${post.id}`;

        const viewLink = createElement("a", "", "View post");
        viewLink.href = `/posts/${post.id}`;

        actions.append(commentLink);

        if (
            Number(post.author_id) !==
            Number(feed.dataset.currentUserId)
        ) {
            const privateForm = document.createElement("form");
            privateForm.method = "post";
            privateForm.action = `/posts/${post.id}/private-reply`;

            const privateButton = createElement(
                "button",
                "link-button",
                "Private reply"
            );

            privateForm.append(privateButton);
            actions.append(privateForm);
        }

        actions.append(viewLink);

        body.append(header, content, actions);
        article.append(body);

        feed.prepend(article);

        const emptyState = document.getElementById("empty-feed");

        if (emptyState) {
            emptyState.remove();
        }
    }

    function addComment(comment) {
        if (!commentsList || !comment.id) return;

        if (
            commentsList.querySelector(
                `[data-comment-id="${comment.id}"]`
            )
        ) {
            return;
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
            comment.identity_code
        );

        profileLink.href = `/u/${escapeUrl(comment.identity_code)}`;

        const codeLink = createElement(
            "a",
            "code-link small",
            comment.identity_code
        );

        codeLink.href = `/u/${escapeUrl(comment.identity_code)}`;

        const content = createElement(
            "p",
            "mb-0 mt-1",
            comment.content
        );

        bubble.append(profileLink, document.createTextNode(" "), codeLink, content);
        row.append(avatar, bubble);

        commentsList.append(row);

        const count = document.getElementById("comment-count");

        if (count) {
            const current = Number(count.textContent) || 0;
            count.textContent = current + 1;
        }

        const empty = document.getElementById("empty-comments");

        if (empty) {
            empty.remove();
        }
    }

    // Live community feed.
    if (feed) {
        socket.on("new_post", addPost);
    }

    // Live comments on the currently opened post.
    if (commentsList) {
        const postId = Number(commentsList.dataset.postId);

        socket.on("connect", () => {
            socket.emit("join_post", {
                post_id: postId
            });
        });

        socket.on("new_comment", (comment) => {
            if (Number(comment.post_id) !== postId) return;
            addComment(comment);
        });
    }

    socket.on("connect_error", (error) => {
        console.error("Community Socket.IO connection failed:", error.message);
    });

})();
