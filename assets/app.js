/* CareerPulse — static front end. Data lives in /data/*.json and is refreshed by the daily scan. */
(() => {
  "use strict";

  const main = document.getElementById("main");
  const PAGE = 30;
  const FUNCTIONS = ["Engineering & IT", "Sales & Business Development", "Marketing & Content", "Product & Analysis",
    "Design & Media", "HR & Recruitment", "Finance, Legal & Admin", "Operations & Support"];
  const TYPE_LABEL = { job: "Job", internship: "Internship", apprenticeship: "Apprenticeship" };
  const FEED_LABEL = { live: "Live feed", link: "Portal link", site: "Park website", planned: "Coming soon" };
  const EMP_TYPE = { listed: "Listed", govt: "Govt / PSU", foreign: "Foreign parent", private: "Private", startup: "Startup", nonprofit: "Non-profit / co-op" };
  const S = { opps: [], clusters: [], sectors: [], log: null, generated: null, saved: new Set(), shown: PAGE };

  // ---------- utilities ----------
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const today = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date());
  const dayDiff = (a, b) => Math.round((Date.parse(a) - Date.parse(b)) / 86400000);
  const fmtDate = (iso, withYear) => {
    if (!iso) return "";
    const d = new Date(iso + "T00:00:00");
    return d.toLocaleDateString("en-IN", withYear ? { day: "numeric", month: "short", year: "numeric" } : { day: "numeric", month: "short" });
  };
  const fmtStamp = (iso) => {
    if (!iso) return "—";
    const d = new Date(iso);
    if (isNaN(d)) return iso;
    return d.toLocaleString("en-IN", { timeZone: "Asia/Kolkata", day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" }) + " IST";
  };
  const store = {
    get() { try { return JSON.parse(localStorage.getItem("cp_saved") || "[]"); } catch { return []; } },
    set(list) { try { localStorage.setItem("cp_saved", JSON.stringify(list)); } catch { /* storage unavailable */ } },
  };
  const live = () => S.opps.filter((o) => !o.deadline || o.deadline >= today);
  const clusterName = (id) => (S.clusters.find((c) => c.id === id) || {}).name || id;
  const sectorName = (id) => (S.sectors.find((s) => s.id === id) || {}).name || id;

  function parseHash() {
    const raw = location.hash.replace(/^#\/?/, "");
    const [path, qs] = raw.split("?");
    const parts = path.split("/").filter(Boolean);
    return { parts, params: new URLSearchParams(qs || "") };
  }
  function setParams(base, params) {
    const qs = params.toString();
    history.replaceState(null, "", `#/${base}${qs ? "?" + qs : ""}`);
  }

  // ---------- rendering pieces ----------
  function dueBadge(o) {
    if (!o.deadline) return `<span class="due none">No closing date listed</span>`;
    const d = dayDiff(o.deadline, today);
    if (d <= 0) return `<span class="due red">Closes today</span>`;
    if (d === 1) return `<span class="due red">Closes tomorrow</span>`;
    if (d <= 7) return `<span class="due amber">Closes in ${d} days</span>`;
    return `<span class="due green">Closes ${fmtDate(o.deadline, d > 300)}</span>`;
  }

  const saveIcon = `<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M6 3h12a1 1 0 0 1 1 1v17l-7-4-7 4V4a1 1 0 0 1 1-1z"/></svg>`;

  function card(o) {
    const saved = S.saved.has(o.id);
    const tags = [`<span class="tag ${o.type}">${TYPE_LABEL[o.type] || o.type}</span>`];
    if (o.level === "fresher" && o.type === "job") tags.push(`<span class="tag fresher">Fresher-friendly</span>`);
    if (o.level === "experienced") tags.push(`<span class="tag">Experienced</span>`);
    if (o.cluster) tags.push(`<a class="tag cluster" href="#/cluster/${esc(o.cluster)}">${esc(clusterName(o.cluster))}</a>`);
    (o.sectors || []).forEach((s) => tags.push(`<a class="tag sector" href="#/sector/${esc(s)}">${esc(sectorName(s))}</a>`));
    tags.push(`<span class="tag">${esc(o.function)}</span>`);
    const extra = [o.qualification && `Eligibility: ${o.qualification}`, o.stipend && `Stipend: ${o.stipend}`, o.notes].filter(Boolean);
    return `<li class="card">
      <button class="save" type="button" data-save="${esc(o.id)}" aria-pressed="${saved}" aria-label="${saved ? "Remove from saved" : "Save"}: ${esc(o.title)}">${saveIcon}</button>
      <h3><a href="${esc(o.source_url)}" target="_blank" rel="noopener">${esc(o.title)}</a></h3>
      <p class="employer">${esc(o.employer)}</p>
      <div class="meta">${tags.join("")}</div>
      ${o.location ? `<p class="where">${esc(o.location)}${o.posted ? ` · Posted ${fmtDate(o.posted)}` : ""}</p>` : ""}
      ${extra.length ? `<p class="note">${extra.map(esc).join(" · ")}</p>` : ""}
      <div class="foot">
        <div>${dueBadge(o)}<div class="verified">Checked ${fmtDate(o.last_verified)} · ${esc(o.source_name || "")}</div></div>
        <a class="apply" href="${esc(o.apply_url || o.source_url)}" target="_blank" rel="noopener">Apply on source ↗</a>
      </div>
    </li>`;
  }

  function cardsOrEmpty(list, emptyHtml) {
    return list.length ? `<ul class="cards">${list.map(card).join("")}</ul>` : emptyHtml;
  }

  // ---------- views ----------
  function viewHome() {
    const L = live();
    const interns = L.filter((o) => o.type !== "job");
    const soon = L.filter((o) => o.deadline && dayDiff(o.deadline, today) <= 7).sort((a, b) => a.deadline.localeCompare(b.deadline));
    const fresh = interns.slice().sort((a, b) => (b.posted || "").localeCompare(a.posted || ""));
    const roster = S.sectors.reduce((n, s) => n + s.employers.length, 0);
    main.innerHTML = `
      <section class="hero">
        <div>
          <div class="eyebrow"><span class="dot"></span>Free · No login · Refreshed daily</div>
          <h1>Opportunities <em>beyond</em> the usual job portals.</h1>
          <p class="lede">Live jobs, internships and apprenticeships from Kerala's IT clusters and ${S.sectors.length} specialist sectors, taken from official sources and linked straight to the original notice.</p>
          <form class="searchbar" role="search" id="home-search">
            <label class="sr" for="hq">Search opportunities</label>
            <input id="hq" type="search" placeholder="Try “intern”, “SEO”, “Python”, “Kochi”…" autocomplete="off">
            <button class="btn" type="submit">Search</button>
          </form>
          <div class="chips">
            <a class="chip" href="#/internships">Internships & apprenticeships</a>
            <a class="chip" href="#/all?level=fresher">Fresher-friendly</a>
            <a class="chip" href="#/all?within=7">Closing this week</a>
            <a class="chip" href="#/cluster/infopark">Infopark</a>
            <a class="chip" href="#/sector/rail-metro">Rail & metro</a>
          </div>
        </div>
        <div class="stats">
          <div class="stat dark"><div class="n">${L.length}</div><div class="l">open opportunities</div></div>
          <div class="stat"><div class="n">${interns.length}</div><div class="l">internships & apprenticeships</div></div>
          <div class="stat"><div class="n">${roster}</div><div class="l">specialist employers tracked</div></div>
          <div class="stat"><div class="n">${S.clusters.length}</div><div class="l">clusters & parks covered</div></div>
        </div>
      </section>

      <section class="section">
        <div class="section-head"><h2>Closing this week</h2><a href="#/all?within=7&sort=deadline">See all ${soon.length} →</a></div>
        ${cardsOrEmpty(soon.slice(0, 6), `<div class="empty">Nothing closes in the next seven days.</div>`)}
      </section>

      <section class="section">
        <div class="section-head"><h2>Internships & apprenticeships</h2><a href="#/internships">See all ${interns.length} →</a></div>
        ${cardsOrEmpty(fresh.slice(0, 6), `<div class="empty">No open internships right now — check back after tomorrow's scan.</div>`)}
      </section>

      <section class="section">
        <div class="section-head"><h2>Explore by cluster</h2><p>Where do you want to work?</p></div>
        <div class="tiles">${S.clusters.map(clusterTile).join("")}</div>
      </section>

      <section class="section">
        <div class="section-head"><h2>Explore by sector</h2><p>Which industry interests you?</p></div>
        <div class="tiles">${S.sectors.map(sectorTile).join("")}</div>
      </section>`;
    document.getElementById("home-search").addEventListener("submit", (e) => {
      e.preventDefault();
      const q = document.getElementById("hq").value.trim();
      location.hash = `#/all${q ? "?q=" + encodeURIComponent(q) : ""}`;
    });
  }

  function clusterTile(c) {
    const n = live().filter((o) => o.cluster === c.id).length;
    const feed = FEED_LABEL[c.feed] || c.feed;
    return `<a class="tile" href="#/cluster/${esc(c.id)}">
      <span class="feed ${esc(c.feed)}">${feed}</span>
      <h3>${esc(c.name)}</h3>
      <div class="sub">${esc(c.campuses)}</div>
      <div class="count"><span><b>${c.feed === "live" ? n : "—"}</b>open listings</span></div>
    </a>`;
  }

  function sectorTile(s) {
    const n = live().filter((o) => (o.sectors || []).includes(s.id)).length;
    const kl = s.employers.filter((e) => e.kerala).length;
    return `<a class="tile" href="#/sector/${esc(s.id)}">
      <h3>${esc(s.name)}</h3>
      <p class="blurb">${esc(s.blurb)}</p>
      <div class="count"><span><b>${n}</b>open now</span><span><b>${s.employers.length}</b>employers</span>${kl ? `<span><b>${kl}</b>in Kerala</span>` : ""}</div>
    </a>`;
  }

  // Generic filterable list. base = route segment used to rewrite the hash.
  function viewList({ base, title, intro, preset = {}, lockCluster, lockSector, crumb }) {
    const { params } = parseHash();
    const f = {
      q: params.get("q") || "",
      where: lockCluster || params.get("where") || "",
      sector: lockSector || params.get("sector") || "",
      fn: params.get("fn") || "",
      level: params.get("level") || "",
      within: params.get("within") || "",
      sort: params.get("sort") || "deadline",
    };
    S.shown = PAGE;
    const opt = (v, label, cur) => `<option value="${esc(v)}"${v === cur ? " selected" : ""}>${esc(label)}</option>`;
    main.innerHTML = `
      <div class="page-head">${crumb || ""}<h1>${esc(title)}</h1>${intro ? `<p>${intro}</p>` : ""}</div>
      <form class="toolbar" id="filters" onsubmit="return false">
        <div class="q"><label class="sr" for="f-q">Search</label><input id="f-q" type="search" placeholder="Search title, employer or place" value="${esc(f.q)}"></div>
        ${lockCluster ? "" : `<div><label class="sr" for="f-where">Cluster</label><select id="f-where">${opt("", "All sources", f.where)}${S.clusters.filter((c) => c.feed === "live").map((c) => opt(c.id, c.name, f.where)).join("")}${opt("sectors", "Specialist sectors only", f.where)}</select></div>`}
        ${lockSector ? "" : `<div><label class="sr" for="f-sector">Sector</label><select id="f-sector">${opt("", "Any sector", f.sector)}${S.sectors.map((s) => opt(s.id, s.name, f.sector)).join("")}</select></div>`}
        <div><label class="sr" for="f-fn">Function</label><select id="f-fn">${opt("", "Any function", f.fn)}${FUNCTIONS.map((x) => opt(x, x, f.fn)).join("")}</select></div>
        <div><label class="sr" for="f-level">Experience</label><select id="f-level">${opt("", "Any experience", f.level)}${opt("fresher", "Fresher-friendly", f.level)}${opt("experienced", "Experienced", f.level)}</select></div>
        <div><label class="sr" for="f-within">Closing</label><select id="f-within">${opt("", "Any closing date", f.within)}${opt("3", "Closing in 3 days", f.within)}${opt("7", "Closing in 7 days", f.within)}${opt("30", "Closing in 30 days", f.within)}</select></div>
      </form>
      <div class="resultbar"><span id="count"></span>
        <label>Sort <select id="f-sort">${opt("deadline", "Closing soonest", f.sort)}${opt("posted", "Newest first", f.sort)}</select></label>
      </div>
      <div id="results"></div>`;

    const run = () => {
      const q = f.q.toLowerCase().trim();
      let list = live().filter((o) => {
        if (preset.types && !preset.types.includes(o.type)) return false;
        if (preset.saved && !S.saved.has(o.id)) return false;
        if (f.where === "sectors" && !(o.sectors || []).length) return false;
        if (f.where && f.where !== "sectors" && o.cluster !== f.where) return false;
        if (f.sector && !(o.sectors || []).includes(f.sector)) return false;
        if (f.fn && o.function !== f.fn) return false;
        if (f.level === "fresher" && o.level !== "fresher") return false;
        if (f.level === "experienced" && o.level !== "experienced") return false;
        if (f.within && (!o.deadline || dayDiff(o.deadline, today) > +f.within)) return false;
        if (q && !`${o.title} ${o.employer} ${o.location} ${o.function}`.toLowerCase().includes(q)) return false;
        return true;
      });
      list.sort(f.sort === "posted"
        ? (a, b) => (b.posted || "").localeCompare(a.posted || "") || a.title.localeCompare(b.title)
        : (a, b) => (a.deadline || "9999").localeCompare(b.deadline || "9999") || a.title.localeCompare(b.title));
      document.getElementById("count").textContent = `${list.length} open ${list.length === 1 ? "opportunity" : "opportunities"}`;
      const shown = list.slice(0, S.shown);
      const emptyMsg = preset.saved
        ? `<div class="empty"><h3>Nothing saved yet</h3><p>Tap the bookmark on any listing to keep it here. Saved items stay on this device.</p></div>`
        : `<div class="empty"><h3>No open listings match</h3><p>Try clearing a filter${lockSector ? ", or browse this sector's employer directory below" : ""}.</p></div>`;
      document.getElementById("results").innerHTML = cardsOrEmpty(shown, emptyMsg) +
        (list.length > shown.length ? `<div class="more"><button class="btn ghost" id="more" type="button">Show ${Math.min(PAGE, list.length - shown.length)} more</button></div>` : "");
      const more = document.getElementById("more");
      if (more) more.addEventListener("click", () => { S.shown += PAGE; run(); });
      const p = new URLSearchParams();
      ["q", "where", "sector", "fn", "level", "within"].forEach((k) => {
        if (f[k] && !(k === "where" && lockCluster) && !(k === "sector" && lockSector)) p.set(k, f[k]);
      });
      if (f.sort !== "deadline") p.set("sort", f.sort);
      setParams(base, p);
    };

    const bind = (id, key, ev = "change") => {
      const el = document.getElementById(id);
      if (el) el.addEventListener(ev, () => { f[key] = el.value; S.shown = PAGE; run(); });
    };
    bind("f-q", "q", "input"); bind("f-where", "where"); bind("f-sector", "sector"); bind("f-fn", "fn");
    bind("f-level", "level"); bind("f-within", "within"); bind("f-sort", "sort");
    run();
  }

  function viewClusters() {
    main.innerHTML = `
      <div class="page-head"><h1>Clusters</h1><p>Geographic employment ecosystems — Kerala's IT parks and startup network. Choose where you want to work.</p></div>
      <div class="tiles">${S.clusters.map((c) => `
        <a class="tile" href="#/cluster/${esc(c.id)}">
          <span class="feed ${esc(c.feed)}">${FEED_LABEL[c.feed] || esc(c.feed)}</span>
          <h3>${esc(c.name)}</h3><div class="sub">${esc(c.campuses)} · ${esc(c.region)}</div>
          <p class="blurb">${esc(c.blurb)}</p>
          <div class="count"><span><b>${c.feed === "live" ? live().filter((o) => o.cluster === c.id).length : "—"}</b>open listings</span></div>
        </a>`).join("")}</div>`;
  }

  function viewCluster(id) {
    const c = S.clusters.find((x) => x.id === id);
    if (!c) return notFound();
    const crumb = `<a class="crumb" href="#/clusters">← All clusters</a>`;
    if (c.feed !== "live") {
      const head = { link: "Open the official portal", site: "Look up the companies here", planned: "Feed coming soon" }[c.feed] || "";
      const btn = c.portal
        ? `<a class="btn" href="${esc(c.portal)}" target="_blank" rel="noopener">Go to ${esc(c.name)} jobs ↗</a>`
        : c.website ? `<a class="btn" href="${esc(c.website)}" target="_blank" rel="noopener">Visit ${esc(c.name)} website ↗</a>` : "";
      main.innerHTML = `<div class="page-head">${crumb}<h1>${esc(c.name)}</h1><p>${esc(c.campuses)} · ${esc(c.region)}</p></div>
        <div class="empty"><h3>${head}</h3>
        <p>${esc(c.blurb)}</p>
        ${btn ? `<p>${btn}</p>` : ""}</div>`;
      return;
    }
    viewList({ base: `cluster/${id}`, title: c.name, crumb, lockCluster: id,
      intro: `${esc(c.campuses)}. ${esc(c.blurb)} <a href="${esc(c.portal)}" target="_blank" rel="noopener">Official portal ↗</a>` });
  }

  function viewSectors() {
    const roster = S.sectors.reduce((n, s) => n + s.employers.length, 0);
    main.innerHTML = `
      <div class="page-head"><h1>Specialist sectors</h1><p>Industrial ecosystems that conventional job portals under-serve. Each sector tracks ${Math.min(...S.sectors.map((s) => s.employers.length))} to ${Math.max(...S.sectors.map((s) => s.employers.length))} employers — ${roster} in total — and lists openings found on their official career pages.</p></div>
      <div class="tiles">${S.sectors.map(sectorTile).join("")}</div>`;
  }

  function viewSector(id) {
    const s = S.sectors.find((x) => x.id === id);
    if (!s) return notFound();
    const cov = (S.log?.sector_coverage || []).find((c) => c.sector === id);
    viewList({ base: `sector/${id}`, title: s.name, lockSector: id,
      crumb: `<a class="crumb" href="#/sectors">← All sectors</a>`,
      intro: `${esc(s.blurb)}${cov ? ` Last scan checked ${cov.checked} of ${cov.roster} employers.` : ""}` });
    const dir = document.createElement("section");
    dir.className = "section";
    const listed = s.employers.filter((e) => e.type === "listed").length;
    const listing = (e) => e.type === "listed" ? e.listing : `${EMP_TYPE[e.type] || ""}${/abroad/.test(e.listing || "") ? ` · ${e.listing.replace(/^Parent listed abroad \(/, "").replace(/\)$/, "")}` : ""}`;
    const link = (e) => (e.careers_url || e.url)
      ? `<a href="${esc(e.careers_url || e.url)}" target="_blank" rel="noopener">${e.careers_url ? "Careers page" : "Website"} ↗</a>`
      : `<span class="nolink" title="${esc(e.note || "")}">Not found</span>`;
    dir.innerHTML = `
      <div class="section-head"><h2>Employer directory</h2><p>${s.employers.length} employers${listed ? ` · ${listed} listed on NSE/BSE` : ""} · official websites</p></div>
      <div class="tablewrap"><table class="dir">
        <thead><tr><th class="num">#</th><th>Employer</th><th>Listing</th><th>Base</th><th>Careers</th></tr></thead>
        <tbody>${s.employers.map((e, i) => `<tr>
          <td class="num">${i + 1}</td>
          <td>${esc(e.name)}${e.kerala ? `<span class="kl">Kerala</span>` : ""}</td>
          <td class="lst">${esc(listing(e))}</td>
          <td>${esc(e.base)}</td>
          <td>${link(e)}</td>
        </tr>`).join("")}</tbody>
      </table></div>`;
    main.appendChild(dir);
  }

  function viewCoverage() {
    const log = S.log || { sources: [], sector_coverage: [] };
    const checkedTotal = log.sector_coverage.reduce((n, c) => n + c.checked, 0);
    const rosterTotal = log.sector_coverage.reduce((n, c) => n + c.roster, 0);
    const srcRows = log.sources.flatMap((src) => (src.sources_checked || []).map((sc) => `<tr>
        <td>${esc(sc.name)}</td>
        <td>${src.cluster ? esc(clusterName(src.cluster)) : esc(sectorName(src.sector))}</td>
        <td><span class="status ${esc(sc.status)}">${esc({ ok: "Read", "no-openings": "No open notices", "js-only": "JavaScript portal", unreachable: "Unreachable" }[sc.status] || sc.status)}</span></td>
        <td>${sc.openings_found ?? ""}</td>
        <td><a href="${esc(sc.url)}" target="_blank" rel="noopener">Open ↗</a></td></tr>`)).join("");
    main.innerHTML = `
      <div class="page-head"><h1>Scan coverage</h1>
        <p>What the latest scan actually checked. Targets are shown next to results so gaps are visible rather than hidden.</p></div>
      <div class="stats" style="grid-template-columns:repeat(auto-fit,minmax(180px,1fr));">
        <div class="stat dark"><div class="n">${log.live_total ?? live().length}</div><div class="l">open opportunities</div></div>
        <div class="stat"><div class="n">${checkedTotal}<span style="font-size:18px;color:var(--muted)"> / ${rosterTotal}</span></div><div class="l">sector employers checked</div></div>
        <div class="stat"><div class="n">${log.expired_dropped ?? 0}</div><div class="l">expired listings removed</div></div>
        <div class="stat"><div class="n" style="font-size:18px;line-height:1.3">${esc(fmtStamp(log.generated_at))}</div><div class="l">last refresh</div></div>
      </div>
      <section class="section">
        <div class="section-head"><h2>Sector coverage</h2><p>Target: every listed employer, every day</p></div>
        <div class="tablewrap"><table class="dir"><thead><tr><th>Sector</th><th>Employers checked</th><th></th><th>Open now</th></tr></thead><tbody>
        ${log.sector_coverage.map((c) => {
          const pct = Math.min(100, Math.round((c.checked / c.target) * 100));
          return `<tr><td><a href="#/sector/${esc(c.sector)}">${esc(c.name)}</a></td><td>${c.checked} / ${c.target}</td>
            <td><div class="bar ${pct < 100 ? "short" : ""}"><span style="width:${pct}%"></span></div></td><td>${c.live}</td></tr>`;
        }).join("")}
        </tbody></table></div>
      </section>
      <section class="section">
        <div class="section-head"><h2>Sources read in the last scan</h2></div>
        <div class="tablewrap"><table class="dir"><thead><tr><th>Source</th><th>Covers</th><th>Result</th><th>Found</th><th></th></tr></thead><tbody>${srcRows}</tbody></table></div>
      </section>
      <section class="section prose">
        <h2>How the scan works</h2>
        <ul>
          <li>Every morning a scheduled scan reads the cluster portals and the careers pages of each sector's employers, and records only openings it can see on an official page.</li>
          <li>Each listing keeps its source link, posting date, closing date and the date it was last checked. Listings disappear automatically after their closing date.</li>
          <li>Technopark and Cyberpark publish jobs through JavaScript pages that can't yet be read automatically, so CareerPulse links to them directly for now.</li>
          <li>When a scan can't reach an employer, the shortfall is shown above instead of being counted as checked.</li>
        </ul>
      </section>`;
  }

  function viewAbout() {
    main.innerHTML = `<div class="page-head"><h1>About CareerPulse</h1></div>
      <div class="prose">
        <p>CareerPulse is a free employment-opportunity search engine for organised industrial ecosystems. It brings together two kinds of discovery:</p>
        <ul>
          <li><strong>Clusters</strong> — where you want to work: Infopark, Technopark, Cyberpark and Kerala's startup network.</li>
          <li><strong>Specialist sectors</strong> — which industry you want: defence, aerospace, space, maritime, semiconductors, renewables, rail and metro, electric mobility, biotech, logistics, global capability centres, robotics, incubators and accelerators, venture capital, social enterprises, digital and creative firms, EdTech, sustainability, family business, tourism and hospitality, with 7 to 25 employers tracked in each, every one with a working careers page.</li>
        </ul>
        <h2>Ground rules</h2>
        <ul>
          <li>Only openings visible on an official source are listed, each with a link to the original notice.</li>
          <li>No registration, no fees, no advertising. Saved listings stay in your browser.</li>
          <li>Always confirm eligibility, dates and any fees on the source page. Be wary of anyone who asks for money to process a job application.</li>
        </ul>
        <h2>Spotted a problem?</h2>
        <p>Report a broken link, an expired listing or an employer we should track on <a href="https://github.com/cgeorgejoseph/careerpulse/issues" rel="noopener">GitHub</a>.</p>
      </div>`;
  }

  function notFound() {
    main.innerHTML = `<div class="empty"><h3>Page not found</h3><p><a href="#/">Back to home</a></p></div>`;
  }

  // ---------- router ----------
  function route() {
    const { parts } = parseHash();
    const [a, b] = parts;
    document.querySelectorAll("[data-nav]").forEach((n) => {
      const key = n.dataset.nav;
      const on = (key === "home" && !a) || key === a || (key === "clusters" && a === "cluster") || (key === "sectors" && a === "sector");
      n.classList.toggle("active", on);
      if (on) n.setAttribute("aria-current", "page"); else n.removeAttribute("aria-current");
    });
    if (!a) viewHome();
    else if (a === "jobs") viewList({ base: "jobs", title: "Jobs", preset: { types: ["job"] }, intro: "Full-time and contract roles from cluster portals and specialist employers." });
    else if (a === "internships") viewList({ base: "internships", title: "Internships & apprenticeships", preset: { types: ["internship", "apprenticeship"] }, intro: "Internships, apprenticeships and on-the-job training. Check stipend and any training fee on the source before applying." });
    else if (a === "all") viewList({ base: "all", title: "All opportunities" });
    else if (a === "saved") viewList({ base: "saved", title: "Saved", preset: { saved: true }, intro: "Saved on this device only." });
    else if (a === "clusters") viewClusters();
    else if (a === "cluster" && b) viewCluster(b);
    else if (a === "sectors") viewSectors();
    else if (a === "sector" && b) viewSector(b);
    else if (a === "coverage") viewCoverage();
    else if (a === "about") viewAbout();
    else notFound();
    if (!/[?]/.test(location.hash)) window.scrollTo(0, 0);
  }

  function updateSavedCount() {
    document.getElementById("saved-count").textContent = S.saved.size;
  }

  main.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-save]");
    if (!btn) return;
    const id = btn.dataset.save;
    if (S.saved.has(id)) S.saved.delete(id); else S.saved.add(id);
    store.set([...S.saved]);
    const on = S.saved.has(id);
    btn.setAttribute("aria-pressed", on);
    btn.setAttribute("aria-label", (on ? "Remove from saved" : "Save") + btn.getAttribute("aria-label").replace(/^[^:]*/, ""));
    updateSavedCount();
  });

  async function init() {
    try {
      const get = (p) => fetch(p, { cache: "no-cache" }).then((r) => { if (!r.ok) throw new Error(p); return r.json(); });
      const [opps, clusters, sectors, log] = await Promise.all([
        get("data/opportunities.json"), get("data/clusters.json"), get("data/sectors.json"), get("data/scan-log.json").catch(() => null),
      ]);
      S.opps = opps.opportunities || [];
      S.generated = opps.generated_at;
      S.clusters = clusters.clusters || [];
      S.sectors = sectors.sectors || [];
      S.log = log;
      const ids = new Set(S.opps.map((o) => o.id));
      S.saved = new Set(store.get().filter((id) => ids.has(id)));
      updateSavedCount();
      document.getElementById("footer-refresh").textContent = `Last refreshed ${fmtStamp(S.generated)}.`;
      window.addEventListener("hashchange", route);
      route();
    } catch (err) {
      main.innerHTML = `<div class="empty"><h3>Couldn't load listings</h3><p>Please refresh the page. If this keeps happening, <a href="https://github.com/cgeorgejoseph/careerpulse/issues">let us know</a>.</p></div>`;
      console.error(err);
    }
  }

  init();
})();
