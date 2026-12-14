"use strict";
/* álbuns: vitrine pública e painel. Sem dependências; todo texto vem do servidor entra via textContent. */

const $main = document.getElementById("main");
const $nav = document.getElementById("nav");
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");
// Versão estática (GitHub Pages): sem servidor, lê os arquivos JSON gerados por `python -m app.export_static`.
const STATIC = window.ALBUNS_STATIC || null;
const asset = (path) => (STATIC ? path.replace(/^\//, "") : "/" + path.replace(/^\//, ""));

// ---------- utilidades ----------
function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k === "class") el.className = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "text") el.textContent = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid != null && kid !== false) el.append(kid);
  return el;
}
const store = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch { /* sem armazenamento */ } },
};
let token = store.get("albuns.token");

async function staticApi(path) {
  const file = /^\/u\/[^/]+$/.test(path) ? "data/showcase.json"
    : (path.match(/^\/u\/[^/]+\/playlists\/(\d+)$/) || []).length ? `data/playlists/${path.match(/(\d+)$/)[1]}.json` : null;
  if (!file) throw new Error("Não encontrado.");
  const res = await fetch(file);
  if (!res.ok) throw new Error("Não encontrado.");
  return res.json();
}

async function api(path, { method, body, form, json } = {}) {
  if (STATIC) return staticApi(path);
  if (!method) method = body || form || json ? "POST" : "GET"; // quem manda dados sem dizer o método é POST
  const headers = {};
  if (token) headers.Authorization = "Bearer " + token;
  let payload = body;
  if (form) { payload = new URLSearchParams(form); }
  if (json) { payload = JSON.stringify(json); headers["Content-Type"] = "application/json"; }
  const res = await fetch(path, { method, headers, body: payload });
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 && token) { token = null; store.set("albuns.token", null); }
    const d = data.detail;
    throw new Error(typeof d === "string" ? d : Array.isArray(d) ? "Confira os campos preenchidos." : "Algo deu errado.");
  }
  return data;
}
let toastTimer;
function toast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg; t.classList.add("on");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove("on"), 2400);
}
function fmtDur(ms) {
  const s = Math.round(ms / 1000);
  return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
}
function plural(n, one, many) { return n + " " + (n === 1 ? one : many); }

// ---------- capas ----------
function hash(str) {
  let x = 2166136261;
  for (const c of str) { x ^= c.codePointAt(0); x = Math.imul(x, 16777619); }
  return x >>> 0;
}
function placeholder(label) {
  // capa gerada: sempre igual para o mesmo nome (nenhuma imagem real é inventada)
  const n = hash(label), hue = n % 360;
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 100 100"); svg.setAttribute("aria-hidden", "true");
  const mk = (tag, attrs) => { const e = document.createElementNS(ns, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); svg.append(e); return e; };
  mk("rect", { width: 100, height: 100, fill: `hsl(${hue} 38% 24%)` });
  mk("circle", { cx: 20 + (n >> 3) % 60, cy: 25 + (n >> 7) % 50, r: 38 + (n >> 11) % 20, fill: `hsl(${(hue + 40) % 360} 50% 40%)`, opacity: .85 });
  mk("circle", { cx: 70 - (n >> 5) % 40, cy: 80 - (n >> 9) % 30, r: 22 + (n >> 13) % 16, fill: `hsl(${(hue + 190) % 360} 55% 62%)`, opacity: .6 });
  const t = mk("text", { x: 50, y: 64, "text-anchor": "middle", "font-size": 44, "font-weight": 800, fill: "#ece9f2", opacity: .9, "font-family": "DM Sans Web, system-ui, sans-serif" });
  t.textContent = ([...label.trim()][0] || "?").toUpperCase();
  return svg;
}
function img(src, alt) { return h("img", { src, alt: alt || "", loading: "lazy", decoding: "async", referrerpolicy: "no-referrer" }); }
function artOf({ url, urls, label, own }) {
  const art = h("div", { class: "art" });
  if (own) art.append(img(own, ""));
  else if (urls && urls.length >= 4) { art.classList.add("mosaic"); urls.slice(0, 4).forEach((u) => art.append(img(u, ""))); }
  else if (urls && urls.length) art.append(img(urls[0], ""));
  else if (url) art.append(img(url, ""));
  else art.append(placeholder(label));
  // se uma imagem falhar (link vencido), troca pela capa gerada
  art.querySelectorAll("img").forEach((i) => i.addEventListener("error", () => { art.classList.remove("mosaic"); art.replaceChildren(placeholder(label)); }, { once: true }));
  return art;
}
function coverEl(spec, { reflex = true } = {}) {
  const cover = h("div", { class: "cover" }, artOf(spec));
  if (reflex) cover.append(h("div", { class: "reflex", "aria-hidden": "true" }, artOf(spec)));
  return cover;
}
const playlistSpec = (handle, p) => ({ label: p.name, own: p.has_cover ? (STATIC ? p.cover_url : `/u/${handle}/playlists/${p.id}/cover`) : null, urls: p.covers });
// endereço de uma vitrine ou de uma playlist dentro dela
const vurl = (handle, pid) => (STATIC ? location.pathname : `/v/${encodeURIComponent(handle)}`) + (pid ? `?p=${pid}` : "");

