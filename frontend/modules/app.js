/** The page starts here: it listens for every click, change and submit, and starts at the login page or, with ?user= in the address, in the shop. */

import { state, emptyFilters } from "@modules/state.js";
import { show } from "@modules/screens.js";
import { DEVELOPER_STORAGE_KEY } from "@utils/constants.js";
import { byId } from "@utils/dom.js";
import { formatPrice } from "@utils/format.js";
import { showLogin, signIn, signInFromLogin } from "@components/user/login-view.js";
import { syncSidebar } from "@components/sidebar/filters-sidebar.js";
import { changeFilters, clearCompare, compareRequest, loadProducts } from "@components/shop/product-list.js";
import { openProduct } from "@components/shop/product-dialog.js";
import { addToCart, checkout, removeFromCart } from "@components/cart/cart-view.js";
import { openReturn, startReturn } from "@components/orders/orders-view.js";
import { buildSuggestions, openSession, resetChat, runTurn, setChatMinimized, showPane } from "@components/chat/chat-window.js";

document.addEventListener("click", async (event) => {
    const target = event.target;
    const shopper = target.closest("[data-shopper]");
    if (shopper) return signInFromLogin(shopper.dataset.shopper);
    if (!target.closest("#profile")) byId("profile").open = false;

    const tab = target.closest("#top [data-screen]");
    if (tab) return show(tab.dataset.screen);

    const open = target.closest("[data-open]");
    if (open) return openProduct(Number(open.dataset.open));
    if (target.closest("#product-close") || target.id === "product-dialog") return byId("product-dialog").close();

    const add = target.closest("[data-add]");
    if (add) {
        byId("product-dialog").close();
        return addToCart(Number(add.dataset.add));
    }

    if (target.closest("[data-clear-compare]")) return clearCompare();
    if (target.closest("[data-run-compare]")) {
        const request = compareRequest();
        if (!request) return;
        await show("assistant");
        return runTurn(request, "compare_products");
    }

    const removeLine = target.closest("[data-remove-line]");
    if (removeLine) return removeFromCart(Number(removeLine.dataset.removeLine));
    if (target.closest("#checkout")) return checkout();

    const returnButton = target.closest("[data-return]");
    if (returnButton) return openReturn(Number(returnButton.dataset.return));
    if (target.closest("#return-cancel")) return byId("return-dialog").close();
    if (target.closest("a[href='#']")) return event.preventDefault();

    const suggestion = target.closest("[data-suggest]");
    if (suggestion) return runTurn(suggestion.dataset.text);
    if (target.closest("[data-go-assistant]")) {
        const question = byId("search-text").value.trim();
        await show("assistant");
        return runTurn(question);
    }

    const go = target.closest("[data-go]");
    if (go) return show(go.dataset.go);
    if (target.closest("#chat-toggle")) return setChatMinimized(!byId("main").classList.contains("chat-minimized"));

    const session = target.closest("[data-session]");
    if (session) return openSession(session.dataset.session);

    const chatTab = target.closest("#chat-tabs button");
    if (chatTab) return showPane(chatTab.dataset.pane);
    if (target.closest("#new-chat") && !state.chatBusy) return resetChat();
    if (target.closest("#sign-out")) return showLogin();

    if (target.closest("#filter-reset")) {
        state.filters = { ...emptyFilters(), text: state.filters.text };
        syncSidebar();
        return loadProducts();
    }
    if (target.closest("#load-more")) {
        state.filters.page += 1;
        return loadProducts({ more: true });
    }

    const chip = target.closest("[data-remove-chip]");
    if (chip) {
        const [key, value] = chip.dataset.removeChip.split("|");
        return changeFilters((filters) => {
            if (key === "price") filters.maximumPrice = null;
            else if (key === "stock") filters.inStockOnly = false;
            else filters.selected[key] = filters.selected[key].filter((entry) => entry !== value);
        });
    }
});

document.addEventListener("input", (event) => {
    if (event.target.id === "filter-price") byId("price-label").value = formatPrice(Number(event.target.value));
});

document.addEventListener("change", (event) => {
    const target = event.target;
    if (target.dataset.filterGroup) {
        return changeFilters((filters) => {
            const values = filters.selected[target.dataset.filterGroup];
            filters.selected[target.dataset.filterGroup] = target.checked ? [...values, target.value] : values.filter((entry) => entry !== target.value);
        });
    }
    if (target.id === "filter-price") return changeFilters((filters) => (filters.maximumPrice = Number(target.value)));
    if (target.id === "in-stock") return changeFilters((filters) => (filters.inStockOnly = target.checked));
    if (target.id === "sort") return changeFilters((filters) => (filters.sort = target.value));
});

document.addEventListener("submit", (event) => {
    event.preventDefault();
    const form = event.target.id;
    if (form === "search-form") return changeFilters((filters) => (filters.text = byId("search-text").value.trim()));
    if (form === "login-form") return signInFromLogin(byId("login-name").value);
    if (form === "return-form") return startReturn();
    if (form === "composer") {
        const text = byId("composer-input").value.trim();
        byId("composer-input").value = "";
        return runTurn(text);
    }
});

byId("dev-toggle").addEventListener("change", (event) => {
    document.body.classList.toggle("dev", event.target.checked);
    localStorage.setItem(DEVELOPER_STORAGE_KEY, event.target.checked ? "1" : "0");
});

// Start: the developer switch as the shopper left it, the chips under the chat, and then the shop or the login page
const developer = localStorage.getItem(DEVELOPER_STORAGE_KEY) === "1";
byId("dev-toggle").checked = developer;
document.body.classList.toggle("dev", developer);

buildSuggestions();
const userInAddress = new URLSearchParams(location.search).get("user");
if (userInAddress && userInAddress.trim()) signIn(userInAddress).catch(showLogin);
else showLogin();
