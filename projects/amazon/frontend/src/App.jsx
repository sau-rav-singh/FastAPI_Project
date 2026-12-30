import {useCallback, useEffect, useRef, useState} from "react";

const PAGE_SIZE = 12;
const ORDER_PAGE_SIZE = 20;
const EMPTY_ADDRESS = {
  name: "",
  line1: "",
  line2: "",
  city: "",
  state: "",
  postal_code: "",
  country: "IN"
};

function money(paise) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2
  }).format(paise / 100);
}

function readSession(key) {
  try {
    return sessionStorage.getItem(key);
  } catch {
    return null;
  }
}

function Message({message, error = false}) {
  return (
    <p className={`message${error ? " error" : ""}`} role={error ? "alert" : "status"}>
      {message}
    </p>
  );
}

function Pagination({page, totalPages, total, onPageChange, noun}) {
  return (
    <div className="pagination">
      <button
        className="quiet"
        type="button"
        disabled={page <= 1}
        onClick={() => onPageChange(page - 1)}
      >
        ← Previous
      </button>
      <span className="muted">
        Page {totalPages ? page : 1} of {Math.max(totalPages, 1)} · {total} {noun}
      </span>
      <button
        className="quiet"
        type="button"
        disabled={!totalPages || page >= totalPages}
        onClick={() => onPageChange(page + 1)}
      >
        Next →
      </button>
    </div>
  );
}