function tilt(card) {
  if (!matchMedia("(hover: hover)").matches || reduceMotion.matches) return;
  const cover = card.querySelector(".cover");
  card.addEventListener("pointermove", (e) => {
    const r = card.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5;
    cover.style.setProperty("--ry", (x * 16).toFixed(1) + "deg");
    cover.style.setProperty("--rx", (-y * 16).toFixed(1) + "deg");
    cover.style.setProperty("--mx", ((x + .5) * 100).toFixed(0) + "%");
    cover.style.setProperty("--my", ((y + .5) * 100).toFixed(0) + "%");
  });
  card.addEventListener("pointerleave", () => { ["--ry", "--rx", "--mx", "--my"].forEach((k) => cover.style.removeProperty(k)); });
}

function avatarEl(handle, name, has, size = 40, src = null) {
  const box = h("span", { class: "avatar", style: `--s:${size}px`, "aria-hidden": "true" });
  const initial = () => box.replaceChildren(h("span", { text: ([...(name || "?").trim()][0] || "?").toUpperCase() }));
  if (has) { const i = img(src || `/u/${encodeURIComponent(handle)}/avatar?v=${Date.now() % 100000}`, ""); i.addEventListener("error", initial, { once: true }); box.append(i); }
  else initial();
  return box;
}
function fmtDuration(min) { const m = Math.round(min); return m >= 60 ? `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")} min` : `${m} min`; }
function fmtDate(iso) { try { return new Date(iso + "Z").toLocaleDateString("pt-BR", { day: "numeric", month: "long", year: "numeric" }); } catch { return ""; } }

// ---------- navegação ----------
function go(url, replace = false) {
  history[replace ? "replaceState" : "pushState"]({}, "", url);
  render();
}
document.addEventListener("click", (e) => {
  const a = e.target.closest("a[data-link]");
  if (!a || e.metaKey || e.ctrlKey || e.shiftKey || e.button) return;
  e.preventDefault(); go(a.getAttribute("href"));
});
addEventListener("popstate", () => render());

function transition(update, sourceEl) {
  if (!document.startViewTransition || reduceMotion.matches) { update(); return; }
  if (sourceEl) sourceEl.style.viewTransitionName = "capa";
  const t = document.startViewTransition(() => { if (sourceEl) sourceEl.style.viewTransitionName = ""; update(); });
  t.finished.finally(() => { document.querySelectorAll(".cover").forEach((c) => { c.style.viewTransitionName = ""; }); });
}

function renderNav(me) {
  $nav.replaceChildren();
  if (token) {
    if (me && me.handle) $nav.append(h("a", { class: "btn ghost small", href: "/v/" + me.handle, "data-link": true, text: "Minha vitrine" }));
    $nav.append(h("a", { class: "btn small", href: "/painel", "data-link": true, text: "Painel" }));
  } else {
    $nav.append(h("a", { class: "btn small", href: "/painel", "data-link": true, text: "Entrar" }));
  }
}

