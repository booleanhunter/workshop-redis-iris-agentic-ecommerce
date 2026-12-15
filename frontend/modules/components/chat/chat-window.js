import { state } from "@modules/state.js";
import { SUGGESTIONS } from "@utils/constants.js";
import { byId, clone, scrollChat, showNotice } from "@utils/dom.js";
import { formatReply } from "@utils/message-formatter.js";
import { fetchSession, streamChat } from "@services/chat-service.js";
import { showCanvas } from "@components/canvas/canvas.js";
import { renderMemory } from "@components/memory/memory-panel.js";
import { updateStep } from "@components/chat/chat-steps.js";
import { applyAttachment, attachmentCard } from "@components/chat/chat-attachments.js";
import { replyFooter } from "@components/chat/chat-reply-footer.js";

/** Add a message to the conversation. `kind` is "user" or "bot". Returns the message. */
export function addMessage(kind, text, extraClass = "") {
    const message = clone("message-template");
    message.classList.add(kind);
    if (extraClass) message.classList.add(extraClass);
    message.querySelector(".bubble").textContent = text;
    byId("messages").append(message);
    scrollChat();
    return message;
}

/** Start a new conversation, with a greeting. A conversation is a session in Agent Memory, which remembers what was said. */
export function resetChat() {
    state.sessionId = crypto.randomUUID();
    state.canvas = null;
    showPane("chat");
    byId("messages").replaceChildren();
    addMessage("bot", `Hi ${state.user.name}. I can search the shop, and tell you what is in your cart and where your orders are. Try one of the prompts below.`);
    showCanvas();
}

/** Open an earlier conversation: show its messages, and carry on in the same session, so the assistant remembers it. */
export async function openSession(sessionId) {
    if (state.chatBusy) return;
    try {
        const conversation = await fetchSession(sessionId);
        state.sessionId = sessionId;
        state.canvas = null;
        byId("messages").replaceChildren();
        for (const message of conversation.messages) {
            if (message.role === "user") {
                addMessage("user", message.content);
            } else {
                const reply = addMessage("bot", "");
                reply.querySelector(".bubble").innerHTML = formatReply(message.content);
            }
        }
        showCanvas();
        showPane("chat");
    } catch (error) {
        showNotice(error.message);
    }
}

/** Show the chat, or the memory, in the panel next to the shop. */
export function showPane(pane) {
    document.querySelectorAll("#chat-tabs button").forEach((button) => button.setAttribute("aria-current", String(button.dataset.pane === pane)));
    for (const id of ["messages", "suggest", "composer"]) {
        byId(id).hidden = pane !== "chat";
    }
    byId("memory-pane").hidden = pane !== "memory";
    if (pane === "memory") renderMemory();
}

/** On a narrow screen, shrink the chat to its header so the results behind it show, or open it again. */
export function setChatMinimized(minimized) {
    byId("main").classList.toggle("chat-minimized", minimized);
    const toggle = byId("chat-toggle");
    toggle.setAttribute("aria-expanded", String(!minimized));
    const label = minimized ? "Open chat" : "Minimize chat";
    toggle.setAttribute("aria-label", label);
    toggle.title = label;
}

/** The things to try asking, as chips under the chat. */
export function buildSuggestions() {
    const items = [];
    for (const suggestion of SUGGESTIONS) {
        const item = clone("suggestion-template");
        const button = item.querySelector("button");
        button.textContent = suggestion.text;
        button.dataset.text = suggestion.text;
        items.push(item);
    }
    byId("suggest").replaceChildren(...items);
}

/** Do what one event from the assistant says: a step, an attachment, a piece of the reply, or the end. */
function handleChatEvent(name, data, turn) {
    if (name === "step") {
        updateStep(turn.stepList, data);
    } else if (name === "attachment") {
        byId("messages").append(attachmentCard(data));
        applyAttachment(data);
        scrollChat();
    } else if (name === "token") {
        if (!turn.bubble) turn.bubble = addMessage("bot", "").querySelector(".bubble");
        turn.answer += data.text;
        turn.bubble.innerHTML = formatReply(turn.answer);
        scrollChat();
    } else if (name === "done") {
        byId("messages").append(replyFooter(data));
        scrollChat();
    } else if (name === "error") {
        throw new Error(data.message);
    }
}

/** Send the shopper's message, and show the assistant's steps and answer as they arrive. */
export async function runTurn(text, intent = null) {
    if (state.chatBusy || !text) return;
    state.chatBusy = true;
    byId("composer-send").disabled = true;
    addMessage("user", text);

    const stepBox = clone("steps-template");
    byId("messages").append(stepBox);
    const turn = { stepList: stepBox.querySelector(".step-list"), bubble: null, answer: "" };
    try {
        await streamChat(state.user.user_id, state.sessionId, text, intent, (name, data) => handleChatEvent(name, data, turn));
    } catch (error) {
        addMessage("bot", error.message, "refused");
    } finally {
        if (!turn.stepList.children.length) stepBox.remove();
        state.chatBusy = false;
        byId("composer-send").disabled = false;
    }
}
