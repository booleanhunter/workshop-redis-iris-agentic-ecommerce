import { state } from "@modules/state.js";
import { FILTER_GROUPS, PAGE_SIZE, SCORE_LABELS } from "@utils/constants.js";
import { byId, clone, setPrice, showNotice } from "@utils/dom.js";
import { formatPrice } from "@utils/format.js";
import { fetchProducts } from "@services/product-service.js";
import { syncSidebar } from "@components/sidebar/filters-sidebar.js";

// Only the answer to the latest search is shown, even if an older one arrives later
let latestSearch = 0;
const COMPARE_MIN = 2;
const COMPARE_MAX = 4;

/** Keep the card buttons and compare bar in step with the two-to-four product compare bucket. */
export function syncCompareControls(root = document) {
    const selectedIds = new Set(state.compareProducts.map((product) => product.product_id));
    root.querySelectorAll("[data-compare-product]").forEach((button) => {
        const selected = selectedIds.has(Number(button.dataset.compareProduct));
        button.classList.toggle("selected", selected);
        button.setAttribute("aria-pressed", String(selected));
        button.textContent = selected ? "✓ Compare" : "+ Compare";
    });

    const count = state.compareProducts.length;
    root.querySelectorAll("[data-compare-bar]").forEach((bar) => (bar.hidden = count === 0));
    root.querySelectorAll("[data-compare-count]").forEach((label) => {
        label.textContent = count < COMPARE_MIN ? `${count} selected · choose ${COMPARE_MIN - count} more` : `${count} selected`;
    });
    root.querySelectorAll("[data-run-compare]").forEach((button) => {
        button.disabled = count < COMPARE_MIN;
        button.textContent = count < COMPARE_MIN ? "Compare selected" : `Compare ${count} products`;
    });
}

/** Add or remove one card from Compare. The demo's compare bucket holds no more than four products. */
export function toggleCompare(product) {
    const selected = state.compareProducts.some((entry) => entry.product_id === product.product_id);
    if (selected) {
        state.compareProducts = state.compareProducts.filter((entry) => entry.product_id !== product.product_id);
    } else if (state.compareProducts.length >= COMPARE_MAX) {
        showNotice(`Compare holds ${COMPARE_MAX} products. Remove one first.`);
        return;
    } else {
        state.compareProducts = [...state.compareProducts, product];
    }
    syncCompareControls();
}

/** Empty the compare bucket. */
export function clearCompare() {
    state.compareProducts = [];
    syncCompareControls();
}

/** A self-contained comparison request: it routes through compare_products and gives the agent the exact selected records. */
export function compareRequest() {
    if (state.compareProducts.length < COMPARE_MIN) return "";
    const categories = [...new Set(state.compareProducts.map((product) => product.sub_category))];
    const heading = categories.length === 1 ? `${categories[0]} products` : "products from mixed categories";
    const records = state.compareProducts.map((product, index) => {
        return [
            `${index + 1}. ${product.name} (product ID ${product.product_id})`,
            `Brand: ${product.brand}; category: ${product.category} / ${product.sub_category}`,
            `Price: ₹${product.price}; rating: ${product.rating}; stock: ${product.stock_quantity}`,
            `Colours: ${product.colours.join(", ") || "not in the data"}; sizes: ${product.sizes.join(", ") || "not in the data"}`,
            `Usage: ${product.usage}; season: ${product.season}; description: ${(product.description || "not in the data").slice(0, 600)}`,
        ].join("\n");
    });
    return `Compare these selected ${heading} using the approved comparison playbook. Recommend one.\n\n${records.join("\n\n")}`;
}

/** The URL parameters for the filters the shopper has chosen. */
function productQuery() {
    const filters = state.filters;
    const query = new URLSearchParams({ page: filters.page, page_size: PAGE_SIZE, sort: filters.sort });
    if (filters.text) query.set("q", filters.text);
    for (const group of FILTER_GROUPS) {
        for (const value of filters.selected[group.key]) {
            query.append(group.parameter, value);
        }
    }
    if (filters.maximumPrice !== null && filters.maximumPrice < state.filterOptions.price.maximum) {
        query.set("max_price", filters.maximumPrice);
    }
    if (filters.inStockOnly) query.set("in_stock", "true");
    return query;
}