let renderId = 0;
async function render() {
  const id = ++renderId;
  if (STATIC) { $nav.replaceChildren(); await showcase(STATIC.handle, id); if (id === renderId) document.title = pageTitle; return; }
  const path = location.pathname.replace(/\/+$/, "") || "/";
  let me = null;
  if (token) { try { me = await api("/auth/me"); } catch { me = null; } }
  if (id !== renderId) return;
  renderNav(me);
  document.body.classList.remove("big-logo");
  const m = path.match(/^\/v\/([^/]+)$/);
  if (m) await showcase(decodeURIComponent(m[1]), id);
  else if (path === "/painel") panel(me);
  else home();
  if (id === renderId) { document.title = pageTitle; }
}
let pageTitle = "álbuns";

// ---------- início ----------
function home() {
  pageTitle = "álbuns";
  const input = h("input", { name: "handle", placeholder: "endereço da vitrine", autocomplete: "off", autocapitalize: "none", spellcheck: "false", "aria-label": "Endereço da vitrine" });
  const form = h("form", { onsubmit: (e) => { e.preventDefault(); const v = input.value.trim().replace(/^@/, "").toLowerCase(); if (v) go("/v/" + encodeURIComponent(v)); } },
    h("label", { class: "field" }, h("span", { text: "/v/" }), input),
    h("button", { class: "btn", type: "submit", text: "Ver vitrine" }));
  $main.replaceChildren(h("section", { class: "hero" },
    h("img", { class: "big", src: "/static/logo.svg", alt: "álbuns" }),
    h("p", { class: "lead", text: "Suas playlists e álbuns do Spotify, em capas, numa página só sua. Qualquer pessoa vê pelo link, sem precisar de conta." }),
    form,
    h("p", { class: "alt" }, "Quer ver como fica? ", h("a", { href: "/v/demo", "data-link": true, text: "Abra a vitrine de exemplo" }), " (biblioteca fictícia)."),
    h("ol", { class: "steps" },
      h("li", {}, h("b", { text: "1. Exporte. " }), "Entre no Exportify com a sua conta do Spotify e baixe os CSVs das playlists e dos álbuns salvos."),
      h("li", {}, h("b", { text: "2. Envie. " }), "Crie sua conta e jogue os arquivos no painel, todos de uma vez."),
      h("li", {}, h("b", { text: "3. Compartilhe. " }), "Seu endereço fica pronto para colocar na bio."))));
  $main.focus({ preventScroll: true });
}

// ---------- vitrine ----------
let tab = "playlists";
async function showcase(handle, id) {
  let data;
  try { data = await api(`/u/${encodeURIComponent(handle)}`); }
  catch (err) {
    if (id !== renderId) return;
    pageTitle = "álbuns";
    $main.replaceChildren(h("div", { class: "empty" }, h("h1", { text: "Vitrine não encontrada" }), h("p", { text: `Não existe ninguém em /v/${handle}. Confira o endereço.` }), h("a", { class: "btn", href: "/", "data-link": true, text: "Voltar ao início" })));
    return;
  }
  if (id !== renderId) return;
  const pid = Number(new URLSearchParams(location.search).get("p")) || null;
  if (pid) {
    const pl = data.playlists.find((p) => p.id === pid);
    if (pl) { await detail(data, pl, id); return; }
  }
  pageTitle = `${data.name} · álbuns`;
  drawGrid(data);
}

