import { clone, setPrice } from "@utils/dom.js";

/** One short line of text as a list item. */
function textItem(text) {
    const item = document.createElement("li");
    item.textContent = text;
    return item;
}

/** How many are left, in words. */
function stockText(quantity) {
    if (quantity === 0) return "Sold out";
    if (quantity <= 5) return `Only ${quantity} left`;
    return "In stock";
}

/** What the assistant worked out for the products the shopper chose: the recommendation, the criteria side by side, and the good
 * points and drawbacks of each product. */
export function comparisonView(comparison) {
    const view = clone("comparison-template");
    const products = comparison.products;
    const recommended = products.find((product) => product.product_id === comparison.recommended_product_id);

    view.querySelector("#comparison-title").textContent = `Comparing ${products.length} products`;

    view.querySelector(".winner-photo").src = recommended.image_url;
    view.querySelector(".winner-brand").textContent = recommended.brand;
    view.querySelector(".winner-name").textContent = recommended.name;
    setPrice(view.querySelector(".winner-price"), recommended.price);
    view.querySelector(".winner-stock").textContent = `★ ${recommended.rating} · ${stockText(recommended.stock_quantity)}`;
    view.querySelector(".summary").textContent = comparison.summary_for_shopper;
    view.querySelector(".reasons").replaceChildren(...comparison.reasons_to_recommend.map(textItem));

    // The same "Add to cart" button as on a product card: the page adds the product when it is pressed
    const add = view.querySelector(".winner-add");
    add.dataset.add = recommended.product_id;
    add.disabled = recommended.stock_quantity === 0;
    add.textContent = recommended.stock_quantity === 0 ? "Sold out" : "Add to cart";

    // One column for each product, with the recommended one marked
    const headings = [];
    for (const product of products) {
        const heading = clone("comparison-heading-template");
        heading.querySelector(".compare-photo").src = product.image_url;
        heading.querySelector(".compare-name").textContent = product.name;
        heading.querySelector(".compare-brand").textContent = product.brand;
        setPrice(heading.querySelector(".compare-price"), product.price);
        heading.classList.toggle("recommended", product.product_id === recommended.product_id);
        headings.push(heading);
    }
    view.querySelector("thead tr").append(...headings);

    // One row for each criterion, with one value for each product
    const rows = [];
    for (const criterion of comparison.criteria) {
        const row = clone("comparison-row-template");
        row.querySelector("th").textContent = criterion.name;
        for (const value of criterion.value_per_product) {
            const cell = document.createElement("td");
            cell.textContent = value;
            row.append(cell);
        }
        rows.push(row);
    }
    view.querySelector("tbody").replaceChildren(...rows);

    const productPoints = [];
    for (const product of products) {
        const item = clone("comparison-product-template");
        item.querySelector(".compare-name").textContent = product.name;
        item.querySelector(".pros").replaceChildren(...product.pros.map(textItem));
        item.querySelector(".cons").replaceChildren(...product.cons.map(textItem));
        productPoints.push(item);
    }
    view.querySelector(".pros-cons").replaceChildren(...productPoints);
    return view;
}
