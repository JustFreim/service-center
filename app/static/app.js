"use strict";

/* ---------- helpers ---------- */
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const rub = (n) => new Intl.NumberFormat("ru-RU", { minimumFractionDigits: 0, maximumFractionDigits: 2 }).format(n) + " ₽";
const dt = (s) => new Date(/Z$/.test(s) ? s : s + "Z").toLocaleString("ru-RU", { dateStyle: "short", timeStyle: "short" });
const debounce = (fn, ms) => {
  let t;
  return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
};
const STATUS = { new: "Новая", diagnostics: "Диагностика", in_progress: "В ремонте", ready: "Готова к выдаче", closed: "Закрыта" };
const chip = (s) => `<span class="chip st-${esc(s)}">${esc(STATUS[s] || s)}</span>`;

const readJson = (key) => { try { return JSON.parse(localStorage.getItem(key)); } catch { return null; } };
const state = { token: localStorage.getItem("sc_token"), user: readJson("sc_user"), meta: null };
const listState = { page: 1, size: 20, q: "", status: "", min: "", max: "" };
let navId = 0;
const view = () => $("#view");

/* ---------- api ---------- */
class ApiError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}
function formatDetail(data, status) {
  const d = data && data.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d)) {
    return d.map((e) => `${(e.loc || []).slice(1).join(".") || "поле"}: ${e.msg}`).join("; ");
  }
  return `Сервер вернул ошибку ${status}`;
}
async function api(path, { method = "GET", body } = {}) {
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  let res;
  try {
    res = await fetch("/api" + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new ApiError(0, "Нет связи с сервером. Проверьте подключение и повторите попытку");
  }
  if (res.status === 204) return null;
  let data = null;
  try { data = await res.json(); } catch { /* пустое тело */ }
  if (!res.ok) {
    if (res.status === 401 && state.token) {
      logout(false);
      toast("Сессия истекла. Войдите снова", true);
    }
    throw new ApiError(res.status, formatDetail(data, res.status));
  }
  return data;
}

function toast(message, bad = false) {
  const el = document.createElement("div");
  el.className = "toast" + (bad ? " bad" : "");
  el.textContent = message;
  $("#toasts").append(el);
  setTimeout(() => el.remove(), 6000);
}
function setSession(data) {
  state.token = data.access_token;
  state.user = data.user;
  localStorage.setItem("sc_token", state.token);
  localStorage.setItem("sc_user", JSON.stringify(state.user));
}
function logout(redirect = true) {
  state.token = null;
  state.user = null;
  localStorage.removeItem("sc_token");
  localStorage.removeItem("sc_user");
  if (redirect) location.hash = "#/login";
}
const loadErrorBlock = (msg) =>
  `<div class="panel errors" style="margin:0"><b>Не удалось загрузить данные</b><div>${esc(msg)}</div>
   <p><button class="btn ghost" data-retry>Повторить</button></p></div>`;

/* ---------- shell ---------- */
function renderRail() {
  const rail = $("#rail");
  if (!state.token) { rail.hidden = true; return; }
  rail.hidden = false;
  const path = location.hash || "#/orders";
  const link = (href, text, match) =>
    `<a class="nav ${match ? "active" : ""}" href="${href}">${text}</a>`;
  rail.innerHTML = `
    <div class="brand">
      <svg width="26" height="26" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="6" fill="#1d5fc4"/><path d="M9 22l7-12 7 12z" fill="none" stroke="#fff" stroke-width="2.5" stroke-linejoin="round"/></svg>
      Сервисный центр
    </div>
    ${link("#/orders", "Заявки", /^#\/orders(\/\d+)?$/.test(path))}
    ${link("#/orders/new", "Новая заявка", path === "#/orders/new")}
    ${link("#/report", "Отчёт за период", path === "#/report")}
    <div class="who">
      <b>${esc(state.user?.full_name)}</b>
      <span>${state.user?.role === "admin" ? "Администратор" : "Пользователь"}</span>
      <button class="btn quiet" id="logout">Выйти</button>
    </div>`;
  $("#logout").onclick = () => logout();
}

async function route() {
  const nav = ++navId;
  const parts = (location.hash.replace(/^#/, "") || "/orders").split("/").filter(Boolean);
  if (!state.token && parts[0] !== "login") { location.hash = "#/login"; return; }
  if (state.token && parts[0] === "login") { location.hash = "#/orders"; return; }
  if (!state.meta) {
    try { state.meta = await (await fetch("/api/meta")).json(); }
    catch { toast("Не удалось получить настройки системы", true); return; }
  }
  renderRail();
  window.scrollTo(0, 0);
  const retry = () => route();
  try {
    if (parts[0] === "login") return viewLogin();
    if (parts[0] === "orders") {
      if (!parts[1]) return await viewList(nav);
      if (parts[1] === "new") return await viewForm(nav, null);
      if (parts[2] === "edit") return await viewForm(nav, Number(parts[1]));
      return await viewCard(nav, Number(parts[1]));
    }
    if (parts[0] === "report") return await viewReport(nav);
    view().innerHTML = `<div class="empty"><b>Страница не найдена</b><a href="#/orders">К списку заявок</a></div>`;
  } catch (e) {
    if (nav !== navId) return;
    view().innerHTML = loadErrorBlock(e.message);
    $("[data-retry]", view()).onclick = retry;
  }
}

/* ---------- login ---------- */
function viewLogin() {
  let mode = "login";
  const draw = () => {
    view().innerHTML = `
      <div class="login-wrap"><section class="panel login">
        <h1>Сервисный центр</h1>
        <div class="hint">Заявки на ремонт и обслуживание оборудования</div>
        <div class="tabs" role="tablist">
          <button role="tab" data-mode="login" aria-selected="${mode === "login"}">Вход</button>
          <button role="tab" data-mode="register" aria-selected="${mode === "register"}">Регистрация</button>
        </div>
        <div id="formErr"></div>
        <form id="authForm" class="stack" novalidate>
          ${mode === "register" ? `<label class="f">Имя и фамилия<input type="text" name="full_name" autocomplete="name" required></label>` : ""}
          <label class="f">Электронная почта<input type="email" name="email" autocomplete="username" required></label>
          <label class="f">Пароль<input type="password" name="password" autocomplete="${mode === "login" ? "current-password" : "new-password"}" required></label>
          <button class="btn" type="submit">${mode === "login" ? "Войти" : "Создать аккаунт"}</button>
        </form>
        ${mode === "login" ? `<div class="demo">Администратор: admin@service.local, пароль Admin123!<br>Пользователь: user@service.local, пароль User123!</div>` : ""}
      </section></div>`;
    $$("[data-mode]").forEach((b) => (b.onclick = () => { mode = b.dataset.mode; draw(); }));
    $("#authForm").onsubmit = async (ev) => {
      ev.preventDefault();
      const f = Object.fromEntries(new FormData(ev.target));
      const errs = [];
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(f.email || "")) errs.push("Введите корректный адрес почты");
      if (!f.password) errs.push("Введите пароль");
      if (mode === "register") {
        if ((f.full_name || "").trim().length < 2) errs.push("Укажите имя, минимум 2 символа");
        if ((f.password || "").length < 6) errs.push("Пароль должен быть не короче 6 символов");
      }
      if (errs.length) { $("#formErr").innerHTML = errorList(errs); return; }
      const btn = $("button[type=submit]", ev.target);
      btn.disabled = true;
      try {
        const data = await api(mode === "login" ? "/auth/login" : "/auth/register", { method: "POST", body: f });
        setSession(data);
        location.hash = "#/orders";
      } catch (e) {
        $("#formErr").innerHTML = errorList([e.message]);
        btn.disabled = false;
      }
    };
  };
  draw();
}
const errorList = (list) =>
  `<div class="errors" role="alert">${list.length > 1 ? "Исправьте ошибки:<ul>" + list.map((e) => `<li>${esc(e)}</li>`).join("") + "</ul>" : esc(list[0])}</div>`;

/* ---------- list ---------- */
function pageWindow(page, pages) {
  const set = new Set([1, pages, page, page - 1, page + 1, page - 2, page + 2].filter((n) => n >= 1 && n <= pages));
  const out = [];
  let prev = 0;
  [...set].sort((a, b) => a - b).forEach((n) => { if (n - prev > 1) out.push("…"); out.push(n); prev = n; });
  return out;
}

async function viewList(nav) {
  const m = state.meta;
  view().innerHTML = `
    <div class="head"><div><h1>Заявки</h1><div class="sub">${state.user.role === "admin" ? "Все заявки сервисного центра" : "Ваши заявки"}</div></div>
      <a class="btn" href="#/orders/new">Новая заявка</a></div>
    <form id="filters" class="panel filters" novalidate>
      <label class="f grow">Номер заявки<input type="text" name="q" value="${esc(listState.q)}" placeholder="SC-000123"></label>
      <label class="f">Статус<select name="status"><option value="">Все</option>
        ${Object.entries(STATUS).map(([k, v]) => `<option value="${k}" ${listState.status === k ? "selected" : ""}>${v}</option>`).join("")}</select></label>
      <label class="f money">Сумма от<input type="number" name="min" min="0" step="any" value="${esc(listState.min)}"></label>
      <label class="f money">Сумма до<input type="number" name="max" min="0" step="any" value="${esc(listState.max)}"></label>
      <button class="btn" type="submit">Применить</button>
      <button class="btn ghost" type="button" id="reset">Сбросить</button>
      <button class="btn ghost preset" type="button" id="preset">Диапазон ${rub(m.filter_min)} – ${rub(m.filter_max)}</button>
    </form>
    <div id="filterErr"></div>
    <div id="listBody"></div>`;

  const form = $("#filters");
  const readFilters = () => {
    const f = Object.fromEntries(new FormData(form));
    Object.assign(listState, { q: f.q.trim(), status: f.status, min: f.min, max: f.max, page: 1 });
  };
  form.onsubmit = (ev) => {
    ev.preventDefault();
    readFilters();
    if (listState.min !== "" && listState.max !== "" && Number(listState.min) > Number(listState.max)) {
      $("#filterErr").innerHTML = errorList(["Нижняя граница суммы больше верхней"]);
      return;
    }
    $("#filterErr").innerHTML = "";
    load();
  };
  $("#reset").onclick = () => { Object.assign(listState, { q: "", status: "", min: "", max: "", page: 1 }); viewList(nav); };
  $("#preset").onclick = () => {
    form.elements.min.value = m.filter_min;
    form.elements.max.value = m.filter_max;
    form.requestSubmit();
  };

  async function load() {
    const body = $("#listBody");
    body.innerHTML = `<div class="loading">Загрузка заявок…</div>`;
    const p = new URLSearchParams({ page: listState.page, size: listState.size });
    ["q", "status"].forEach((k) => listState[k] && p.set(k, listState[k]));
    if (listState.min !== "") p.set("min_total", listState.min);
    if (listState.max !== "") p.set("max_total", listState.max);
    try {
      const data = await api("/orders?" + p);
      if (nav !== navId) return;
      if (data.total && listState.page > data.pages) { listState.page = data.pages; return load(); }
      body.innerHTML = tableHtml(data);
      $$("tr.row", body).forEach((tr) => (tr.onclick = (e) => { if (!e.target.closest("a")) location.hash = `#/orders/${tr.dataset.id}`; }));
      $$("button.p", body).forEach((b) => (b.onclick = () => { listState.page = Number(b.dataset.page); load(); }));
      const size = $("#size", body);
      if (size) size.onchange = () => { listState.size = Number(size.value); listState.page = 1; load(); };
    } catch (e) {
      if (nav !== navId) return;
      body.innerHTML = loadErrorBlock(e.message);
      $("[data-retry]", body).onclick = load;
    }
  }
  await load();
}

function tableHtml(data) {
  if (!data.items.length) {
    return `<div class="table-wrap"><div class="empty"><b>Заявок по этим условиям нет</b>Измените фильтр или создайте новую заявку</div></div>`;
  }
  const from = (data.page - 1) * data.size + 1;
  const to = from + data.items.length - 1;
  return `
    <div class="table-wrap"><table>
      <thead><tr><th>Номер</th><th>Клиент</th><th>Оборудование</th><th>Мастер</th><th>Статус</th><th class="r">Сумма</th><th class="r">К оплате</th><th>Создана</th></tr></thead>
      <tbody>${data.items.map((o) => `
        <tr class="row" data-id="${o.id}">
          <td><a href="#/orders/${o.id}">${esc(o.number)}</a></td>
          <td>${esc(o.client_name)}</td><td>${esc(o.device_title)}</td>
          <td>${o.technician_name ? esc(o.technician_name) : '<span class="hint">не назначен</span>'}</td>
          <td>${chip(o.status)}</td>
          <td class="r num">${rub(o.total)}</td>
          <td class="r num">${rub(o.final_total)}${o.discount_percent > 0 ? `<span class="off">−${Number(o.discount_percent)}%</span>` : ""}</td>
          <td class="num">${dt(o.created_at)}</td></tr>`).join("")}
      </tbody></table></div>
    <div class="pager">
      <div>Показано ${from}–${to} из ${data.total.toLocaleString("ru-RU")}
        <label>· на странице <select id="size">${[10, 20, 50, 100].map((n) => `<option ${n === data.size ? "selected" : ""}>${n}</option>`).join("")}</select></label></div>
      <div class="pages">
        <button class="p" data-page="${data.page - 1}" ${data.page <= 1 ? "disabled" : ""} aria-label="Назад">‹</button>
        ${pageWindow(data.page, data.pages).map((n) => n === "…" ? "<span>…</span>" : `<button class="p" data-page="${n}" ${n === data.page ? 'aria-current="page"' : ""}>${n}</button>`).join("")}
        <button class="p" data-page="${data.page + 1}" ${data.page >= data.pages ? "disabled" : ""} aria-label="Вперёд">›</button>
      </div></div>`;
}

/* ---------- card ---------- */
function totalsBlock(o) {
  return `<div class="totals">
    <div><span>Сумма</span><span class="num">${rub(o.total)}</span></div>
    <div><span>Скидка ${Number(o.discount_percent)}%</span><span class="num">−${rub(o.discount_amount)}</span></div>
    <div class="final"><span>К оплате</span><span class="num">${rub(o.final_total)}</span></div></div>`;
}

async function viewCard(nav, id) {
  view().innerHTML = `<div class="loading">Загрузка заявки…</div>`;
  const o = await api(`/orders/${id}`);
  if (nav !== navId) return;
  const admin = state.user.role === "admin";
  view().innerHTML = `
    <a class="crumb" href="#/orders">‹ К списку заявок</a>
    <div class="head"><div><h1>Заявка ${esc(o.number)} ${chip(o.status)}</h1>
        <div class="sub">Создана ${dt(o.created_at)}, обновлена ${dt(o.updated_at)}</div></div>
      <div class="actions">
        ${o.can_edit ? `<a class="btn" href="#/orders/${o.id}/edit">Редактировать</a>` : ""}
        ${o.can_delete ? `<button class="btn danger" id="del">Удалить</button>` : ""}</div></div>
    <div id="cardErr"></div>
    <section class="panel"><dl class="meta">
      <div><dt>Клиент</dt><dd>${esc(o.client.full_name)}<br><span class="hint">${esc(o.client.phone)}</span></dd></div>
      <div><dt>Оборудование</dt><dd>${esc(o.device.title)}<br><span class="hint">Серийный номер: ${esc(o.device.serial_number || "не указан")}</span></dd></div>
      <div><dt>Мастер</dt><dd>${o.technician_name ? esc(o.technician_name) : "Не назначен"}</dd></div>
      <div><dt>Создал</dt><dd>${esc(o.owner_name)}</dd></div></dl>
      <h2 style="margin-top:18px">Неисправность</h2><p style="margin:0;white-space:pre-wrap">${esc(o.description)}</p></section>
    ${admin ? `<section class="panel"><h2>Статус заявки</h2><div class="actions">
        <select id="statusSel">${Object.entries(STATUS).map(([k, v]) => `<option value="${k}" ${k === o.status ? "selected" : ""}>${v}</option>`).join("")}</select>
        <button class="btn ghost" id="setStatus">Сменить статус</button></div></section>` : ""}
    <section class="panel"><h2>Работы и услуги</h2>
      <div class="table-wrap"><table><thead><tr><th>Услуга</th><th class="r">Цена</th><th class="r">Кол-во</th><th class="r">Итого</th></tr></thead>
        <tbody>${o.items.map((i) => `<tr><td>${esc(i.service_name)}</td><td class="r num">${rub(i.unit_price)}</td><td class="r num">${i.quantity}</td><td class="r num">${rub(i.line_total)}</td></tr>`).join("")}</tbody></table></div>
      ${totalsBlock(o)}</section>`;
  const fail = (e) => { $("#cardErr").innerHTML = errorList([e.message]); };
  if ($("#del")) $("#del").onclick = async () => {
    if (!confirm(`Удалить заявку ${o.number}? Это действие нельзя отменить`)) return;
    try { await api(`/orders/${id}`, { method: "DELETE" }); toast("Заявка удалена"); location.hash = "#/orders"; } catch (e) { fail(e); }
  };
  if ($("#setStatus")) $("#setStatus").onclick = async () => {
    try { await api(`/orders/${id}/status`, { method: "PATCH", body: { status: $("#statusSel").value } }); toast("Статус изменён"); route(); } catch (e) { fail(e); }
  };
}

/* ---------- form ---------- */
async function viewForm(nav, id) {
  view().innerHTML = `<div class="loading">Загрузка формы…</div>`;
  const admin = state.user.role === "admin";
  const [services, technicians, order] = await Promise.all([
    api("/services"),
    admin ? api("/technicians") : Promise.resolve([]),
    id ? api(`/orders/${id}`) : Promise.resolve(null),
  ]);
  if (nav !== navId) return;
  if (order && !order.can_edit) {
    toast("Эту заявку уже нельзя редактировать", true);
    location.hash = `#/orders/${id}`;
    return;
  }
  const form = {
    clientId: order?.client.id ?? null, deviceId: order?.device.id ?? null, technicianId: order?.technician_id ?? null,
    description: order?.description ?? "", newClient: false,
    items: order ? order.items.map((i) => ({ service_id: i.service_id, quantity: i.quantity })) : [{ service_id: services.find((s) => s.is_active)?.id, quantity: 1 }],
  };
  const svcOptions = (sel) => services.map((s) =>
    `<option value="${s.id}" ${s.id === sel ? "selected" : ""} ${s.is_active ? "" : "disabled"}>${esc(s.name)}, ${rub(s.price)}${s.is_active ? "" : " (отключена)"}</option>`).join("");

  view().innerHTML = `
    <a class="crumb" href="#/orders">‹ К списку заявок</a>
    <div class="head"><h1>${order ? `Редактирование ${esc(order.number)}` : "Новая заявка"}</h1></div>
    <div id="formErr"></div>
    <form id="orderForm" class="stack" novalidate>
      <section class="panel stack"><h2>Клиент и оборудование</h2>
        <label class="check"><input type="checkbox" id="newClient"> Клиента ещё нет в базе</label>
        <div id="existing" class="stack">
          <div class="grid2">
            <label class="f">Найти клиента по ФИО<input type="text" id="clientSearch" placeholder="Начните вводить фамилию"></label>
            <label class="f">Клиент<select id="clientSel"></select></label></div>
          <label class="f">Оборудование клиента<select id="deviceSel"></select></label></div>
        <div id="fresh" class="stack" hidden>
          <div class="grid2">
            <label class="f">ФИО клиента<input type="text" id="ncName"></label>
            <label class="f">Телефон<input type="text" id="ncPhone" placeholder="+7 900 000-00-00"></label></div>
          <div class="grid2">
            <label class="f">Тип оборудования<input type="text" id="ndKind" placeholder="Компрессор"></label>
            <label class="f">Марка<input type="text" id="ndBrand"></label></div>
          <label class="f">Модель<input type="text" id="ndModel"></label></div>
        ${admin ? `<label class="f">Мастер<select id="techSel"><option value="">Не назначен</option>
          ${technicians.map((t) => `<option value="${t.id}" ${t.id === form.technicianId ? "selected" : ""}>${esc(t.full_name)}, ${esc(t.specialization)}</option>`).join("")}</select></label>` : ""}
      </section>
      <section class="panel"><h2>Неисправность</h2>
        <textarea id="desc" maxlength="2000" placeholder="Что случилось с оборудованием">${esc(form.description)}</textarea></section>
      <section class="panel"><h2>Услуги</h2><div id="items"></div>
        <button class="btn ghost" type="button" id="addItem">Добавить услугу</button>
        <div id="calc" aria-live="polite"></div></section>
      <div class="actions"><button class="btn" type="submit" id="save">${order ? "Сохранить изменения" : "Создать заявку"}</button>
        <a class="btn ghost" href="#/${order ? "orders/" + id : "orders"}">Отмена</a></div>
    </form>`;

  /* client picker */
  const clientSel = $("#clientSel"), deviceSel = $("#deviceSel");
  const fillDevices = async () => {
    if (!form.clientId) { deviceSel.innerHTML = `<option value="">Сначала выберите клиента</option>`; form.deviceId = null; return; }
    const list = await api(`/devices?client_id=${form.clientId}`);
    if (nav !== navId) return;
    if (!list.some((d) => d.id === form.deviceId)) form.deviceId = list[0]?.id ?? null;
    deviceSel.innerHTML = list.length
      ? list.map((d) => `<option value="${d.id}" ${d.id === form.deviceId ? "selected" : ""}>${esc(d.title)}</option>`).join("")
      : `<option value="">У клиента нет оборудования, отметьте «Клиента ещё нет в базе»</option>`;
  };
  const fillClients = async (q) => {
    try {
      const data = await api(`/clients?size=15&q=${encodeURIComponent(q)}`);
      if (nav !== navId) return;
      const list = data.items.slice();
      if (order && !list.some((c) => c.id === order.client.id) && !q) list.unshift(order.client);
      if (form.clientId && !list.some((c) => c.id === form.clientId)) list.unshift({ id: form.clientId, full_name: clientSel.selectedOptions[0]?.textContent || "Выбранный клиент", phone: "" });
      if (!form.clientId && list.length) form.clientId = list[0].id;
      clientSel.innerHTML = list.length
        ? list.map((c) => `<option value="${c.id}" ${c.id === form.clientId ? "selected" : ""}>${esc(c.full_name)}${c.phone ? ", " + esc(c.phone) : ""}</option>`).join("")
        : `<option value="">Ничего не найдено</option>`;
      if (!list.length) form.clientId = null;
      await fillDevices();
    } catch (e) { toast(e.message, true); }
  };
  clientSel.onchange = () => { form.clientId = Number(clientSel.value) || null; fillDevices(); };
  deviceSel.onchange = () => { form.deviceId = Number(deviceSel.value) || null; };
  $("#clientSearch").oninput = debounce((e) => { form.clientId = null; fillClients(e.target.value.trim()); }, 300);
  $("#newClient").onchange = (e) => {
    form.newClient = e.target.checked;
    $("#existing").hidden = form.newClient;
    $("#fresh").hidden = !form.newClient;
  };
  if (admin) $("#techSel").onchange = (e) => { form.technicianId = Number(e.target.value) || null; };
  $("#desc").oninput = (e) => { form.description = e.target.value; };

  /* items */
  const calc = debounce(async () => {
    const box = $("#calc");
    const valid = form.items.every((i) => i.service_id && i.quantity >= 1 && i.quantity <= 100);
    if (!valid) { box.innerHTML = `<p class="hint">Укажите услугу и количество от 1 до 100, чтобы увидеть итог</p>`; return; }
    try {
      const r = await api("/orders/calculate", { method: "POST", body: { items: form.items } });
      if (nav !== navId) return;
      box.innerHTML = totalsBlock({ total: r.total, discount_percent: r.discount_percent, discount_amount: r.discount_amount, final_total: r.final_total }) +
        `<p class="hint" style="text-align:right">Скидка ${state.meta.discount_percent}% действует при сумме больше ${rub(state.meta.discount_threshold)}${r.discount_applied ? ", она применена" : ""}</p>`;
    } catch (e) { box.innerHTML = `<p class="hint">${esc(e.message)}</p>`; }
  }, 250);
  const drawItems = () => {
    $("#items").innerHTML = form.items.map((it, i) => `
      <div class="item-row">
        <select data-i="${i}" data-f="service_id" aria-label="Услуга">${svcOptions(it.service_id)}</select>
        <input type="number" data-i="${i}" data-f="quantity" min="1" max="100" value="${it.quantity}" aria-label="Количество">
        <button type="button" class="btn danger" data-rm="${i}" ${form.items.length === 1 ? "disabled" : ""}>Убрать</button></div>`).join("");
    $$("[data-f]", $("#items")).forEach((el) => (el.oninput = () => {
      form.items[Number(el.dataset.i)][el.dataset.f] = Number(el.value);
      calc();
    }));
    $$("[data-rm]", $("#items")).forEach((b) => (b.onclick = () => { form.items.splice(Number(b.dataset.rm), 1); drawItems(); calc(); }));
  };
  $("#addItem").onclick = () => {
    form.items.push({ service_id: services.find((s) => s.is_active)?.id, quantity: 1 });
    drawItems(); calc();
  };
  drawItems();
  calc();
  await fillClients("");

  /* submit */
  $("#orderForm").onsubmit = async (ev) => {
    ev.preventDefault();
    const errs = [];
    const v = (sel) => $(sel).value.trim();
    if (form.newClient) {
      if (v("#ncName").length < 2) errs.push("Укажите ФИО клиента");
      if (v("#ncPhone").length < 5) errs.push("Укажите телефон клиента");
      if (v("#ndKind").length < 2 || !v("#ndBrand") || !v("#ndModel")) errs.push("Заполните тип, марку и модель оборудования");
    } else {
      if (!form.clientId) errs.push("Выберите клиента");
      if (!form.deviceId) errs.push("Выберите оборудование клиента");
    }
    if (form.description.trim().length < 3) errs.push("Опишите неисправность, минимум 3 символа");
    if (!form.items.every((i) => i.service_id && i.quantity >= 1 && i.quantity <= 100)) errs.push("В каждой строке выберите услугу и количество от 1 до 100");
    if (errs.length) { $("#formErr").innerHTML = errorList(errs); window.scrollTo(0, 0); return; }
    $("#formErr").innerHTML = "";
    const btn = $("#save");
    btn.disabled = true;
    try {
      let clientId = form.clientId, deviceId = form.deviceId;
      if (form.newClient) {
        const c = await api("/clients", { method: "POST", body: { full_name: v("#ncName"), phone: v("#ncPhone") } });
        const d = await api("/devices", { method: "POST", body: { client_id: c.id, kind: v("#ndKind"), brand: v("#ndBrand"), model: v("#ndModel") } });
        clientId = c.id; deviceId = d.id;
      }
      const payload = { client_id: clientId, device_id: deviceId, technician_id: admin ? form.technicianId : (order?.technician_id ?? null), description: form.description.trim(), items: form.items };
      const saved = await api(order ? `/orders/${id}` : "/orders", { method: order ? "PUT" : "POST", body: payload });
      toast(order ? "Изменения сохранены" : `Заявка ${saved.number} создана`);
      location.hash = `#/orders/${saved.id}`;
    } catch (e) {
      $("#formErr").innerHTML = errorList([e.message]);
      window.scrollTo(0, 0);
      btn.disabled = false;
    }
  };
}

/* ---------- report ---------- */
async function viewReport(nav) {
  const days = state.meta.report_days;
  view().innerHTML = `
    <div class="head"><div><h1>Отчёт за период</h1><div class="sub">${state.user.role === "admin" ? "По всем заявкам" : "По вашим заявкам"}</div></div></div>
    <form id="repForm" class="panel filters" novalidate>
      <label class="f money">Период, дней<input type="number" name="days" min="1" max="36500" value="${days}"></label>
      <button class="btn" type="submit">Построить отчёт</button>
      <button class="btn ghost" type="button" id="repReset">Период ${days} дней</button></form>
    <div id="repErr"></div><div id="repBody"></div>`;
  const load = async () => {
    const d = Number($("#repForm").elements.days.value);
    if (!Number.isInteger(d) || d < 1 || d > 36500) { $("#repErr").innerHTML = errorList(["Период должен быть целым числом от 1 до 36500 дней"]); return; }
    $("#repErr").innerHTML = "";
    const body = $("#repBody");
    body.innerHTML = `<div class="loading">Считаем…</div>`;
    try {
      const r = await api(`/reports/period?days=${d}`);
      if (nav !== navId) return;
      body.innerHTML = reportHtml(r);
    } catch (e) {
      if (nav !== navId) return;
      body.innerHTML = loadErrorBlock(e.message);
      $("[data-retry]", body).onclick = load;
    }
  };
  $("#repForm").onsubmit = (ev) => { ev.preventDefault(); load(); };
  $("#repReset").onclick = () => { $("#repForm").elements.days.value = days; load(); };
  await load();
}

function reportHtml(r) {
  if (!r.orders) return `<div class="table-wrap"><div class="empty"><b>За этот период заявок нет</b>Увеличьте период и постройте отчёт снова</div></div>`;
  const bars = (rows, label, nameOf, count = "Заявок") => {
    const max = Math.max(...rows.map((x) => x.revenue), 1);
    return `<div class="table-wrap"><table><thead><tr><th>${label}</th><th class="r">${count}</th><th class="r">Выручка</th><th></th></tr></thead><tbody>
      ${rows.map((x) => `<tr><td>${nameOf(x)}</td><td class="r num">${x.orders ?? x.quantity}</td><td class="r num">${rub(x.revenue)}</td>
        <td style="width:28%"><div class="bar"><i style="width:${Math.round((x.revenue / max) * 100)}%"></i></div></td></tr>`).join("")}</tbody></table></div>`;
  };
  return `
    <p class="hint">С ${dt(r.since)} по ${dt(r.until)}</p>
    <div class="kpis">
      <div><small>Заявок</small><strong>${r.orders.toLocaleString("ru-RU")}</strong></div>
      <div><small>Сумма до скидок</small><strong>${rub(r.total)}</strong></div>
      <div><small>Скидки</small><strong>${rub(r.discount_amount)}</strong></div>
      <div><small>Выручка</small><strong>${rub(r.final_total)}</strong></div>
      <div><small>Средний чек</small><strong>${rub(r.average_check)}</strong></div>
      <div><small>Заявок со скидкой</small><strong>${r.discounted_orders.toLocaleString("ru-RU")}</strong></div></div>
    <h2>По статусам</h2>${bars(r.by_status, "Статус", (x) => chip(x.status))}
    <h2 style="margin-top:22px">По мастерам</h2>${bars(r.by_technician, "Мастер", (x) => esc(x.technician))}
    <h2 style="margin-top:22px">Самые прибыльные услуги</h2>${bars(r.top_services.map((s) => ({ ...s, orders: s.quantity })), "Услуга", (x) => esc(x.service), "Кол-во")}`;
}

window.addEventListener("hashchange", route);
route();
