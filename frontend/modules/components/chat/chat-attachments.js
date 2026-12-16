import { state } from "@modules/state.js";
import { clone, setPrice } from "@utils/dom.js";
import { formatPrice } from "@utils/format.js";
import { fetchCart } from "@services/cart-service.js";
import { renderCartCount } from "@components/cart/cart-view.js";
import { showCanvas } from "@components/canvas/canvas.js";

/** A small product, with a button to add it to the cart. Shown in the chat on a narrow screen. */
function miniItem(product) {
    const item = clone("mini-template");
    const photo = item.querySelector(".mini-photo");
    photo.src = product.image_url;
    item.querySelector(".mini-brand").textContent = product.brand;
    item.querySelector(".mini-name").textContent = product.name;
    setPrice(item.querySelector(".mini-price"), product.price);
    const button = item.querySelector("button");
    button.dataset.add = product.product_id;
    button.setAttribute("aria-label", `Add ${product.brand} ${product.name} to cart`);
    return item;
}

/** What the assistant found, as a card in the chat. The page shows the full results beside the chat. */
export function attachmentCard(found) {
    const card = clone("attach-template");
    const cards = card.querySelector(".attach-cards");

    const addText = (title, body) => {
        const heading = document.createElement("h3");
        heading.className = "attach-title";
        heading.textContent = title;
        const line = document.createElement("p");
        line.className = "attach-body";
        line.textContent = body;
        cards.before(heading, line);
    };
    const addButton = (label, screen) => {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = label;
        button.dataset.go = screen;
        card.append(button);
    };

    if (found.type === "products") {
        const products = found.data.products;
        const search = [];
        if (found.data.query) search.push(`“${found.data.query}”`);
        if (found.data.max_price) search.push(`under ${formatPrice(found.data.max_price)}`);
        addText(`${products.length} product${products.length === 1 ? "" : "s"} found`, search.join(" · "));
        cards.replaceChildren(...products.map(miniItem));
    } else if (found.type === "comparison") {
        const recommended = found.data.products.find((product) => product.product_id === found.data.recommended_product_id);
        addText(`Compared ${found.data.products.length} products`, `Recommended: ${recommended.name}`);
    } else if (found.type === "orders") {
        for (const order of found.data.orders) {
            addText(`Order #${order.order_id} · ${order.status}`, order.items.map((line) => line.name).join(", "));
        }
        addButton("View orders", "orders");
    } else if (found.type === "order") {
        addText(found.data.title, `Order #${found.data.order.order_id} · ${formatPrice(found.data.order.total)}`);
        addButton("View orders", "orders");
    } else {
        addText("Your cart", `${found.data.item_count} item${found.data.item_count === 1 ? "" : "s"} · ${formatPrice(found.data.total)}`);
        addButton("View cart", "cart");
    }

    if (!cards.children.length) cards.remove();
    return card;
}

/** Apply what the assistant found to the page: the cart count, or the results beside the chat. */
export async function applyAttachment(found) {
    if (found.type === "cart") {
        state.cart = found.data;
        renderCartCount();
    } else if (found.type === "order") {
        // An order empties the cart, and a return does not change it, so ask the server
        state.cart = await fetchCart();
        renderCartCount();
    } else {
        state.canvas = found;
        showCanvas();
    }
}
