// Shared helpers. All feed text is written with textContent only.
(function () {
  const TZ = window.DISPLAY_TZ || "America/Denver";
  const ABBR = window.DISPLAY_TZ_ABBR || "MT";
  const fmtT = new Intl.DateTimeFormat("en-US", { timeZone: TZ, hour: "numeric", minute: "2-digit" });
  const fmtD = new Intl.DateTimeFormat("en-US", { timeZone: TZ, month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
  const fmtClock = new Intl.DateTimeFormat("en-US", { timeZone: TZ, weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit", second: "2-digit" });

  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = String(text);
    return e;
  }
  function time(iso) { return iso ? fmtT.format(new Date(iso)) + " " + ABBR : "—"; }
  function dateTime(iso) { return iso ? fmtD.format(new Date(iso)) + " " + ABBR : "never"; }
  function rel(iso) {
    if (!iso) return "no activity yet";
    const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
    if (s < 60) return "just now";
    if (s < 3600) return Math.round(s / 60) + " min ago";
    if (s < 86400) return Math.round(s / 3600) + " h ago";
    return Math.round(s / 86400) + " d ago";
  }
  async function fetchFeed() {
    const url = (window.FEED_URL || "status.json") + (String(window.FEED_URL).includes("?") ? "&" : "?") + "t=" + Math.floor(Date.now() / 60000);
    const r = await fetch(url, { cache: "no-store", credentials: "omit" });
    if (!r.ok) throw new Error("feed HTTP " + r.status);
    const f = await r.json();
    if (!f || f.schema !== 1 || !Array.isArray(f.bots)) throw new Error("bad feed");
    return f;
  }
  function clock(node) {
    const tick = () => { node.textContent = fmtClock.format(new Date()) + " " + ABBR; };
    tick(); setInterval(tick, 1000);
  }
  function staleBanner(feed, node) {
    const age = (Date.now() - new Date(feed.generatedAt).getTime()) / 60000;
    const stale = age > (window.STALE_MINUTES || 75);
    node.hidden = !stale;
    if (stale) node.textContent = "Feed is " + Math.round(age) + " min old — the refresh may be paused.";
  }
  window.BotMap = { el, time, dateTime, rel, fetchFeed, clock, staleBanner, TZ, ABBR };
})();
