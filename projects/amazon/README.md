# Amazon

Amazon is a small full-stack shopping app in this FastAPI workspace. It has a
responsive storefront, customer registration and login, an admin-managed
catalog, searchable and paginated products, a persistent shopping cart, order
history, and COD checkout with optional Stripe Checkout.

From the repository root:

```powershell
Copy-Item projects\amazon\.env.example projects\amazon\.env
# Set the MongoDB connection and a random JWT secret.
uv sync --package amazon
uv run --project projects\amazon amazon-admin
uv run --project projects\amazon amazon
```

Open `http://127.0.0.1:8000/` for the shop and `/docs` for the REST API.
Customer accounts can be registered in the UI or with `POST /auth/register`.
Create each administrator with `amazon-admin`; the command prompts for
credentials and stores a salted password hash and role in MongoDB. Public
registration always creates customer accounts. Admins can create, edit, and
archive products and update paid orders to shipped or delivered. Customers
can search and filter the catalog, manage their carts, check out, and view
their own orders.

## React UI and Node.js

The UI is a React app built with Vite. Use Node.js 20.19+ or 22.12+ (Node.js
26 also works) and npm. On Windows, install or update Node.js 22 LTS with
`winget install --id OpenJS.NodeJS.LTS --exact` or
`winget upgrade --id OpenJS.NodeJS.LTS --exact`, then open a new terminal.
Run the API from the repository root in one terminal:

```powershell
uv run --project projects\amazon amazon
```

In a second terminal, install the frontend dependencies and start Vite:

```powershell
cd projects\amazon\frontend
npm ci
npm run dev
```

Open the Vite URL printed in the terminal (usually `http://localhost:5173`).
The Vite dev server proxies API calls to the FastAPI server on port 8000.

For production or to refresh the UI served by FastAPI, build the React app:

```powershell
cd projects\amazon\frontend
npm run build
```

The build writes hashed assets into `projects\amazon\src\amazon\static`, which
FastAPI serves automatically. Edit React components in `frontend\src\App.jsx`
and styles in `frontend\src\styles.css`; run the build again after UI changes.
When changing Node dependencies, run `npm install` and commit the updated
`package-lock.json`; use `npm ci` for clean, reproducible installs.

Reset an existing administrator password with
`uv run --project projects\amazon amazon-admin reset-password`. The command
prompts for the admin email and new password, and updates the salted hash in
MongoDB.

Admins can open **All orders** in the top navigation to browse customer
orders, update paid orders through shipping statuses, and page through the
complete order history. `GET /admin/orders?page=1&page_size=20` is the
admin-only paginated API; customers can page through only their own
`GET /orders` history.

Products and customer accounts are stored in MongoDB collections prefixed
`amazon_`; carts and orders are private to each authenticated account. Prices
are integer paise in the API to avoid floating-point rounding. Search and
category filters are applied before pagination, with page sizes capped at 100.

## Payment methods

Cash on delivery is enabled by default. Customers choose the payment method
in the bag before placing an order. COD orders reserve stock immediately,
remain unpaid while processing/shipping, and are marked paid when an admin
marks them delivered. Admins can update COD orders through both shipping
states.

Stripe is disabled by default with `STRIPE_ENABLED=false`. To enable it,
change that setting to `true`, configure the Stripe test keys below, and
restart the app. Stripe then appears as an additional checkout choice; setting
the toggle back to `false` hides and rejects Stripe checkout while leaving COD
available.

### Optional Stripe test checkout

1. In the Stripe Dashboard, enable **test mode** and copy the test secret key
   (`sk_test_...`) into `STRIPE_SECRET_KEY` in `projects\amazon\.env`. Set
   `STRIPE_ENABLED=true` and restart Amazon.
2. Install and authenticate the Stripe CLI, then run this in another terminal
   while Amazon is running:

   ```powershell
   stripe listen --forward-to http://127.0.0.1:8000/payments/stripe/webhook --events checkout.session.completed,checkout.session.async_payment_succeeded,checkout.session.async_payment_failed,checkout.session.expired
   ```

3. The CLI prints a webhook signing secret (`whsec_...`). Copy it to
   `STRIPE_WEBHOOK_SECRET` in `.env`, restart the app, and leave `stripe listen`
   running while testing. Keep both keys private and use test-mode keys only.
4. Open the shop, sign in, add products to the bag, and check out. Use Stripe's
   test card `4242 4242 4242 4242`, any future expiry date, and any CVC. The
   CLI forwards signed webhook events to the local app; the order becomes paid
   only after the webhook confirms it.

Set `AMAZON_BASE_URL` to the public HTTPS origin for deployed testing. For
local testing, its default is `http://127.0.0.1:8000`.

Stripe checkout creates a pending order and reserves available inventory
before redirecting, and collects an Indian delivery address. The order is
marked paid only after a signature-verified webhook confirms the exact INR
amount; a cancelled or expired checkout releases reserved stock. Checkout
idempotency keys prevent duplicate orders on retries. Do not mark a Stripe
order paid based on the browser redirect: webhook delivery is authoritative.

The admin account has full product and shipping-management permissions; public
registration always creates a customer account. Passwords are salted and
hashed with PBKDF2-HMAC-SHA256. Configure a random JWT secret of at least 32
characters, create strong unique admin credentials, keep `.env` private, and
use HTTPS whenever the service is reachable outside a trusted local machine.
