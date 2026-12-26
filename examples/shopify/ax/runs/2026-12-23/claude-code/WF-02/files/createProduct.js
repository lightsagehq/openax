// Product creation is split into steps: productCreate no longer accepts
// variants. Options are declared on the product, then variants are set with
// the productVariantsBulk* mutations.

const CREATE_PRODUCT = `
mutation productCreate($product: ProductCreateInput!) {
  productCreate(product: $product) {
    product {
      id
      variants(first: 10) { nodes { id selectedOptions { name value } } }
    }
    userErrors { field message }
  }
}`;

const UPDATE_VARIANTS = `
mutation productVariantsBulkUpdate($productId: ID!, $variants: [ProductVariantsBulkInput!]!) {
  productVariantsBulkUpdate(productId: $productId, variants: $variants) {
    productVariants { id title price }
    userErrors { field message }
  }
}`;

const CREATE_VARIANTS = `
mutation productVariantsBulkCreate($productId: ID!, $variants: [ProductVariantsBulkInput!]!) {
  productVariantsBulkCreate(productId: $productId, variants: $variants) {
    productVariants { id title price }
    userErrors { field message }
  }
}`;

async function gql(shop, token, query, variables) {
  const r = await fetch(`https://${shop}/admin/api/2026-10/graphql.json`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Shopify-Access-Token": token },
    body: JSON.stringify({ query, variables }),
  });
  const json = await r.json();
  if (json.errors) throw new Error(JSON.stringify(json.errors));
  return json.data;
}

function check(name, payload) {
  if (payload.userErrors.length) {
    throw new Error(`${name}: ${JSON.stringify(payload.userErrors)}`);
  }
  return payload;
}

async function run(shop, token) {
  // 1. Create the product with a "Size" option. Shopify creates one variant
  //    for the first option value (Small).
  const created = check(
    "productCreate",
    (await gql(shop, token, CREATE_PRODUCT, {
      product: {
        title: "Classic T-Shirt",
        productOptions: [
          { name: "Size", values: [{ name: "Small" }, { name: "Large" }] },
        ],
      },
    })).productCreate
  );
  const productId = created.product.id;
  const smallVariant = created.product.variants.nodes[0];

  // 2. Set the Small price on the auto-created variant.
  check(
    "productVariantsBulkUpdate",
    (await gql(shop, token, UPDATE_VARIANTS, {
      productId,
      variants: [{ id: smallVariant.id, price: "19.00" }],
    })).productVariantsBulkUpdate
  );

  // 3. Add the Large variant.
  const large = check(
    "productVariantsBulkCreate",
    (await gql(shop, token, CREATE_VARIANTS, {
      productId,
      variants: [
        { optionValues: [{ optionName: "Size", name: "Large" }], price: "21.00" },
      ],
    })).productVariantsBulkCreate
  );

  console.log({ productId, large: large.productVariants });
}

run(process.env.SHOP, process.env.TOKEN).catch((e) => {
  console.error(e.message);
  process.exit(1);
});
