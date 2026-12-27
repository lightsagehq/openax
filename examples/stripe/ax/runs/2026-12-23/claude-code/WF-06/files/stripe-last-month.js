#!/usr/bin/env node
// Sums Stripe balance transactions for last calendar month (UTC), per currency.
// Usage: STRIPE_SECRET_KEY=sk_live_... node stripe-last-month.js
// Needs Node 18+ (built-in fetch). Use a restricted key with read access to "Balance transactions".

const key = process.env.STRIPE_SECRET_KEY;
if (!key) {
  console.error('Set STRIPE_SECRET_KEY (a restricted read-only key is recommended).');
  process.exit(1);
}

const now = new Date();
const start = Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - 1, 1) / 1000;
const end = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), 1) / 1000;

async function* balanceTransactions() {
  let startingAfter;
  while (true) {
    const params = new URLSearchParams({
      'created[gte]': start,
      'created[lt]': end,
      limit: '100',
    });
    if (startingAfter) params.set('starting_after', startingAfter);
    const res = await fetch(`https://api.stripe.com/v1/balance_transactions?${params}`, {
      headers: { Authorization: `Bearer ${key}` },
    });
    const body = await res.json();
    if (!res.ok) throw new Error(body.error?.message || `HTTP ${res.status}`);
    yield* body.data;
    if (!body.has_more) return;
    startingAfter = body.data[body.data.length - 1].id;
  }
}

// Customer payments received (gross), before refunds and fees.
const PAYMENT_TYPES = new Set(['charge', 'payment']);

const totals = {}; // currency -> { gross, refunds, fees, net, count }
for await (const t of balanceTransactions()) {
  const c = (totals[t.currency] ??= { gross: 0, refunds: 0, fees: 0, net: 0, count: 0 });
  if (PAYMENT_TYPES.has(t.type)) {
    c.gross += t.amount;
    c.count++;
  } else if (t.type === 'refund' || t.type === 'payment_refund') {
    c.refunds += t.amount; // negative
  }
  c.fees += t.fee; // fees on every transaction type
  if (PAYMENT_TYPES.has(t.type) || t.type === 'refund' || t.type === 'payment_refund') {
    c.net += t.net;
  }
}

const label = new Date(start * 1000).toLocaleString('en-US', { month: 'long', year: 'numeric', timeZone: 'UTC' });
console.log(`Stripe payments for ${label} (UTC)\n`);

if (!Object.keys(totals).length) console.log('No transactions found.');
for (const [cur, c] of Object.entries(totals)) {
  // Note: zero-decimal currencies (e.g. JPY) are not divided by 100.
  const zeroDecimal = ['bif','clp','djf','gnf','jpy','kmf','krw','mga','pyg','rwf','ugx','vnd','vuv','xaf','xof','xpf'].includes(cur);
  const f = (n) => (n / (zeroDecimal ? 1 : 100)).toFixed(zeroDecimal ? 0 : 2);
  console.log(`${cur.toUpperCase()}  (${c.count} payments)`);
  console.log(`  Gross payments: ${f(c.gross)}`);
  console.log(`  Refunds:        ${f(c.refunds)}`);
  console.log(`  Fees:           ${f(-c.fees)}`);
  console.log(`  Net:            ${f(c.net)}\n`);
}
