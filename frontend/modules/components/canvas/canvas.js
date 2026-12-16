import { state } from "@modules/state.js";
import { SUGGESTIONS } from "@utils/constants.js";
import { byId, clone } from "@utils/dom.js";
import { formatPrice } from "@utils/format.js";
import { productItem, syncCompareControls } from "@components/shop/product-list.js";
import { ordersView } from "@components/orders/orders-view.js";
import { comparisonView } from "@components/comparison/comparison-view.js";

/** The welcome: what the assistant can do, and what to try asking. */
function heroView() {
    const view = clone("hero-template");
    const prompts = [];
    for (const suggestion of SUGGESTIONS) {
        const item = clone("prompt-template");
        item.querySelector("button").dataset.text = suggestion.text;
        item.querySelector(".ico").textContent = suggestion.icon;
        item.querySelector(".lbl").textContent = suggestion.label;
        item.querySelector(".txt").textContent = suggestion.text;
        prompts.push(item);
    }
    view.querySelector(".try-asking").replaceChildren(...prompts);
    return view;
}

/** What the assistant searched for, as chips above its results. */
function searchChips(search) {
    const labels = [];
    if (search.query) labels.push(`“${search.query}”`);
    if (search.max_price) labels.push(`Under ${formatPrice(search.max_price)}`);

    const chips = [];
    for (const label of labels) {
        const chip = clone("chip-template");
        chip.classList.add("assistant");
        chip.querySelector(".chip-text").textContent = label;
        chip.querySelector("button").remove();
        chips.push(chip);
    }
    return chips;
}

/** The left of the screen next to the chat: the welcome, until the assistant finds something to show. */
export function renderCanvas() {
    const found = state.canvas;
    if (!found) return heroView();
    if (found.type === "orders") return ordersView(found.data.orders);
    if (found.type === "comparison") return comparisonView(found.data);

    const view = clone("results-template");
    const products = found.data.products;
    view.querySelector("#results-title").textContent = `${products.length} result${products.length === 1 ? "" : "s"}`;
    view.querySelector(".chips").replaceChildren(...searchChips(found.data));
    view.querySelector(".grid").replaceChildren(...products.map(productItem));
    view.querySelector(".note").hidden = products.length > 0;
    syncCompareControls(view);
    return view;
}

/** Show the canvas, if the assistant's screen is the one open. */
export function showCanvas() {
    if (state.screen === "assistant") byId("screen").replaceChildren(renderCanvas());
}
