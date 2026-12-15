import { FILTER_GROUPS } from "@utils/constants.js";

/** The shop's filters with nothing chosen, on the first page. */
export function emptyFilters() {
    const selected = {};
    for (const group of FILTER_GROUPS) {
        selected[group.key] = [];
    }
    return { text: "", selected, maximumPrice: null, inStockOnly: false, sort: "relevance", page: 1 };
}

/** What the page knows right now. Every part of the page reads and changes this one object. */
export const state = {
    user: null,
    screen: "shop",
    filterOptions: null,
    filters: emptyFilters(),
    cart: { lines: [], item_count: 0, total: 0 },
    orders: [],
    returning: null,
    compareProducts: [],
    sessionId: null,
    canvas: null,
    chatBusy: false,
};
