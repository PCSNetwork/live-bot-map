// Card list grouped by cluster, with search.
(function () {
  const B = window.BotMap, root = document.getElementById("list");
  function render() {
    const f = B.feed; if (!f) return; root.replaceChildren(); let shown = 0;
    for (const c of f.clusters) {
      const bots = f.bots.filter(b => b.cluster === c.id && B.matches(b))
        .sort((a, b) => (b.lastActiveAt || "").localeCompare(a.lastActiveAt || ""));
      if (!bots.length) continue; shown += bots.length;
      const h = B.el("div", "cl-h"); const dot = B.el("i"); dot.style.background = c.color;
      h.append(dot, B.el("span", null, c.name), B.el("span", "n", bots.length + (bots.length === 1 ? " bot" : " bots")));
      const grid = B.el("div", "grid");
      for (const b of bots) {
        const card = B.el("div", "card"); card.style.borderLeftColor = c.color;
        const st = B.el("div", "row"); st.append(B.el("span", "dot s-" + b.status), B.el("span", null, b.status));
        const r1 = B.el("div", "row"); r1.append(B.el("span", null, "Last active: "), B.el("b", null, B.rel(b.lastActiveAt)));
        const r2 = B.el("div", "row", B.dateTime(b.lastActiveAt));
        const r3 = B.el("div", "row"); r3.append(B.el("b", null, b.events24h), B.el("span", null, " actions in the last " + f.windowHours + "h"));
        card.append(B.el("div", "t", b.name), B.el("div", "r", b.role), st, r1, r2, r3);
        grid.append(card);
      }
      root.append(h, grid);
    }
    if (!shown) root.append(B.el("div", "empty", "No bots match that search."));
  }
  B.onFeed(render); B.onQuery(render);
})();
