// Constellation view: every bot is a star, linked to others in its cluster.
(function () {
  const B = window.BotMap;
  const cv = document.getElementById("map"), ctx = cv.getContext("2d");
  let W = 0, H = 0, feed = null, stars = [], hover = null, focus = null;
  const dust = Array.from({ length: 260 }, () => ({ x: Math.random(), y: Math.random(), r: Math.random() * 1.1 + .1, p: Math.random() * 6 }));
  function seed(s) { let h = 2166136261; for (const ch of s) h = Math.imul(h ^ ch.charCodeAt(0), 16777619); return () => ((h = Math.imul(h ^ (h >>> 15), 2246822507)) >>> 0) / 4294967296; }
  function resize() { const d = devicePixelRatio || 1; W = innerWidth; H = innerHeight; cv.width = W * d; cv.height = H * d; ctx.setTransform(d, 0, 0, d, 0, 0); layout(); }
  addEventListener("resize", resize);
  function layout() {
    if (!feed) return;
    const cs = feed.clusters.filter(c => c.count > 0);
    const cols = Math.ceil(Math.sqrt(cs.length * W / Math.max(1, H - 100)));
    const rows = Math.ceil(cs.length / cols);
    stars = [];
    cs.forEach((c, i) => {
      const gx = (i % cols + .5) * W / cols, gy = 90 + (Math.floor(i / cols) + .5) * (H - 160) / rows;
      const rnd = seed(c.id), spread = Math.min(W / cols, (H - 160) / rows) * .3;
      const members = feed.bots.filter(b => b.cluster === c.id), a0 = rnd() * 7;
      members.forEach((b, j) => {
        const a = a0 + j * 2 * Math.PI / members.length + (rnd() - .5) * .6;
        const d = members.length === 1 ? 0 : spread * (.6 + .4 * rnd());
        stars.push({ bot: b, c, x: gx + Math.cos(a) * d, y: gy + Math.sin(a) * d, cx: gx, cy: gy, tw: rnd() * 6, flash: 0 });
      });
    });
  }
  B.onFeed(f => { feed = f; layout(); B.renderTicker(f); B.renderLegend(f, c => { focus = focus === c.id ? null : c.id; }); });
  cv.addEventListener("mousemove", ev => {
    hover = null; for (const s of stars) if (Math.hypot(ev.clientX - s.x, ev.clientY - s.y) < 12) hover = s;
    B.showTip(hover && hover.bot, ev.clientX, ev.clientY);
  });
  let idx = 0, last = 0;
  function frame(ts) {
    requestAnimationFrame(frame); const t = ts / 1000;
    ctx.fillStyle = "#030814"; ctx.fillRect(0, 0, W, H);
    for (const s of dust) { ctx.globalAlpha = .2 + .3 * Math.sin(t * .7 + s.p); ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(s.x * W, s.y * H, s.r, 0, 7); ctx.fill(); }
    ctx.globalAlpha = 1; if (!feed) return;
    if (feed.events.length && ts - last > 1400) { last = ts; const e = feed.events[idx++ % Math.min(60, feed.events.length)]; const s = stars.find(s => s.bot.id === e.bot); if (s) s.flash = 1; }
    const byC = {}; for (const s of stars) (byC[s.c.id] = byC[s.c.id] || []).push(s);
    for (const id in byC) {
      const g = byC[id], c = g[0].c, faded = focus && focus !== id;
      ctx.globalAlpha = faded ? .15 : .55; ctx.strokeStyle = c.color; ctx.lineWidth = 1;
      ctx.beginPath(); g.forEach((s, i) => { const n = g[(i + 1) % g.length]; if (g.length > 1) { ctx.moveTo(s.x, s.y); ctx.lineTo(n.x, n.y); } }); ctx.stroke();
      ctx.globalAlpha = faded ? .25 : .9; ctx.fillStyle = c.color; ctx.font = "600 13px system-ui"; ctx.textAlign = "center";
      const top = Math.min(...g.map(s => s.y)); ctx.fillText(c.name, g.reduce((a, s) => a + s.x, 0) / g.length, top - 26);
    }
    for (const s of stars) {
      const dimmed = (focus && focus !== s.c.id) || (B.query && !B.matches(s.bot));
      ctx.globalAlpha = dimmed ? .15 : 1;
      const base = 3 + Math.min(7, Math.sqrt(s.bot.events24h)), live = s.bot.status === "active";
      const r = base + (live ? 1.5 * Math.sin(t * 3 + s.tw) : .6 * Math.sin(t + s.tw));
      const glow = ctx.createRadialGradient(s.x, s.y, 0, s.x, s.y, r * 4 + s.flash * 18);
      glow.addColorStop(0, s.c.color + "cc"); glow.addColorStop(1, s.c.color + "00");
      ctx.fillStyle = glow; ctx.beginPath(); ctx.arc(s.x, s.y, r * 4 + s.flash * 18, 0, 7); ctx.fill();
      ctx.fillStyle = s.bot.status === "dormant" ? "#56627a" : "#fff"; ctx.beginPath(); ctx.arc(s.x, s.y, Math.max(1.5, r * .55), 0, 7); ctx.fill();
      s.flash = Math.max(0, s.flash - .012);
      ctx.fillStyle = "#c8d6ee"; ctx.font = "11.5px system-ui"; ctx.textAlign = "center"; ctx.fillText(s.bot.name, s.x, s.y + r + 14);
      ctx.globalAlpha = 1;
    }
  }
  resize(); requestAnimationFrame(frame);
})();
