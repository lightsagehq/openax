I created the app in `/workspace/shop` (Next.js 16, App Router, TypeScript, Tailwind). `npm run build` passes. In a production server (`npm start`), `/` and `/products/1` both returned 200 and the catalog showed live products. I haven't tested the cart UI or the checkout form in a browser.

Run it with:
```bash
cd /workspace/shop && npm run dev
```

**What's in it**
- **Catalog (`/`):** product grid with search, a category filter and pagination, rendered on the server.
- **Product page (`/products/[id]`):** images, discounted price, stock and an "Add to cart" button. Unknown ids show a not-found message.
- **Cart (`/cart`):** change quantities, remove items and see the subtotal. The cart lives in React context and is saved to `localStorage`, so it survives a reload.
- **Checkout (`/checkout`):** a form (name, email, address) handled by a server action in `app/checkout/actions.ts`. The action validates the input and ignores prices sent from the browser. It refetches each product, checks stock, recomputes the total, then creates the cart through the commerce API. The confirmation page shows the order number.
- **API client (`lib/api.ts`):** the only file that talks to the backend. It caches responses for 5 minutes.

**Decisions I made that you may want to change**
- **The backend is DummyJSON, a free fake commerce API.** You didn't name one, so I picked it. It needs no keys, but `POST /carts/add` is simulated and nothing is saved, so there is no real order or payment. For a real store, change `COMMERCE_API_URL` and the mapping in `lib/api.ts`. Replace the `placeOrder` action with your backend's order call, for example Stripe Checkout, Shopify or Medusa.
- **I turned off `cacheComponents`.** The create-next-app default enables it, and it forces Suspense or `"use cache"` around every data fetch. I removed it, and `partialPrefetching`, to keep the code simple. Say if you'd rather keep it.
- **No user accounts.** The order always uses `userId: 1`.

Sources:
- https://nextjs.org/docs/app/getting-started/installation
- https://dummyjson.com/docs/products
- https://dummyjson.com/docs/carts