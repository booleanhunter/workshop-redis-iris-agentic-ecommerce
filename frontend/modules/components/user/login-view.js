import { state, emptyFilters } from "@modules/state.js";
import { show } from "@modules/screens.js";
import { byId } from "@utils/dom.js";
import { fetchFilterOptions } from "@services/product-service.js";
import { fetchCart } from "@services/cart-service.js";
import { buildSidebar } from "@components/sidebar/filters-sidebar.js";
import { resetChat } from "@components/chat/chat-window.js";

/** Sign out: back to the login page, with nothing of the last shopper left on the page. */
export function showLogin() {
    state.user = null;
    state.canvas = null;
    state.compareProducts = [];
    byId("messages").replaceChildren();
    history.replaceState(null, "", location.pathname);
    byId("top").hidden = true;
    byId("sidebar").hidden = true;
    byId("screen").hidden = true;
    byId("login").hidden = false;
    byId("main").className = "mode-login";
}

/** Sign in as this name, and open the shop. The shopper is whoever the address says: ?user=ashwin */
export async function signIn(name) {
    const userId = name.trim().toLowerCase();
    state.user = { user_id: userId, name: userId.charAt(0).toUpperCase() + userId.slice(1) };
    history.replaceState(null, "", `?user=${encodeURIComponent(userId)}`);

    // The header is the same on every screen, so it shows at once, before the page's data has arrived
    byId("persona-name").textContent = state.user.name;
    byId("top").hidden = false;

    state.filterOptions ??= await fetchFilterOptions();
    state.filters = emptyFilters();
    state.compareProducts = [];
    resetChat();
    state.cart = await fetchCart();

    byId("login").hidden = true;
    byId("sidebar").hidden = false;
    byId("screen").hidden = false;
    buildSidebar();
    await show("shop");
}

/** Sign in from the login page, and show what went wrong there if it fails. */
export async function signInFromLogin(name) {
    if (!name.trim()) return;
    try {
        byId("login-error").textContent = "";
        await signIn(name);
    } catch (error) {
        byId("login-error").textContent = error.message;
    }
}