/** A product as a card in a grid. */
export function productItem(product) {
    const item = clone("product-card-template");
    const photo = item.querySelector("img");
    photo.src = product.image_url;
    photo.alt = product.name;
    item.querySelector(".brand").textContent = product.brand;
    item.querySelector(".open").textContent = product.name;
    item.querySelectorAll("[data-open]").forEach((element) => (element.dataset.open = product.product_id));
    setPrice(item.querySelector(".price"), product.price);
    item.querySelector(".meta").textContent = `★ ${product.rating} · ${product.sub_category} · ${product.gender} · ${product.sizes.join(", ")}`;

    const stock = item.querySelector(".stock");
    stock.hidden = product.stock_quantity > 5;
    stock.textContent = product.stock_quantity === 0 ? "Sold out" : `Only ${product.stock_quantity} left`;

    if (product.scores) {
        const scores = item.querySelector(".scores");
        scores.hidden = false;
        const parts = [];
        for (const [name, value] of Object.entries(product.scores)) {
            parts.push(`${SCORE_LABELS[name]} ${value}`);
        }
        scores.textContent = "Scores: " + parts.join(" · ");
    }

    const add = item.querySelector(".add");
    add.dataset.add = product.product_id;
    add.disabled = product.stock_quantity === 0;

    const compare = item.querySelector("[data-compare-product]");
    compare.dataset.compareProduct = product.product_id;
    compare.addEventListener("click", () => toggleCompare(product));
    const selected = state.compareProducts.some((entry) => entry.product_id === product.product_id);
    compare.classList.toggle("selected", selected);
    compare.setAttribute("aria-pressed", String(selected));
    compare.textContent = selected ? "✓ Compare" : "+ Compare";
    return item;
}

/** One chosen filter, as a chip with a button to take it away. */
function chipItem(label, remove) {
    const item = clone("chip-template");
    item.querySelector(".chip-text").textContent = label;
    const button = item.querySelector("button");
    button.dataset.removeChip = remove;
    button.setAttribute("aria-label", `Remove ${label}`);
    return item;
}

/** Show the chosen filters as chips above the products. */
function renderChips() {
    const filters = state.filters;
    const chips = [];
    for (const group of FILTER_GROUPS) {
        for (const value of filters.selected[group.key]) {
            chips.push(chipItem(value, `${group.key}|${value}`));
        }
    }
    if (filters.maximumPrice !== null && filters.maximumPrice < state.filterOptions.price.maximum) {
        chips.push(chipItem(`Under ${formatPrice(filters.maximumPrice)}`, "price|"));
    }
    if (filters.inStockOnly) chips.push(chipItem("In stock", "stock|"));
    byId("active-chips").replaceChildren(...chips);
}

/** Open the shop: the search bar and the grid, then the first page of products. */
export async function renderShop() {
    byId("screen").replaceChildren(clone("shop-template"));
    syncCompareControls();
    byId("search-text").value = state.filters.text;
    byId("sort").value = state.filters.sort;
    syncSidebar();
    await loadProducts();
}

/** Ask for the products that match the filters. `more` adds the next page to the grid instead of starting again. */
export async function loadProducts({ more = false } = {}) {
    const request = ++latestSearch;
    const filters = state.filters;
    renderChips();
    try {
        const result = await fetchProducts(productQuery());
        if (request !== latestSearch || state.screen !== "shop") return;

        const total = document.createElement("strong");
        total.textContent = result.total.toLocaleString("en-IN");
        byId("result-count").replaceChildren(total, ` product${result.total === 1 ? "" : "s"}`);
        byId("search-details").textContent = `| ${result.duration_milliseconds} ms | ${result.command}`;

        const cards = result.products.map(productItem);
        if (more) byId("grid").append(...cards);
        else byId("grid").replaceChildren(...cards);

        const remaining = result.total - byId("grid").children.length;
        byId("no-results").hidden = result.total > 0;
        byId("more").hidden = remaining <= 0;
    } catch (error) {
        if (more) filters.page -= 1;
        if (request === latestSearch && state.screen === "shop") showNotice(error.message);
    }
}

/** Change the filters, go back to the first page, and search again. */
export function changeFilters(change) {
    change(state.filters);
    state.filters.page = 1;
    syncSidebar();
    return loadProducts();
}
