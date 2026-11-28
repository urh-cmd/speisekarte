/* Shared order API for Gastkarte, Theke und Kasse. */
(function (global) {
  const STORAGE_KEY = "schmid-orders-v1";

  function apiBase() {
    if (global.SCHMID_ORDER_API) return global.SCHMID_ORDER_API.replace(/\/$/, "");
    if (location.port === "8753" || /^(localhost|127\.|192\.168\.|10\.)/.test(location.hostname)) {
      return `${location.origin}/api`;
    }
    return "";
  }

  function localAll() {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    } catch (_) {
      return [];
    }
  }

  function localSave(list) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(list));
  }

  async function create(order) {
    const base = apiBase();
    const payload = {
      ...order,
      id: order.id || `o${Date.now()}`,
      status: order.status || "neu",
      created: order.created || new Date().toISOString(),
    };
    if (base) {
      const res = await fetch(`${base}/orders`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error("Theke nicht erreichbar");
      return res.json();
    }
    const list = localAll();
    list.unshift(payload);
    localSave(list.slice(0, 200));
    return payload;
  }

  async function list() {
    const base = apiBase();
    if (base) {
      const res = await fetch(`${base}/orders`, { cache: "no-store" });
      if (!res.ok) throw new Error("Theke nicht erreichbar");
      return res.json();
    }
    return localAll();
  }

  async function setStatus(id, status) {
    const base = apiBase();
    if (base) {
      const res = await fetch(`${base}/orders/${encodeURIComponent(id)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status }),
      });
      if (!res.ok) throw new Error("Status nicht gesetzt");
      return res.json();
    }
    const list = localAll().map((order) => (order.id === id ? { ...order, status } : order));
    localSave(list);
    return list.find((order) => order.id === id);
  }

  global.SchmidOrders = { apiBase, create, list, setStatus };
})(window);