function drawGrid(data, from) {
  document.body.classList.add("big-logo");
  const handle = data.handle;
  const list = h("ul", { class: "grid" });
  const items = tab === "playlists" ? data.playlists : data.albums;
  const tabs = h("div", { class: "tabs", role: "tablist", "aria-label": "O que mostrar" },
    ...[["playlists", `Playlists (${data.playlists.length})`], ["albums", `Álbuns (${data.albums.length})`]].map(([key, label]) =>
      h("button", { class: "tab", role: "tab", type: "button", "aria-selected": String(tab === key), text: label, onclick: () => { tab = key; drawGrid(data); } })));
  const view = h("div", {},
    h("header", { class: "masthead" },
      STATIC
        ? h("span", { class: "bigmark" }, h("img", { src: asset("static/logo.svg"), alt: "álbuns" }))
        : h("a", { class: "bigmark", href: "/", "data-link": true, "aria-label": "álbuns, página inicial" }, h("img", { src: "/static/logo.svg", alt: "" })),
      h("div", { class: "owner" }, avatarEl(handle, data.name, data.has_avatar, 40, STATIC ? data.avatar_url : null),
        h("p", {}, h("span", {}, "playlists e álbuns de ", h("strong", { text: data.name })),
          h("small", { text: data.bio || "Toque numa capa para ver as faixas." })))),
    tabs);
  if (!items.length) {
    view.append(h("p", { class: "empty", text: tab === "playlists" ? "Nenhuma playlist pública ainda." : "Nenhum álbum salvo ainda." }));
  } else {
    for (const item of items) {
      let card;
      if (tab === "playlists") {
        card = h("button", { class: "card", type: "button", "aria-label": `Abrir playlist ${item.name}`, onclick: () => openPlaylist(data, item, card) },
          coverEl(playlistSpec(handle, item)),
          h("span", { class: "meta" }, h("span", { class: "t", text: item.name }), h("span", { class: "s", text: plural(item.track_count, "faixa", "faixas") })));
      } else {
        card = h("div", { class: "card static" },
          coverEl({ url: item.image_url, label: item.name }),
          h("span", { class: "meta" }, h("span", { class: "t", text: item.name }), h("span", { class: "s", text: item.artist + (item.release_year ? " · " + item.release_year : "") })));
      }
      tilt(card);
      list.append(h("li", {}, card));
    }
    view.append(list);
  }
  $main.replaceChildren(view);
  if (from) { const back = [...$main.querySelectorAll(".card")].find((c) => c.getAttribute("aria-label") === `Abrir playlist ${from.name}`); if (back) { back.querySelector(".cover").style.viewTransitionName = "capa"; back.focus({ preventScroll: true }); } }
}

function openPlaylist(data, pl, card) {
  const source = card.querySelector(".cover");
  history.pushState({}, "", vurl(data.handle, pl.id));
  const myId = ++renderId;
  transition(() => detail(data, pl, myId), source);
}

async function detail(data, pl, id) {
  let full;
  try { full = await api(`/u/${encodeURIComponent(data.handle)}/playlists/${pl.id}`); }
  catch { toast("Não consegui abrir essa playlist."); return; }
  if (id !== renderId) return;
  document.body.classList.remove("big-logo");
  pageTitle = `${pl.name} · ${data.name}`;
  const cover = coverEl(playlistSpec(data.handle, pl));
  cover.style.viewTransitionName = "capa";
  const rows = full.tracks.map((t) => h("li", {},
    h("div", { class: "thumb" }, artOf({ url: t.image_url, label: t.album || t.title })),
    h("div", { class: "n" }, h("b", { text: t.title }), h("span", { text: t.artist + (t.album ? " · " + t.album : "") })),
    h("span", { class: "d", text: fmtDur(t.duration_ms) })));
  const back = h("a", { class: "back", href: vurl(data.handle), text: "‹ voltar" });
  back.addEventListener("click", (e) => {
    e.preventDefault();
    history.pushState({}, "", vurl(data.handle));
    const myId = ++renderId;
    transition(() => { if (myId === renderId) drawGrid(data, pl); }, cover);
  });
  const fact = (k, v) => v ? h("div", {}, h("dt", { text: k }), h("dd", { text: v })) : null;
  $main.replaceChildren(h("section", { class: "detail" }, back,
    h("div", { class: "detail-grid" }, cover,
      h("div", {}, h("h1", { text: pl.name }),
        h("dl", { class: "facts" },
          fact("na vitrine desde", fmtDate(full.created_at)), fact("duração", fmtDuration(full.total_minutes)),
          fact("faixas", String(full.track_count)), fact("gênero", full.genre), fact("coleção de", data.name)),
        full.description ? h("p", { class: "sub", text: full.description }) : null,
        full.spotify_url ? h("a", { class: "btn", href: full.spotify_url, target: "_blank", rel: "noopener noreferrer", text: "abrir no spotify" }) : null,
        h("h2", { class: "lbl", text: "faixas" }),
        h("ol", { class: "tracks" }, rows)))));
  document.title = pageTitle;
  window.scrollTo(0, 0);
}
addEventListener("keydown", (e) => {
  if (e.key === "Escape" && document.querySelector(".detail .back")) document.querySelector(".detail .back").click();
});

