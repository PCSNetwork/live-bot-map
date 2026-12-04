// Page shell: header stats, clock, nav, polling. Pages register onFeed handlers.
(function () {
  const B = window.BotMap;
  const page = document.body.dataset.page;
  document.querySelectorAll("nav a").forEach(a => { if (a.dataset.p === page) a.classList.add("on"); });
  B.clock(document.getElementById("clock"));
  const handlers = [];
  B.onFeed = fn => { handlers.push(fn); if (B.feed) fn(B.feed); };
  B.query = "";
  const q = document.getElementById("q");
  const qHandlers = [];
  B.onQuery = fn => qHandlers.push(fn);
  q.addEventListener("input", () => { B.query = q.value.trim().toLowerCase(); qHandlers.forEach(f => f(B.query)); });
  B.matches = bot => !B.query || bot.name.toLowerCase().includes(B.query) || bot.role.toLowerCase().includes(B.query);
  const err = document.getElementById("err");
  async function load() {
    try {
      const f = await B.fetchFeed();
      B.feed = f; err.hidden = true;
      B.byId = Object.fromEntries(f.bots.map(b => [b.id, b]));
      B.clusterById = Object.fromEntries(f.clusters.map(c => [c.id, c]));
      document.getElementById("s-bots").textContent = f.totals.bots;
      document.getElementById("s-active").textContent = f.totals.active;
      document.getElementById("s-ev").textContent = f.totals.events24h;
      document.getElementById("s-upd").textContent = B.time(f.generatedAt);
      B.staleBanner(f, document.getElementById("stale"));
      handlers.forEach(fn => fn(f));
    } catch (e) {
      err.hidden = false; err.textContent = "Couldn't load the live feed — retrying.";
    }
  }
  load(); setInterval(load, (window.REFRESH_SECONDS || 120) * 1000);

  // Ticker + legend (shared by the two canvas pages)
  B.renderTicker = function (f) {
    const track = document.getElementById("track"); if (!track) return;
    track.replaceChildren();
    const evs = f.events.slice(0, 40);
    const items = evs.length ? evs : [{ t: f.generatedAt, bot: null, label: "No bot activity in the last " + f.windowHours + " hours" }];
    for (let pass = 0; pass < 2; pass++) for (const e of items) {
      const it = B.el("span", "item");
      it.append(B.el("span", null, B.time(e.t) + " · "));
      const b = e.bot && B.byId[e.bot];
      if (b) { it.append(B.el("b", null, b.name)); it.append(B.el("span", null, " — ")); }
      it.append(B.el("span", null, e.label));
      track.append(it);
    }
  };
  B.renderLegend = function (f, onPick) {
    const lg = document.getElementById("legend"); if (!lg) return;
    lg.replaceChildren();
    for (const c of f.clusters) {
      if (c.count === 0 && c.id === "other") continue;
      const row = B.el("div"); const dot = B.el("i"); dot.style.background = c.color;
      row.append(dot, B.el("span", null, c.name), B.el("span", "n", c.count));
      row.addEventListener("click", () => onPick && onPick(c));
      lg.append(row);
    }
  };
  B.showTip = function (bot, x, y) {
    const tip = document.getElementById("tip");
    if (!bot) { tip.hidden = true; return; }
    tip.replaceChildren();
    tip.append(B.el("div", "t", bot.name), B.el("div", "m", bot.role));
    const st = B.el("div"); const d = B.el("span", "dot s-" + bot.status); st.append(d, B.el("span", null, bot.status));
    tip.append(st, B.el("div", null, "Last active: " + B.rel(bot.lastActiveAt)), B.el("div", "m", B.dateTime(bot.lastActiveAt)), B.el("div", null, bot.events24h + " actions in 24h"));
    tip.hidden = false;
    const w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.min(window.innerWidth - w - 8, x + 14) + "px";
    tip.style.top = Math.min(window.innerHeight - h - 50, y + 14) + "px";
  };
})();
