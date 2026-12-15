import { api } from "@services/http.js";

/**
 * Send the shopper's message and read the assistant's answer as it arrives. The server sends events as text: "event: token", then
 * "data: {...}", then a blank line. `onEvent` is called with the name and the data of each one.
 * @param {string} userId
 * @param {string} sessionId
 * @param {string} message
 * @param {string|null} intent
 * @param {(name: string, data: object) => void} onEvent
 */
export async function streamChat(userId, sessionId, message, intent, onEvent) {
    const url = new URL("/api/chat", location.origin);
    url.searchParams.set("user_id", userId);
    const body = JSON.stringify({ session_id: sessionId, message, intent });
    const response = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body });
    if (!response.ok) throw new Error("The assistant could not answer. Try again.");

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const blocks = buffer.split("\n\n");
        buffer = blocks.pop();
        for (const block of blocks) {
            const name = block.match(/^event: (.*)$/m)[1];
            const data = JSON.parse(block.match(/^data: (.*)$/m)[1]);
            onEvent(name, data);
        }
    }
}

/** What the assistant remembers about the shopper, and the summary of this conversation. */
export function fetchMemory(sessionId) {
    return api(`/api/chat/memory?session_id=${encodeURIComponent(sessionId)}`);
}

/** The shopper's earlier conversations, newest first: the session's ID, a title and when it began. */
export function fetchSessions() {
    return api("/api/chat/sessions");
}

/** One earlier conversation, with its messages and its summary. */
export function fetchSession(sessionId) {
    return api(`/api/chat/sessions/${encodeURIComponent(sessionId)}`);
}