// ---------- painel ----------
function panel(me) {
  pageTitle = "Painel · álbuns";
  if (!me) return authView();
  mineView(me);
}

function authView() {
  let mode = "entrar";
  const draw = () => {
    const err = h("p", { class: "err", role: "alert" });
    const reg = mode === "criar";
    const f = h("form", { class: "form", onsubmit: async (e) => {
      e.preventDefault(); err.textContent = "";
      const v = Object.fromEntries(new FormData(e.target));
      try {
        if (reg) await api("/auth/register", { json: { name: v.name, email: v.email, password: v.password, handle: v.handle ? v.handle.trim().toLowerCase().replace(/^@/, "") : null } });
        const t = await api("/auth/login", { method: "POST", form: { username: v.email, password: v.password } });
        token = t.access_token; store.set("albuns.token", token); render();
      } catch (x) { err.textContent = x.message; }
    } },
      reg ? h("label", {}, "Seu nome", h("input", { name: "name", required: true, maxlength: 120, autocomplete: "name" })) : null,
      h("label", {}, "E-mail", h("input", { name: "email", type: "email", required: true, autocomplete: "email" })),
      h("label", {}, reg ? "Senha (8 caracteres ou mais)" : "Senha", h("input", { name: "password", type: "password", required: true, minlength: reg ? 8 : 1, autocomplete: reg ? "new-password" : "current-password" })),
      reg ? h("label", {}, "Endereço da vitrine (letras minúsculas, números, - e _)", h("input", { name: "handle", pattern: "[a-z0-9][a-z0-9_\\-]{2,29}", placeholder: "seunome", autocapitalize: "none" })) : null,
      err,
      h("div", { class: "share" }, h("button", { class: "btn", type: "submit", text: reg ? "Criar conta" : "Entrar" }),
        h("button", { class: "btn ghost", type: "button", text: reg ? "Já tenho conta" : "Criar conta", onclick: () => { mode = reg ? "entrar" : "criar"; draw(); } })));
    $main.replaceChildren(h("div", { class: "panel" }, h("h1", { text: reg ? "Criar conta" : "Entrar" }),
      h("div", { class: "box" }, f),
      reg ? null : h("p", { class: "hint", style: "color:var(--ink-2)" }, "Para testar: demo@albuns.dev / demo-password (biblioteca fictícia).")));
  };
  draw();
}

