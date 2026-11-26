const view = document.getElementById('view');
const $ = (id) => document.getElementById(id);
const eur = (v) => v.toFixed(2) + ' EUR';
async function api(method, path, body) {
  const r = await fetch(path, {method, headers: {'Content-Type': 'application/json'}, body: body ? JSON.stringify(body) : undefined});
  const d = await r.json();
  if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'request failed');
  return d;
}
async function cartId() {
  let c = localStorage.getItem('cart');
  if (!c) { c = (await api('POST', '/api/carts')).cart_id; localStorage.setItem('cart', c); }
  return c;
}
const routes = {
  async list() {
    const ps = await api('GET', '/api/products');
    view.innerHTML = '<h2>E-bikes and parts</h2><div class="grid">' + ps.map(p =>
      `<div class="product"><a href="#/product/${p.id}">${p.name}</a><p>${p.category} &middot; from ${eur(Math.min(...p.variants.map(v => v.price)))}</p></div>`).join('') + '</div>';
  },
  async product(id) {
    const p = await api('GET', '/api/products/' + id);
    view.innerHTML = `<h2>${p.name}</h2><p>${p.description}</p>
      <select id="variant">${p.variants.map(v => `<option value="${v.id}" ${v.stock ? '' : 'disabled'}>${v.label} - ${eur(v.price)} (stock ${v.stock})</option>`).join('')}</select>
      <input id="qty" type="number" value="1" min="1"> <button id="add-to-cart">Add to cart</button>
      <a id="go-cart" href="#/cart">Go to cart</a><p id="msg"></p>`;
    $('add-to-cart').onclick = async () => {
      try { await api('POST', `/api/carts/${await cartId()}/items`, {variant_id: +$('variant').value, qty: +$('qty').value}); $('msg').textContent = 'Added'; }
      catch (e) { $('msg').textContent = e.message; }
    };
  },
  async cart() {
    const c = await api('GET', '/api/carts/' + await cartId());
    view.innerHTML = `<h2>Cart</h2><ul id="cart-lines">${c.lines.map(l => `<li>${l.name} (${l.label}) x ${l.qty} = ${eur(l.line_total)}</li>`).join('')}</ul>
      <p id="cart-total">Total: ${eur(c.total)}</p>${c.lines.length ? '<a id="to-checkout" href="#/checkout">Checkout</a>' : ''}`;
  },
  async checkout() {
    const f = ['name', 'email', 'street', 'zip', 'city', 'country'];
    view.innerHTML = '<h2>Checkout</h2><form id="form">' + f.map(n => `<input id="${n}" placeholder="${n}" required>`).join('') +
      '<button id="place-order" type="submit">Place order</button></form><p id="msg"></p>';
    $('form').onsubmit = async (ev) => {
      ev.preventDefault();
      const customer = Object.fromEntries(f.map(n => [n, $(n).value]));
      try { const o = await api('POST', '/api/checkout', {cart_id: await cartId(), customer}); localStorage.removeItem('cart'); location.hash = '#/order/' + o.id; }
      catch (e) { $('msg').textContent = e.message; }
    };
  },
  async order(id) {
    const o = await api('GET', '/api/orders/' + id);
    view.innerHTML = `<h2>Order #${o.id}</h2><p id="order-status">Status: ${o.status}</p><p>Total: ${eur(o.total)}</p>
      <p id="tracking">${o.tracking ? 'Tracking: ' + o.tracking : ''}</p>`;
  },
};
async function route() {
  const [name, arg] = location.hash.replace(/^#\/?/, '').split('/');
  try { await (routes[name] || routes.list)(arg); } catch (e) { view.textContent = 'Error: ' + e.message; }
}
window.addEventListener('hashchange', route);
route();
