// app.js - streamAssist Frontend Controller

document.addEventListener("DOMContentLoaded", () => {
    const queryInput = document.getElementById("user-query-input");
    const sendBtn = document.getElementById("send-query-btn");
    const chatHistory = document.getElementById("chat-history-container");
    const welcomeOverlay = document.getElementById("welcome-overlay");

    // Send query on button click
    sendBtn.addEventListener("click", () => {
        submitQuery();
    });

    // Send query on Enter key press
    queryInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            submitQuery();
        }
    });

    // Handle suggestion card clicks
    window.setQuery = function(text) {
        queryInput.value = text;
        submitQuery();
    };

    function submitQuery() {
        const queryText = queryInput.value.trim();
        if (!queryText) return;

        // Hide welcome overlay on first search
        if (welcomeOverlay && !welcomeOverlay.classList.contains("hide")) {
            welcomeOverlay.classList.add("hide");
        }

        // 1. Render User Message
        appendMessage("user", queryText);
        queryInput.value = ""; // Clear input
        
        // Disable input during response stream
        queryInput.disabled = true;
        sendBtn.disabled = true;

        // 2. Render Model Response Container with Loading Indicator
        const modelMessageEl = appendMessage("model", "", true);

        // 3. Connect to Server-Sent Events (SSE) API
        const encodedQuery = encodeURIComponent(queryText);
        const eventSource = new EventSource(`/api/query?q=${encodedQuery}`);

        let fullText = "";
        const contentArea = modelMessageEl.querySelector(".msg-content");
        const typingIndicator = modelMessageEl.querySelector(".typing-indicator");

        eventSource.onmessage = (event) => {
            // Remove typing indicator on first data chunk
            if (typingIndicator) {
                typingIndicator.remove();
            }

            try {
                const data = JSON.parse(event.data);
                
                if (data.error) {
                    contentArea.innerHTML = `<span style="color: #ea4335;"><i class="fa-solid fa-triangle-exclamation"></i> ${data.error}</span>`;
                    eventSource.close();
                    enableInput();
                    return;
                }

                if (data.text) {
                    fullText += data.text;
                    contentArea.innerHTML = formatMarkdown(fullText);
                    chatHistory.scrollTop = chatHistory.scrollHeight;
                }
            } catch (err) {
                console.error("Failed to parse SSE event:", err);
            }
        };

        eventSource.onerror = (err) => {
            console.error("SSE connection error:", err);
            eventSource.close();
            if (typingIndicator) {
                typingIndicator.remove();
            }
            if (!fullText) {
                contentArea.innerHTML = `<span style="color: #ea4335;"><i class="fa-solid fa-triangle-exclamation"></i> Connection failed. Please check your credentials or backend logs.</span>`;
            }
            enableInput();
        };

        function enableInput() {
            queryInput.disabled = false;
            sendBtn.disabled = false;
            queryInput.focus();
        }

        eventSource.addEventListener("end", () => {
            eventSource.close();
            enableInput();
        });
    }

    // Helper to append a chat bubble
    function appendMessage(role, text, isLoading = false) {
        const bubble = document.createElement("div");
        bubble.className = `message-bubble ${role}`;

        const avatar = document.createElement("div");
        avatar.className = "msg-avatar";
        avatar.innerHTML = role === "user" ? '<i class="fa-solid fa-user"></i>' : '<i class="fa-solid fa-wand-magic-sparkles"></i>';

        const content = document.createElement("div");
        content.className = "msg-content";

        if (isLoading) {
            content.innerHTML = `
                <div class="typing-indicator">
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                </div>
            `;
        } else {
            content.innerHTML = formatMarkdown(text);
        }

        bubble.appendChild(avatar);
        bubble.appendChild(content);
        chatHistory.appendChild(bubble);

        // Auto-scroll
        chatHistory.scrollTop = chatHistory.scrollHeight;

        return bubble;
    }

    // Very basic markdown formatting parser
    function formatMarkdown(text) {
        // Safe characters escaping
        let html = text
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;");

        // Bold text format
        html = html.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");

        // Code blocks inline
        html = html.replace(/`(.*?)`/g, "<code>$1</code>");

        // Handle tables
        if (html.includes("|")) {
            html = parseMarkdownTables(html);
        }

        // Linebreaks & lists
        const lines = html.split("\n");
        let formattedLines = [];
        let inList = false;

        for (let line of lines) {
            line = line.trim();
            
            // Check for list bullet points
            if (line.startsWith("* ") || line.startsWith("- ")) {
                if (!inList) {
                    formattedLines.push("<ul>");
                    inList = true;
                }
                formattedLines.push(`<li>${line.substring(2)}</li>`);
            } else {
                if (inList) {
                    formattedLines.push("</ul>");
                    inList = false;
                }
                formattedLines.push(line ? `<p>${line}</p>` : "");
            }
        }
        if (inList) {
            formattedLines.push("</ul>");
        }

        return formattedLines.join("");
    }

    // Simple markdown table parser helper
    function parseMarkdownTables(text) {
        const lines = text.split("\n");
        let formattedLines = [];
        let inTable = false;
        let tableHeaderRead = false;

        for (let line of lines) {
            line = line.trim();
            if (line.startsWith("|") && line.endsWith("|")) {
                // Skip table dividers (e.g. |---|---|)
                if (line.includes("-") && !line.match(/[a-zA-Z0-9]/)) {
                    continue;
                }
                
                if (!inTable) {
                    formattedLines.push("<table>");
                    inTable = true;
                    tableHeaderRead = false;
                }

                const cells = line.split("|").slice(1, -1).map(c => c.trim());
                formattedLines.push("<tr>");
                for (let cell of cells) {
                    const tag = !tableHeaderRead ? "th" : "td";
                    formattedLines.push(`<${tag}>${cell}</${tag}>`);
                }
                formattedLines.push("</tr>");
                tableHeaderRead = true;
            } else {
                if (inTable) {
                    formattedLines.push("</table>");
                    inTable = false;
                }
                formattedLines.push(line);
            }
        }
        if (inTable) {
            formattedLines.push("</table>");
        }
        return formattedLines.join("\n");
    }
});