async function mineView(me) {
  const [lists, albums] = await Promise.all([api("/playlists?limit=100"), api("/albums")]).catch((e) => { toast(e.message); return [[], []]; });
  const url = me.handle ? `${location.origin}/v/${me.handle}` : null;

  // perfil
  const avatarPicker = h("input", { type: "file", accept: "image/png,image/jpeg,image/webp", hidden: true });
  avatarPicker.addEventListener("change", async () => {
    if (!avatarPicker.files[0]) return;
    const body = new FormData(); body.append("file", avatarPicker.files[0]);
    try { await api("/auth/me/avatar", { method: "PUT", body }); toast("Foto atualizada"); render(); } catch (x) { toast(x.message); }
  });
  const perr = h("p", { class: "err", role: "alert" });
  const profile = h("form", { class: "form", onsubmit: async (e) => {
    e.preventDefault(); perr.textContent = "";
    const v = Object.fromEntries(new FormData(e.target));
    try { await api("/auth/me", { method: "PATCH", json: { name: v.name, handle: v.handle || null, bio: v.bio } }); toast("Perfil salvo"); render(); }
    catch (x) { perr.textContent = x.message; }
  } },
    h("div", { class: "avatar-row" }, avatarEl(me.handle, me.name, me.has_avatar, 64),
      h("div", { class: "share" },
        h("button", { class: "btn small ghost", type: "button", text: me.has_avatar ? "Trocar foto" : "Enviar foto", onclick: () => avatarPicker.click() }),
        me.has_avatar ? h("button", { class: "btn small ghost", type: "button", text: "Tirar foto", onclick: async () => { await api("/auth/me/avatar", { method: "DELETE" }); render(); } }) : null,
        h("small", { class: "hint", text: "PNG, JPG ou WebP, até 512 KB." }))),
    h("label", {}, "Nome", h("input", { name: "name", value: me.name, required: true, maxlength: 120 })),
    h("label", {}, "Endereço da vitrine", h("input", { name: "handle", value: me.handle || "", pattern: "[a-z0-9][a-z0-9_\\-]{2,29}", placeholder: "seunome", autocapitalize: "none" })),
    h("label", {}, "Bio", h("textarea", { name: "bio", maxlength: 280, text: me.bio || "" })),
    perr, h("div", {}, h("button", { class: "btn", type: "submit", text: "Salvar perfil" })));

  // importação
  const results = h("ul", { class: "results" });
  const picker = h("input", { type: "file", accept: ".csv,text/csv", multiple: true, hidden: true });
  const drop = h("div", { class: "drop", tabindex: "0", role: "button", "aria-label": "Escolher arquivos CSV" },
    h("b", { text: "Solte os CSVs aqui" }), " ou clique para escolher. Pode mandar vários de uma vez.");
  const send = async (files) => {
    if (!files.length) return;
    results.replaceChildren(h("li", { text: "Importando…" }));
    const body = new FormData(); [...files].forEach((f) => body.append("files", f));
    try {
      const r = await api("/library/import", { method: "POST", body });
      results.replaceChildren(...r.results.map((x) => x.kind === "erro"
        ? h("li", {}, h("b", { text: x.filename }), h("span", { class: "bad", text: x.error }))
        : h("li", {}, h("b", { text: x.name }), h("span", { text: `${plural(x.imported, "novo", "novos")}, ${x.skipped} já existiam ou foram ignorados` }),
          x.kind === "playlist" && x.without_cover ? h("span", { class: "bad", text: `${x.without_cover} faixas vieram sem capa no CSV (a coluna "Album Image URL" está vazia ou ausente)` }) : null)));
      if (r.results.some((x) => x.imported)) setTimeout(render, 1400);
    } catch (x) { results.replaceChildren(h("li", { class: "bad", text: x.message })); }
  };
  drop.addEventListener("click", () => picker.click());
  drop.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); picker.click(); } });
  picker.addEventListener("change", () => send(picker.files));
  ["dragenter", "dragover"].forEach((n) => drop.addEventListener(n, (e) => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach((n) => drop.addEventListener(n, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", (e) => send(e.dataTransfer.files));

  // capas que faltam
  async function fillCovers() {
    const btn = document.getElementById("fill"), msg = document.getElementById("fillmsg");
    btn.disabled = true; let ok = 0, bad = 0;
    try {
      for (let guard = 0; guard < 60; guard++) {
        const r = await api("/library/fill-covers", { method: "POST" });
        ok += r.filled; bad += r.failed; msg.textContent = `${ok} álbuns com capa nova…`;
        if (!r.remaining || (!r.filled && !r.failed)) break;
      }
      msg.textContent = ok || bad ? `${ok} capas encontradas, ${bad} que o Spotify não informou.` : "Nada a buscar: todas as faixas já têm capa, ou o CSV não trouxe o código do álbum.";
      if (ok) setTimeout(render, 1500); else btn.disabled = false;
    } catch (x) { msg.textContent = x.message; btn.disabled = false; }
  }

  // playlists
  const rows = lists.map((p) => {
    const file = h("input", { type: "file", accept: "image/png,image/jpeg,image/webp", hidden: true });
    file.addEventListener("change", async () => {
      if (!file.files[0]) return;
      const body = new FormData(); body.append("file", file.files[0]);
      try { await api(`/playlists/${p.id}/cover`, { method: "PUT", body }); toast("Capa atualizada"); render(); } catch (x) { toast(x.message); }
    });
    const act = (label, cls, fn) => h("button", { class: "btn small " + cls, type: "button", text: label, onclick: fn });
    return h("li", {},
      coverEl({ label: p.name, own: p.has_cover && me.handle ? `/u/${me.handle}/playlists/${p.id}/cover` : null, urls: p.covers }, { reflex: false }),
      h("div", { class: "nm" }, h("b", { text: p.name }), h("span", { text: `${plural(p.track_count, "faixa", "faixas")} · ${p.is_public ? "na vitrine" : "oculta"}` })),
      h("div", { class: "acts" }, file,
        act(p.is_public ? "Ocultar" : "Mostrar", "ghost", async () => { try { await api(`/playlists/${p.id}`, { method: "PATCH", json: { is_public: !p.is_public } }); render(); } catch (x) { toast(x.message); } }),
        act(p.has_cover ? "Trocar capa" : "Enviar capa", "ghost", () => file.click()),
        act("Link do Spotify", "ghost", async () => {
          const url = prompt("Cole o link da playlist no Spotify (Compartilhar > Copiar link). Ele ativa o botão \"abrir no spotify\" e tenta buscar a capa.");
          if (!url) return;
          try { await api(`/playlists/${p.id}/cover/from-link`, { json: { url } }); toast("Capa atualizada"); render(); } catch (x) { toast(x.message); }
        }),
        p.has_cover ? act("Tirar capa", "ghost", async () => { await api(`/playlists/${p.id}/cover`, { method: "DELETE" }); render(); }) : null,
        act("Apagar", "danger", async () => { if (confirm(`Apagar a playlist "${p.name}"?`)) { await api(`/playlists/${p.id}`, { method: "DELETE" }); render(); } })));
  });

  const share = url
    ? h("div", { class: "share" }, h("code", { text: url }),
        h("button", { class: "btn small", type: "button", text: "Copiar link", onclick: () => navigator.clipboard.writeText(url).then(() => toast("Link copiado"), () => toast("Copie o link manualmente")) }),
        h("a", { class: "btn small ghost", href: "/v/" + me.handle, "data-link": true, text: "Ver vitrine" }))
    : h("p", { class: "hint", text: "Escolha um endereço no perfil abaixo para ter um link público." });

  $main.replaceChildren(h("div", { class: "panel" },
    h("h1", { text: "Painel" }),
    h("section", { class: "box" }, h("h2", { text: "Sua vitrine" }), share),
    h("section", { class: "box help" }, h("h2", { text: "Importar do Spotify" }),
      h("p", { class: "hint", text: "O álbuns nunca acessa a sua conta do Spotify. Você exporta os arquivos e envia aqui." }),
      h("ol", {},
        h("li", {}, "Abra o ", h("a", { href: "https://exportify.net", target: "_blank", rel: "noopener", text: "Exportify" }), " e entre com o Spotify."),
        h("li", {}, "Baixe as playlists e os álbuns salvos (um arquivo CSV de cada)."),
        h("li", {}, "Envie todos juntos abaixo. Reenviar o mesmo arquivo só atualiza.")),
      h("div", { style: "height:16px" }), drop, picker, results),
    h("section", { class: "box" }, h("h2", { text: `Playlists (${lists.length})` }),
      h("div", { class: "share", style: "margin-bottom:12px" },
        h("button", { class: "btn small", type: "button", id: "fill", text: "Buscar capas que faltam", onclick: fillCovers }), h("span", { id: "fillmsg", class: "hint" })),
      h("p", { class: "hint", text: "O Exportify não exporta a capa da playlist, então ela aparece como mosaico das capas dos álbuns. Se quiser, envie uma imagem própria." }),
      lists.length ? h("ul", { class: "mine" }, rows) : h("p", { class: "hint", text: "Nada por aqui ainda. Envie um CSV acima." })),
    h("section", { class: "box" }, h("h2", { text: `Álbuns salvos (${albums.length})` }),
      h("p", { class: "hint", text: albums.length ? "Aparecem na aba Álbuns da vitrine." : "Envie o CSV de álbuns salvos do Exportify para preencher." })),
    h("section", { class: "box" }, h("h2", { text: "Perfil" }), profile),
    h("div", {}, h("button", { class: "btn ghost small", type: "button", text: "Sair", onclick: () => { token = null; store.set("albuns.token", null); go("/"); } }))));
  $main.focus({ preventScroll: true });
}

render();
