// Animated hub-and-spoke map. Clusters orbit a central core; bots orbit their cluster.
(function () {
  const B = window.BotMap;
  const cv = document.getElementById("map"), ctx = cv.getContext("2d");
  let W = 0, H = 0, DPR = 1, feed = null, hubs = [], nodes = [], particles = [], focus = null, hover = null;
  let replayIdx = 0, lastReplay = 0;
  const stars = Array.from({ length: 160 }, () => ({ x: Math.random(), y: Math.random(), r: Math.random() * 1.2 + .2, p: Math.random() * 6 }));

  function resize() {
    DPR = window.devicePixelRatio || 1; W = innerWidth; H = innerHeight;
    cv.width = W * DPR; cv.height = H * DPR; ctx.setTransform(DPR, 0, 0, DPR, 0, 0); layout();
  }
  addEventListener("resize", resize);

  function layout() {
    if (!feed) return;
    const cs = feed.clusters.filter(c => c.count > 0 || c.id !== "other");
    const cx = W / 2, cy = (H - 42 + 58) / 2;
    const rx = Math.min(W * 0.36, 560), ry = Math.min((H - 140) * 0.36, 300);
    hubs = cs.map((c, i) => {
      const a = -Math.PI / 2 + i * 2 * Math.PI / cs.length;
      return { c, a, x: cx + rx * Math.cos(a), y: cy + ry * Math.sin(a), orbit: 46 + Math.min(4, c.count) * 9 };
    });
    const prev = Object.fromEntries(nodes.map(n => [n.bot.id, n]));
    nodes = [];
    for (const h of hubs) {
      const members = feed.bots.filter(b => b.cluster === h.c.id);
      members.forEach((b, j) => {
        const p = prev[b.id];
        nodes.push({ bot: b, hub: h, phase: p ? p.phase : j * 2 * Math.PI / Math.max(1, members.length), flash: p ? p.flash : 0, x: h.x, y: h.y,
          r: 6 + Math.min(10, Math.sqrt(b.events24h) * 1.2) });
      });
    }
    B.core = { x: cx, y: cy };
  }

  function spawn(e) {
    const n = nodes.find(n => n.bot.id === e.bot); if (!n) return;
    n.flash = 1;
    particles.push({ n, t: 0, color: n.hub.c.color });
  }

  B.onFeed(f => {
    feed = f; layout(); B.renderTicker(f);
    B.renderLegend(f, c => { focus = focus === c.id ? null : c.id; });
    // Bots that acted in the last 5 minutes pulse immediately.
    const cutoff = Date.now() - 5 * 60000;
    f.events.filter(e => new Date(e.t).getTime() > cutoff).slice(0, 12).forEach(spawn);
  });

  cv.addEventListener("mousemove", ev => {
    hover = null;
    for (const n of nodes) if (Math.hypot(ev.clientX - n.x, ev.clientY - n.y) < n.r + 5) hover = n;
    B.showTip(hover && hover.bot, ev.clientX, ev.clientY);
    cv.style.cursor = hover ? "pointer" : "default";
  });
  cv.addEventListener("mouseleave", () => B.showTip(null));

  function dim(n) {
    if (focus && n.hub.c.id !== focus) return true;
    return B.query && !B.matches(n.bot);
  }

  function frame(ts) {
    requestAnimationFrame(frame);
    const t = ts / 1000;
    ctx.clearRect(0, 0, W, H);
    const g = ctx.createRadialGradient(W / 2, H / 2, 0, W / 2, H / 2, Math.max(W, H) * .7);
    g.addColorStop(0, "#0a2350"); g.addColorStop(1, "#040a18");
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    for (const s of stars) { ctx.globalAlpha = .25 + .25 * Math.sin(t + s.p); ctx.fillStyle = "#cfe0ff"; ctx.beginPath(); ctx.arc(s.x * W, s.y * H, s.r, 0, 7); ctx.fill(); }
    ctx.globalAlpha = 1;
    if (!feed) { ctx.fillStyle = "#8fa3c4"; ctx.font = "15px system-ui"; ctx.textAlign = "center"; ctx.fillText("Loading live feed…", W / 2, H / 2); return; }
    const core = B.core;

    // hub spokes
    for (const h of hubs) {
      ctx.strokeStyle = h.c.color + "55"; ctx.lineWidth = 1.5; ctx.setLineDash([4, 6]); ctx.lineDashOffset = -t * 12;
      ctx.beginPath(); ctx.moveTo(core.x, core.y); ctx.lineTo(h.x, h.y); ctx.stroke();
    }
    ctx.setLineDash([]);
    // core
    const pr = 30 + 3 * Math.sin(t * 2);
    ctx.fillStyle = "#011F4D"; ctx.strokeStyle = "#BC0D22"; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.arc(core.x, core.y, pr, 0, 7); ctx.fill(); ctx.stroke();
    ctx.fillStyle = "#fff"; ctx.font = "700 15px system-ui"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillText("PCS", core.x, core.y);

    // hubs
    for (const h of hubs) {
      const faded = focus && focus !== h.c.id;
      ctx.globalAlpha = faded ? .25 : 1;
      ctx.strokeStyle = h.c.color + "40"; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.ellipse(h.x, h.y, h.orbit, h.orbit * .78, 0, 0, 7); ctx.stroke();
      ctx.fillStyle = h.c.color; ctx.beginPath(); ctx.arc(h.x, h.y, 9, 0, 7); ctx.fill();
      ctx.fillStyle = "#e8eef8"; ctx.font = "600 13px system-ui";
      const below = h.y >= core.y;
      ctx.fillText(h.c.name, h.x, h.y + (below ? h.orbit + 26 : -h.orbit - 22));
      ctx.globalAlpha = 1;
    }

    // bots
    for (const n of nodes) {
      const h = n.hub, speed = n.bot.status === "active" ? .35 : n.bot.status === "recent" ? .18 : .07;
      n.phase += speed / 60;
      n.x = h.x + h.orbit * Math.cos(n.phase); n.y = h.y + h.orbit * .78 * Math.sin(n.phase);
      const d = dim(n);
      ctx.globalAlpha = d ? .15 : 1;
      ctx.strokeStyle = h.c.color + "66"; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(h.x, h.y); ctx.lineTo(n.x, n.y); ctx.stroke();
      if (n.bot.status === "active" || n.flash > 0) {
        const glow = n.r + 6 + 6 * Math.max(n.flash, .5 + .5 * Math.sin(t * 3 + n.phase));
        ctx.fillStyle = h.c.color + "33"; ctx.beginPath(); ctx.arc(n.x, n.y, glow, 0, 7); ctx.fill();
      }
      n.flash = Math.max(0, n.flash - .01);
      ctx.fillStyle = n.bot.status === "dormant" ? "#33415c" : h.c.color;
      ctx.beginPath(); ctx.arc(n.x, n.y, n.r, 0, 7); ctx.fill();
      ctx.strokeStyle = n === hover ? "#fff" : "#0b1730"; ctx.lineWidth = 2; ctx.stroke();
      const sc = { active: "#3ddc84", recent: "#f2c94c", idle: "#5b7398", dormant: "#33415c" }[n.bot.status];
      ctx.fillStyle = sc; ctx.beginPath(); ctx.arc(n.x + n.r * .7, n.y - n.r * .7, 3.2, 0, 7); ctx.fill();
      ctx.fillStyle = "#dbe6f7"; ctx.font = "12px system-ui"; ctx.fillText(n.bot.name, n.x, n.y + n.r + 11);
      ctx.globalAlpha = 1;
    }

    // replay recent events as particles travelling bot -> hub -> core
    if (feed.events.length && ts - lastReplay > 1800) {
      lastReplay = ts; spawn(feed.events[replayIdx % Math.min(feed.events.length, 60)]); replayIdx++;
    }
    particles = particles.filter(p => p.t < 1);
    for (const p of particles) {
      p.t += .008;
      const h = p.n.hub; let x, y;
      if (p.t < .5) { const k = p.t / .5; x = p.n.x + (h.x - p.n.x) * k; y = p.n.y + (h.y - p.n.y) * k; }
      else { const k = (p.t - .5) / .5; x = h.x + (core.x - h.x) * k; y = h.y + (core.y - h.y) * k; }
      ctx.fillStyle = p.color; ctx.shadowColor = p.color; ctx.shadowBlur = 12;
      ctx.beginPath(); ctx.arc(x, y, 3.5, 0, 7); ctx.fill(); ctx.shadowBlur = 0;
    }
  }
  resize(); requestAnimationFrame(frame);
})();
