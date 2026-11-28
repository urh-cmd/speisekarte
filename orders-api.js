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
    const patch = { status, updated: new Date().toISOString() };
    if (status === "done") patch.doneAt = patch.updated;
    if (status === "paid") patch.paidAt = patch.updated;
    if (base) {
      const res = await fetch(`${base}/orders/${encodeURIComponent(id)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(patch),
      });
      if (!res.ok) throw new Error("Status nicht gesetzt");
      return res.json();
    }
    const list = localAll().map((order) => {
      if (order.id !== id) return order;
      const next = { ...order, ...patch };
      if (status === "done" && !order.doneAt) next.doneAt = patch.updated;
      if (status === "paid" && !order.paidAt) next.paidAt = patch.updated;
      return next;
    });
    localSave(list);
    return list.find((order) => order.id === id);
  }

  function localStats(params = {}) {
    const from = params.from ? new Date(params.from + (String(params.from).includes("T") ? "" : "T00:00:00")) : null;
    const to = params.to
      ? new Date(params.to + (String(params.to).includes("T") ? "" : "T23:59:59"))
      : null;
    const selected = localAll().filter((order) => {
      const created = order.created ? new Date(order.created) : null;
      if (!created || Number.isNaN(created.getTime())) return false;
      if (from && created < from) return false;
      if (to && created > to) return false;
      return true;
    });
    const paid = selected.filter((order) => order.status === "paid");
    const revenue = paid.reduce((sum, order) => sum + (order.total || 0), 0);
    const items = new Map();
    for (const order of selected) {
      for (const line of order.lines || []) {
        const prev = items.get(line.name) || { name: line.name, qty: 0, revenue: 0 };
        prev.qty += line.qty || 0;
        if (order.status === "paid") prev.revenue += line.amount || 0;
        items.set(line.name, prev);
      }
    }
    return {
      from: params.from || null,
      to: params.to || null,
      orders: selected.length,
      paidOrders: paid.length,
      openOrders: selected.length - paid.length,
      revenue,
      orderedTotal: selected.reduce((sum, order) => sum + (order.total || 0), 0),
      avgBon: paid.length ? Math.round(revenue / paid.length) : 0,
      byHour: [],
      byDay: [],
      byTable: [],
      topItems: [...items.values()].sort((a, b) => b.qty - a.qty).slice(0, 15),
      byStatus: {},
    };
  }

  async function stats(params = {}) {
    const base = apiBase();
    if (base) {
      const query = new URLSearchParams();
      if (params.from) query.set("from", params.from);
      if (params.to) query.set("to", params.to);
      const res = await fetch(`${base}/stats?${query}`, { cache: "no-store" });
      if (!res.ok) throw new Error("Auswertung nicht erreichbar");
      return res.json();
    }
    return localStats(params);
  }

  global.SchmidOrders = { apiBase, create, list, setStatus, stats };
})(window);
