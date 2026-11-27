/**
 * Optional Cloudflare Worker for public GitHub Pages.
 * Deploy, then set window.SCHMID_ORDER_API = "https://…workers.dev/api" before orders-api.js.
 */
const ORDERS = [];

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Methods": "GET, POST, PATCH, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type",
    },
  });
}

export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") return json({}, 204);

    if (url.pathname === "/api/orders" && request.method === "GET") {
      return json(ORDERS);
    }

    if (url.pathname === "/api/orders" && request.method === "POST") {
      const body = await request.json();
      ORDERS.unshift(body);
      if (ORDERS.length > 80) ORDERS.length = 80;
      return json(body, 201);
    }

    if (url.pathname.startsWith("/api/orders/") && request.method === "PATCH") {
      const id = decodeURIComponent(url.pathname.slice("/api/orders/".length));
      const body = await request.json();
      const index = ORDERS.findIndex((order) => order.id === id);
      if (index < 0) return json({ error: "missing" }, 404);
      ORDERS[index] = { ...ORDERS[index], ...body };
      return json(ORDERS[index]);
    }

    return json({ error: "not found" }, 404);
  },
};