function App() {
  const [token, setToken] = useState(() => readSession("amazon-token"));
  const [role, setRole] = useState(() => readSession("amazon-role"));
  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [category, setCategory] = useState("");
  const [searchText, setSearchText] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(0);
  const [productTotal, setProductTotal] = useState(0);
  const [cart, setCart] = useState({items: [], total: 0});
  const [modal, setModal] = useState("");
  const [authMode, setAuthMode] = useState("login");
  const [authError, setAuthError] = useState("");
  const [message, setMessage] = useState("");
  const [messageIsError, setMessageIsError] = useState(false);
  const [theme, setTheme] = useState(
    () => localStorage.getItem("amazon-theme") || "dark"
  );
  const [orders, setOrders] = useState([]);
  const [ordersVisible, setOrdersVisible] = useState(false);
  const [ordersPage, setOrdersPage] = useState(1);
  const [ordersTotalPages, setOrdersTotalPages] = useState(0);
  const [ordersTotal, setOrdersTotal] = useState(0);
  const [paymentMethods, setPaymentMethods] = useState(["cod"]);
  const [paymentMethod, setPaymentMethod] = useState("cod");
  const [shippingAddress, setShippingAddress] = useState(EMPTY_ADDRESS);
  const [productForm, setProductForm] = useState({
    name: "",
    category: "",
    description: "",
    price: "",
    stock: "",
    image_url: ""
  });
  const [editingProductId, setEditingProductId] = useState(null);
  const addressForm = useRef(null);
  const checkoutKey = useRef(readSession("amazon-checkout-key"));

  const request = useCallback(async (path, options = {}) => {
    const headers = new Headers(options.headers || {});
    if (token) headers.set("Authorization", `Bearer ${token}`);
    if (options.body) headers.set("Content-Type", "application/json");
    const response = await fetch(path, {...options, headers});

    if (response.status === 401 && token) {
      sessionStorage.removeItem("amazon-token");
      sessionStorage.removeItem("amazon-role");
      setToken(null);
      setRole(null);
      setCart({items: [], total: 0});
      throw new Error("Your session expired. Sign in again.");
    }
    if (!response.ok) {
      let detail = "Request failed.";
      try {
        const body = await response.json();
        detail = typeof body.detail === "string" ? body.detail : detail;
      } catch {
        // Keep a useful message when a response has no JSON body.
      }
      throw new Error(detail);
    }
    return response.status === 204 ? null : response.json();
  }, [token]);

  const showMessage = useCallback((text, isError = false) => {
    setMessage(text);
    setMessageIsError(isError);
  }, []);

  const loadProducts = useCallback(async () => {
    const params = new URLSearchParams({
      page: String(page),
      page_size: String(PAGE_SIZE)
    });
    if (search) params.set("search", search);
    if (category) params.set("category", category);
    try {
      const result = await request(`/products?${params}`);
      setProducts(result.items);
      setProductTotal(result.total);
      setTotalPages(result.total_pages);
    } catch (error) {
      showMessage(error.message, true);
    }
  }, [category, page, request, search, showMessage]);

  const loadCart = useCallback(async () => {
    const result = await request("/cart");
    setCart(result);
  }, [request]);

  const loadOrders = useCallback(async (requestedPage = ordersPage) => {
    const path = role === "admin" ? "/admin/orders" : "/orders";
    const params = new URLSearchParams({
      page: String(requestedPage),
      page_size: String(ORDER_PAGE_SIZE)
    });
    try {
      const result = await request(`${path}?${params}`);
      setOrders(result.items);
      setOrdersPage(result.page);
      setOrdersTotalPages(result.total_pages);
      setOrdersTotal(result.total);
      setOrdersVisible(true);
      document.getElementById("orders-panel")?.scrollIntoView({
        behavior: "smooth",
        block: "start"
      });
    } catch (error) {
      showMessage(error.message, true);
    }
  }, [ordersPage, request, role, showMessage]);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("amazon-theme", theme);
  }, [theme]);

  useEffect(() => {
    loadProducts();
  }, [loadProducts]);

  useEffect(() => {
    request("/categories")
      .then(setCategories)
      .catch((error) => showMessage(error.message, true));
  }, [request, showMessage]);

  useEffect(() => {
    if (token) {
      loadCart().catch((error) => showMessage(error.message, true));
    }
  }, [loadCart, showMessage, token]);

  useEffect(() => {
    function closeOnEscape(event) {
      if (event.key === "Escape") setModal("");
    }
    document.addEventListener("keydown", closeOnEscape);
    return () => document.removeEventListener("keydown", closeOnEscape);
  }, []);

  function signOut() {
    sessionStorage.removeItem("amazon-token");
    sessionStorage.removeItem("amazon-role");
    setToken(null);
    setRole(null);
    setCart({items: [], total: 0});
    setOrders([]);
    setOrdersVisible(false);
    showMessage("You have signed out.");
  }

  async function addToCart(product) {
    if (!token) {
      setAuthMode("login");
      setModal("auth");
      return;
    }
    try {
      const current = await request("/cart");
      const existing = current.items.find((item) => item.product.id === product.id);
      const updated = await request("/cart/items", {
        method: "PUT",
        body: JSON.stringify({
          product_id: product.id,
          quantity: (existing?.quantity || 0) + 1
        })
      });
      setCart(updated);
      showMessage(`${product.name} added to your bag.`);
    } catch (error) {
      showMessage(error.message, true);
    }
  }

  async function updateQuantity(item, quantity) {
    try {
      const updated = quantity < 1
        ? await request(`/cart/items/${item.product.id}`, {method: "DELETE"})
        : await request("/cart/items", {
          method: "PUT",
          body: JSON.stringify({product_id: item.product.id, quantity})
        });
      setCart(updated);
    } catch (error) {
      showMessage(error.message, true);
    }
  }

  async function openCart() {
    setModal("cart");
    try {
      const [currentCart, options] = await Promise.all([
        request("/cart"),
        request("/checkout/options")
      ]);
      setCart(currentCart);
      setPaymentMethods(options.methods);
      setPaymentMethod((current) =>
        options.methods.includes(current) ? current : "cod"
      );
    } catch (error) {
      setModal("");
      showMessage(error.message, true);
    }
  }

  async function submitAuth(event) {
    event.preventDefault();
    setAuthError("");
    const form = event.currentTarget;
    const formData = new FormData(form);
    const endpoint = authMode === "register" ? "register" : "login";
    const button = form.querySelector('button[type="submit"]');
    button.disabled = true;
    try {
      const result = await request(`/auth/${endpoint}`, {
        method: "POST",
        body: JSON.stringify({
          email: formData.get("email").trim(),
          password: formData.get("password")
        })
      });
      sessionStorage.setItem("amazon-token", result.access_token);
      sessionStorage.setItem("amazon-role", result.role);
      setToken(result.access_token);
      setRole(result.role);
      setModal("");
      showMessage(authMode === "register" ? "Your account is ready." : "Welcome back.");
    } catch (error) {
      setAuthError(error.message);
    } finally {
      button.disabled = false;
    }
  }

  async function submitCheckout(event) {
    event.preventDefault();
    if (paymentMethod === "cod" && !addressForm.current.reportValidity()) return;
    const button = event.currentTarget.querySelector('button[type="submit"]');
    button.disabled = true;
    if (!checkoutKey.current) {
      checkoutKey.current = crypto.randomUUID();
      sessionStorage.setItem("amazon-checkout-key", checkoutKey.current);
    }
    try {
      const result = await request(`/checkout?payment_method=${paymentMethod}`, {
        method: "POST",
        headers: {"Idempotency-Key": checkoutKey.current},
        body: JSON.stringify({
          shipping_address: paymentMethod === "cod" ? shippingAddress : null
        })
      });
      if (result.checkout_url) {
        window.location.assign(result.checkout_url);
        return;
      }
      checkoutKey.current = null;
      sessionStorage.removeItem("amazon-checkout-key");
      setCart({items: [], total: 0});
      setModal("");
      showMessage("Order placed. Pay in cash when it is delivered.");
      await loadOrders(1);
    } catch (error) {
      showMessage(error.message, true);
    } finally {
      button.disabled = false;
    }
  }

  function changePaymentMethod(method) {
    setPaymentMethod(method);
    checkoutKey.current = null;
    sessionStorage.removeItem("amazon-checkout-key");
  }

  function editProduct(product) {
    setEditingProductId(product.id);
    setProductForm({
      name: product.name,
      category: product.category,
      description: product.description,
      price: (product.price / 100).toFixed(2),
      stock: String(product.stock),
      image_url: product.image_url
    });
    document.getElementById("admin-panel")?.scrollIntoView({
      behavior: "smooth",
      block: "center"
    });
  }

  function resetProductForm() {
    setEditingProductId(null);
    setProductForm({
      name: "",
      category: "",
      description: "",
      price: "",
      stock: "",
      image_url: ""
    });
  }

  async function saveProduct(event) {
    event.preventDefault();
    const payload = {
      ...productForm,
      price: Math.round(Number(productForm.price) * 100),
      stock: Number(productForm.stock),
      active: true
    };
    try {
      await request(
        editingProductId ? `/products/${editingProductId}` : "/products",
        {
          method: editingProductId ? "PUT" : "POST",
          body: JSON.stringify(payload)
        }
      );
      showMessage(editingProductId ? "Product updated." : "Product added.");
      resetProductForm();
      setPage(1);
      request("/categories").then(setCategories);
    } catch (error) {
      showMessage(error.message, true);
    }
  }

  async function archiveProduct(product) {
    if (!window.confirm(`Remove "${product.name}" from the catalog?`)) return;
    try {
      await request(`/products/${product.id}`, {method: "DELETE"});
      showMessage("Product removed.");
      loadProducts();
      request("/categories").then(setCategories);
    } catch (error) {
      showMessage(error.message, true);
    }
  }

  async function updateOrderStatus(order, nextStatus) {
    try {
      await request(`/admin/orders/${order.id}`, {
        method: "PATCH",
        body: JSON.stringify({status: nextStatus})
      });
      await loadOrders();
    } catch (error) {
      showMessage(error.message, true);
    }
  }

  function renderOrder(order) {
    const nextStatus = order.status === "processing"
      ? "shipped"
      : order.status === "shipped"
        ? "delivered"
        : null;
    const destination = order.shipping_address;
    const addressLine = destination
      ? [
        destination.name,
        destination.line1,
        destination.line2,
        destination.city,
        destination.state,
        destination.postal_code,
        destination.country
      ].filter(Boolean).join(", ")
      : null;
    return (
      <article className="order-card" key={order.id}>
        <div className="order-heading">
          <strong>Order {order.id.slice(-8).toUpperCase()}</strong>
          <span className={`order-status ${order.payment_status}`}>
            {order.payment_method.toUpperCase()} · {
              order.payment_status === "paid"
                ? order.status
                : order.payment_status.replace("_", " ")
            }
          </span>
        </div>
        <p>{order.items.map((item) => `${item.quantity} × ${item.name}`).join(" · ")}</p>
        <strong>{money(order.total)}</strong>
        {addressLine && <p>{addressLine}</p>}
        {order.status === "pending_payment" && order.checkout_url && (
          <a className="button primary" href={order.checkout_url}>Continue checkout</a>
        )}
        {role === "admin" && nextStatus && (
          (order.payment_status === "paid" || order.payment_method === "cod")
          && (
            <button
              className="button primary"
              type="button"
              onClick={() => updateOrderStatus(order, nextStatus)}
            >
              Mark {nextStatus}
            </button>
          )
        )}
      </article>
    );
  }

  const signedIn = Boolean(token && role);
  const cartCount = cart.items.reduce((count, item) => count + item.quantity, 0);
  const darkMode = theme === "dark";

  return (
    <>
      <header className="topbar">
        <a className="brand" href="/">amazon<span>.shop</span></a>
        <nav className="top-actions" aria-label="Main navigation">
          <button
            className="quiet theme-toggle"
            type="button"
            aria-pressed={darkMode}
            onClick={() => setTheme(darkMode ? "light" : "dark")}
          >
            {darkMode ? "Light mode" : "Dark mode"}
          </button>
          <a href="#catalog">Shop</a>
          {signedIn && (
            <button className="quiet" type="button" onClick={() => loadOrders(1)}>
              {role === "admin" ? "All orders" : "My orders"}
            </button>
          )}
          {signedIn && (
            <button className="cart-button" type="button" onClick={openCart}>
              Bag <span>{cartCount}</span>
            </button>
          )}
          <button
            className="quiet"
            type="button"
            onClick={() => {
              if (signedIn) signOut();
              else {
                setAuthMode("login");
                setModal("auth");
              }
            }}
          >
            {signedIn ? "Sign out" : "Sign in"}
          </button>
        </nav>
      </header>

      <main>
        <section className="hero">
          <div>
            <p className="eyebrow">WELCOME TO AMAZON</p>
            <h1>Everything you need.<br /><span>All in one place.</span></h1>
            <p className="hero-copy">
              Discover products, find great value, and get the things you need delivered.
            </p>
            <a className="button primary" href="#catalog">
              Explore the collection <span aria-hidden="true">↗</span>
            </a>
          </div>
          <div className="hero-art" aria-hidden="true">
            <div className="sun" /><div className="arch" /><div className="vase" />
            <div className="leaf leaf-one" /><div className="leaf leaf-two" />
            <span>AMAZON<br />SHOPPING</span>
          </div>
        </section>

        <section id="catalog" className="catalog">
          <div className="section-heading">
            <div><p className="eyebrow">AMAZON STORE</p><h2>Shop our selection.</h2></div>
            <form
              className="search"
              onSubmit={(event) => {
                event.preventDefault();
                setPage(1);
                setSearch(searchText.trim());
              }}
            >
              <label className="sr-only" htmlFor="search-input">Search products</label>
              <input
                id="search-input"
                type="search"
                maxLength={100}
                placeholder="Search the shop"
                value={searchText}
                onChange={(event) => setSearchText(event.target.value)}
              />
              <button type="submit" aria-label="Search">⌕</button>
            </form>
          </div>
          <div className="catalog-tools">
            <div className="categories" aria-label="Filter by category">
              {["All", ...categories].map((value) => (
                <button
                  className={`category-chip${(value === "All" && !category) || value === category ? " selected" : ""}`}
                  type="button"
                  key={value}
                  onClick={() => {
                    setCategory(value === "All" ? "" : value);
                    setPage(1);
                  }}
                >
                  {value}
                </button>
              ))}
            </div>
            <span className="muted">{productTotal} item{productTotal === 1 ? "" : "s"}</span>
          </div>
          {message && <Message message={message} error={messageIsError} />}
          <div className="product-grid">
            {products.length === 0 && (
              <p className="empty-state">No products found. Try a different search.</p>
            )}
            {products.map((product) => (
              <article className="product-card" key={product.id}>
                <div className="product-image">
                  {product.image_url
                    ? <img src={product.image_url} alt={product.name} loading="lazy" />
                    : <span>{product.name.slice(0, 1).toUpperCase()}</span>}
                </div>
                <div className="product-details">
                  <p className="product-category">{product.category}</p>
                  <h3>{product.name}</h3>
                  <p className="product-description">
                    {product.description || "A considered addition to your everyday."}
                  </p>
                  <div className="product-footer">
                    <strong>{money(product.price)}</strong>
                    <button
                      className="add-button"
                      type="button"
                      disabled={product.stock === 0}
                      onClick={() => addToCart(product)}
                    >
                      {product.stock === 0 ? "Sold out" : "Add to bag +"}
                    </button>
                  </div>
                  {role === "admin" && (
                    <div className="product-admin-actions">
                      <button className="quiet" type="button" onClick={() => editProduct(product)}>
                        Edit
                      </button>
                      <button className="quiet" type="button" onClick={() => archiveProduct(product)}>
                        Remove
                      </button>
                    </div>
                  )}
                </div>
              </article>
            ))}
          </div>
          <Pagination
            page={page}
            totalPages={totalPages}
            total={productTotal}
            noun="items"
            onPageChange={setPage}
          />
        </section>

        {role === "admin" && (
          <section id="admin-panel" className="admin-panel">
            <div className="section-heading">
              <div>
                <p className="eyebrow">STORE MANAGEMENT</p>
                <h2>{editingProductId ? "Edit product" : "Add a product"}</h2>
              </div>
            </div>
            <form className="product-form" onSubmit={saveProduct}>
              <label>Name<input required maxLength={160} value={productForm.name} onChange={(e) => setProductForm({...productForm, name: e.target.value})} /></label>
              <label>Category<input required maxLength={80} value={productForm.category} onChange={(e) => setProductForm({...productForm, category: e.target.value})} /></label>
              <label>Price (₹)<input type="number" min="0.50" step="0.01" required value={productForm.price} onChange={(e) => setProductForm({...productForm, price: e.target.value})} /></label>
              <label>Stock<input type="number" min="0" step="1" required value={productForm.stock} onChange={(e) => setProductForm({...productForm, stock: e.target.value})} /></label>
              <label>Image URL<input type="url" maxLength={1000} value={productForm.image_url} onChange={(e) => setProductForm({...productForm, image_url: e.target.value})} placeholder="https://..." /></label>
              <label className="wide">Description<textarea maxLength={3000} rows="2" value={productForm.description} onChange={(e) => setProductForm({...productForm, description: e.target.value})} /></label>
              <div className="product-form-actions">
                <button className="button primary" type="submit">
                  {editingProductId ? "Save changes" : "Add product"}
                </button>
                {editingProductId && (
                  <button className="quiet" type="button" onClick={resetProductForm}>Cancel edit</button>
                )}
              </div>
            </form>
          </section>
        )}

        {ordersVisible && (
          <section id="orders-panel" className="orders-panel">
            <div className="section-heading">
              <div>
                <p className="eyebrow">{role === "admin" ? "STORE MANAGEMENT" : "YOUR ACCOUNT"}</p>
                <h2>{role === "admin" ? "All customer orders" : "Order history"}</h2>
              </div>
            </div>
            <div className="orders-list">
              {orders.length === 0
                ? <p className="empty-state">{role === "admin" ? "No customer orders yet." : "Your orders will show up here."}</p>
                : orders.map(renderOrder)}
            </div>
            <Pagination
              page={ordersPage}
              totalPages={ordersTotalPages}
              total={ordersTotal}
              noun={`order${ordersTotal === 1 ? "" : "s"}`}
              onPageChange={loadOrders}
            />
          </section>
        )}
      </main>

      <div
        className="modal-backdrop"
        hidden={!modal}
        onMouseDown={(event) => {
          if (event.target === event.currentTarget) setModal("");
        }}
      >
        <section
          className="modal"
          role="dialog"
          aria-modal="true"
          aria-labelledby="modal-title"
        >
          <button
            className="modal-close"
            type="button"
            aria-label="Close"
            onClick={() => setModal("")}
          >
            ×
          </button>
          {modal === "auth" && (
            <>
              <div id="auth-view">
                <p className="eyebrow">YOUR AMAZON ACCOUNT</p>
                <h2 id="modal-title">
                  {authMode === "login" ? "Welcome back." : "Make yourself at home."}
                </h2>
                <div className="auth-tabs">
                  <button
                    className={authMode === "login" ? "selected" : ""}
                    type="button"
                    onClick={() => { setAuthMode("login"); setAuthError(""); }}
                  >
                    Sign in
                  </button>
                  <button
                    className={authMode === "register" ? "selected" : ""}
                    type="button"
                    onClick={() => { setAuthMode("register"); setAuthError(""); }}
                  >
                    Create account
                  </button>
                </div>
                <form onSubmit={submitAuth}>
                  <label>Email<input name="email" type="email" autoComplete="email" required /></label>
                  <label>Password<input name="password" type="password" minLength={authMode === "register" ? 12 : 1} maxLength={128} autoComplete={authMode === "register" ? "new-password" : "current-password"} required /></label>
                  <p className="hint">Use at least 12 characters. Passwords are never stored in plain text.</p>
                  <button className="button primary full-width" type="submit">
                    {authMode === "register" ? "Create account" : "Sign in"}
                  </button>
                  {authError && <Message message={authError} error />}
                </form>
              </div>
            </>
          )}
          {modal === "cart" && (
            <div id="cart-view">
              <p className="eyebrow">YOUR BAG</p>
              <h2 id="modal-title">Shopping bag</h2>
              {cart.items.length === 0
                ? <p className="empty-state">Your bag is waiting for something good.</p>
                : cart.items.map((item) => (
                  <div className="cart-line" key={item.product.id}>
                    <div>
                      <strong>{item.product.name}</strong>
                      <span>{item.quantity} × {money(item.product.price)}</span>
                    </div>
                    <div className="quantity-actions">
                      <button type="button" aria-label={`Remove one ${item.product.name}`} onClick={() => updateQuantity(item, item.quantity - 1)}>−</button>
                      <span>{item.quantity}</span>
                      <button type="button" aria-label={`Add one ${item.product.name}`} onClick={() => updateQuantity(item, item.quantity + 1)}>+</button>
                    </div>
                  </div>
                ))}
              <div className="cart-total"><span>Total</span><strong>{money(cart.total)}</strong></div>
              <form ref={addressForm} onSubmit={submitCheckout}>
                <label htmlFor="payment-method">Payment method</label>
                <select
                  id="payment-method"
                  value={paymentMethod}
                  onChange={(event) => changePaymentMethod(event.target.value)}
                >
                  <option value="cod">Cash on delivery</option>
                  {paymentMethods.includes("stripe") && (
                    <option value="stripe">Card (Stripe)</option>
                  )}
                </select>
                <p className="hint">
                  {paymentMethod === "cod"
                    ? "Pay in cash when your order arrives."
                    : "You will be redirected to Stripe's secure checkout."}
                </p>
                {paymentMethod === "cod" && (
                  <div className="checkout-address">
                    <label>Full name<input autoComplete="name" maxLength={120} required value={shippingAddress.name} onChange={(e) => setShippingAddress({...shippingAddress, name: e.target.value})} /></label>
                    <label>Address line 1<input autoComplete="address-line1" maxLength={200} required value={shippingAddress.line1} onChange={(e) => setShippingAddress({...shippingAddress, line1: e.target.value})} /></label>
                    <label>Address line 2 <span className="optional">Optional</span><input autoComplete="address-line2" maxLength={200} value={shippingAddress.line2} onChange={(e) => setShippingAddress({...shippingAddress, line2: e.target.value})} /></label>
                    <label>City<input autoComplete="address-level2" maxLength={100} required value={shippingAddress.city} onChange={(e) => setShippingAddress({...shippingAddress, city: e.target.value})} /></label>
                    <label>State<input autoComplete="address-level1" maxLength={100} required value={shippingAddress.state} onChange={(e) => setShippingAddress({...shippingAddress, state: e.target.value})} /></label>
                    <label>PIN code<input autoComplete="postal-code" maxLength={16} required value={shippingAddress.postal_code} onChange={(e) => setShippingAddress({...shippingAddress, postal_code: e.target.value})} /></label>
                    <p className="hint address-country">Delivery currently available in India.</p>
                  </div>
                )}
                <button
                  className="button primary full-width"
                  type="submit"
                  disabled={!cart.items.length}
                >
                  {paymentMethod === "cod" ? "Place COD order" : "Continue to Stripe checkout"}
                </button>
              </form>
            </div>
          )}
        </section>
      </div>

      <footer>
        <span className="brand">amazon<span>.shop</span></span>
        <span>Cash on delivery is available at checkout.</span>
      </footer>
    </>
  );
}

export default App;
