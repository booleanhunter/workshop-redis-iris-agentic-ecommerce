/** The filter groups in the shop's sidebar: the key in the data, the name of the URL parameter, the label, and whether it starts open. */
export const FILTER_GROUPS = [
    { key: "gender", parameter: "gender", label: "Gender", open: true },
    { key: "category", parameter: "category", label: "Category", open: true },
    { key: "sub_category", parameter: "sub_category", label: "Type" },
    { key: "brand", parameter: "brand", label: "Brand" },
    { key: "colours", parameter: "colour", label: "Colour" },
    { key: "sizes", parameter: "size", label: "Size" },
    { key: "usage", parameter: "usage", label: "Usage" },
    { key: "season", parameter: "season", label: "Season" },
];

export const PAGE_SIZE = 24;

/** How each score of a search is named when a developer looks at a product card. */
export const SCORE_LABELS = { text_score: "BM25", vector_similarity: "vector", combined_score: "RRF" };

export const DEVELOPER_STORAGE_KEY = "redi-to-wear-developer";

/** What a shopper can try asking: the card on the welcome screen, and the chip under the chat. */
export const SUGGESTIONS = [
    { icon: "🔎", label: "Find a product", text: "Find me something to wear" },
    { icon: "⚖️", label: "Compare products", text: "Help me compare products" },
    { icon: "🛒", label: "Check your cart", text: "What is in my cart?" },
    { icon: "📦", label: "Track an order", text: "Where is my order?" },
];

/** The layout of each screen: the filters beside the shop, the chat beside the assistant's results, or one column. */
export const SCREEN_MODES = { shop: "mode-shop", assistant: "mode-assistant", cart: "mode-plain", orders: "mode-plain" };
