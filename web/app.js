/* BrainMatcher — Interactive Student, PhD & Faculty Discovery App */
(function () {
  const DATA = window.BRAINMATCHER_DATA || [];

  const state = {
    query: "",
    category: "ALL",
    field: "ALL",
    university: "ALL",
    broadTag: "",
    specificTag: "",
    onlyWithPapers: false,
    sortBy: "papers",
    visibleCount: 36,
  };

  // Pre-build search index string per person for instant filtering
  const INDEXED = DATA.map((item, idx) => {
    const paperText = (item.p || [])
      .map((pp) => `${pp.t || ""} ${pp.a || ""} ${(pp.b || []).join(" ")} ${(pp.s || []).join(" ")}`)
      .join(" ");
    const blob = `${item.n} ${item.u} ${item.f} ${item.c} ${item.r} ${item.sp} ${(item.bt || []).join(" ")} ${(item.st || []).join(" ")} ${paperText}`.toLowerCase();
    return { ...item, _idx: idx, _blob: blob };
  });

  // Elements
  const elGrid = document.getElementById("cards-grid");
  const elCount = document.getElementById("results-count");
  const elActiveFilters = document.getElementById("active-filters");
  const elLoadMoreWrap = document.getElementById("load-more-wrap");
  const elLoadMoreBtn = document.getElementById("btn-load-more");
  const elSearch = document.getElementById("search-input");
  const elUniSelect = document.getElementById("university-select");
  const elSpecificInput = document.getElementById("specific-tag-input");
  const elOnlyPapers = document.getElementById("only-papers-checkbox");
  const elSort = document.getElementById("sort-select");
  const elTopicCloud = document.getElementById("broad-tag-cloud");
  const elReset = document.getElementById("btn-reset-filters");
  const elHeaderStats = document.getElementById("header-stats");

  // Drawer elements
  const elBackdrop = document.getElementById("drawer-backdrop");
  const elDrawer = document.getElementById("detail-drawer");
  const elDrawerTitle = document.getElementById("drawer-title");
  const elDrawerSubtitle = document.getElementById("drawer-subtitle");
  const elDrawerBody = document.getElementById("drawer-body");
  const elDrawerClose = document.getElementById("drawer-close");

  function esc(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function initMetadata() {
    const totalPeople = INDEXED.length;
    const totalPhds = INDEXED.filter((x) => x.c === "PhD").length;
    const totalPapers = INDEXED.reduce((acc, x) => acc + (x.pc || 0), 0);
    elHeaderStats.innerHTML = `
      <span><strong>${totalPeople.toLocaleString()}</strong> Profiles</span>
      <span><strong>${totalPhds.toLocaleString()}</strong> PhD Students</span>
      <span><strong>${totalPapers.toLocaleString()}</strong> Tagged Papers</span>
    `;

    // Populate University dropdown
    const uniCounts = {};
    INDEXED.forEach((x) => {
      uniCounts[x.u] = (uniCounts[x.u] || 0) + 1;
    });
    Object.keys(uniCounts)
      .sort()
      .forEach((u) => {
        const opt = document.createElement("option");
        opt.value = u;
        opt.textContent = `${u} (${uniCounts[u]})`;
        elUniSelect.appendChild(opt);
      });

    // Populate Broad Topic Tags cloud
    const tagCounts = {};
    INDEXED.forEach((x) => {
      (x.bt || []).forEach((t) => {
        tagCounts[t] = (tagCounts[t] || 0) + 1;
      });
    });
    const topTags = Object.entries(tagCounts).sort((a, b) => b[1] - a[1]);
    elTopicCloud.innerHTML = topTags
      .map(
        ([t, c]) =>
          `<button type="button" class="topic-chip" data-broad="${esc(t)}">${esc(t)} (${c})</button>`
      )
      .join("");
  }

  function getFiltered() {
    const q = state.query.trim().toLowerCase();
    const specQ = state.specificTag.trim().toLowerCase();

    let list = INDEXED.filter((x) => {
      if (state.category !== "ALL" && x.c !== state.category) return false;
      if (state.field !== "ALL" && x.f !== state.field) return false;
      if (state.university !== "ALL" && x.u !== state.university) return false;
      if (state.onlyWithPapers && !(x.pc > 0)) return false;
      if (state.broadTag && !(x.bt || []).includes(state.broadTag)) return false;
      if (specQ) {
        const hasSpec =
          (x.st || []).some((t) => t.toLowerCase().includes(specQ)) ||
          (x.p || []).some((pp) => (pp.s || []).some((t) => t.toLowerCase().includes(specQ)));
        if (!hasSpec) return false;
      }
      if (q) {
        const terms = q.split(/\s+/).filter(Boolean);
        for (const term of terms) {
          if (!x._blob.includes(term)) return false;
        }
      }
      return true;
    });

    if (state.sortBy === "papers") {
      list.sort((a, b) => (b.pc || 0) - (a.pc || 0) || a.n.localeCompare(b.n));
    } else if (state.sortBy === "name") {
      list.sort((a, b) => a.n.localeCompare(b.n));
    } else if (state.sortBy === "university") {
      list.sort((a, b) => a.u.localeCompare(b.u) || a.n.localeCompare(b.n));
    }
    return list;
  }

  function renderActivePills() {
    const pills = [];
    if (state.category !== "ALL") pills.push({ label: `Role: ${state.category}`, clear: () => setCategory("ALL") });
    if (state.field !== "ALL") pills.push({ label: `Field: ${state.field}`, clear: () => setField("ALL") });
    if (state.university !== "ALL") pills.push({ label: state.university, clear: () => { state.university = "ALL"; elUniSelect.value = "ALL"; render(); } });
    if (state.broadTag) pills.push({ label: `Topic: ${state.broadTag}`, clear: () => setBroadTag("") });
    if (state.specificTag) pills.push({ label: `Specific: ${state.specificTag}`, clear: () => { state.specificTag = ""; elSpecificInput.value = ""; render(); } });
    if (state.onlyWithPapers) pills.push({ label: "Has Papers", clear: () => { state.onlyWithPapers = false; elOnlyPapers.checked = false; render(); } });

    elActiveFilters.innerHTML = "";
    pills.forEach((p) => {
      const span = document.createElement("span");
      span.className = "active-pill";
      span.innerHTML = `${esc(p.label)} <button type="button" aria-label="Remove filter">&times;</button>`;
      span.querySelector("button").addEventListener("click", p.clear);
      elActiveFilters.appendChild(span);
    });
  }

  function badgeClass(cat) {
    if (cat === "PhD") return "badge-phd";
    if (cat === "Researcher") return "badge-researcher";
    return "badge-faculty";
  }

  function render() {
    const filtered = getFiltered();
    renderActivePills();

    elCount.innerHTML = `Showing <strong>${Math.min(state.visibleCount, filtered.length).toLocaleString()}</strong> of <strong>${filtered.length.toLocaleString()}</strong> matching profiles`;

    if (filtered.length === 0) {
      elGrid.innerHTML = `
        <div class="empty-state" style="grid-column: 1 / -1;">
          <p style="margin: 0 0 8px; font-weight: 600; color: var(--ink-primary);">No matching profiles found</p>
          <p style="margin: 0;">Try clearing one of your active filters or broadening your search terms.</p>
        </div>
      `;
      elLoadMoreWrap.style.display = "none";
      return;
    }

    const slice = filtered.slice(0, state.visibleCount);
    elGrid.innerHTML = slice
      .map((item) => {
        const fieldClass = item.f === "Law" ? "badge-law" : "badge-cs";
        const broadHtml = (item.bt || [])
          .slice(0, 3)
          .map((t) => `<button type="button" class="tag-broad" data-broad-click="${esc(t)}">${esc(t)}</button>`)
          .join("");
        const specHtml = (item.st || [])
          .slice(0, 4)
          .map((t) => `<button type="button" class="tag-specific" data-spec-click="${esc(t)}">${esc(t)}</button>`)
          .join("");

        const btnLabel =
          item.pc > 0
            ? `View ${item.pc} Paper${item.pc === 1 ? "" : "s"} & Tags`
            : "View Profile Details";

        return `
          <article class="person-card">
            <div class="card-top">
              <h2 class="person-name">${esc(item.n)}</h2>
              <div class="badges-row">
                <span class="badge ${badgeClass(item.c)}">${esc(item.c)}</span>
                <span class="badge ${fieldClass}">${esc(item.f)}</span>
              </div>
            </div>
            <div>
              <div class="person-uni">${esc(item.u)}</div>
              <div class="person-role">${esc(item.r)}</div>
            </div>
            <div class="person-specialty">${esc(item.sp)}</div>
            ${broadHtml ? `<div class="tags-section">${broadHtml}</div>` : ""}
            ${specHtml ? `<div class="tags-section">${specHtml}</div>` : ""}
            <div class="card-footer">
              <button type="button" class="btn-papers ${item.pc > 0 ? "" : "secondary"}" data-open-idx="${item._idx}">
                ${esc(btnLabel)}
              </button>
              ${item.url ? `<a class="ext-link" href="${esc(item.url)}" target="_blank" rel="noopener">University Page &nearr;</a>` : ""}
            </div>
          </article>
        `;
      })
      .join("");

    if (filtered.length > state.visibleCount) {
      elLoadMoreWrap.style.display = "block";
      elLoadMoreBtn.textContent = `Load more (${(filtered.length - state.visibleCount).toLocaleString()} remaining)`;
    } else {
      elLoadMoreWrap.style.display = "none";
    }
  }

  function openDrawer(idx) {
    const item = INDEXED[idx];
    if (!item) return;

    elDrawerTitle.textContent = item.n;
    elDrawerSubtitle.textContent = `${item.r} · ${item.u} (${item.f})`;

    const links = [];
    if (item.url) links.push(`<a class="ext-link" href="${esc(item.url)}" target="_blank" rel="noopener">University Directory Page &nearr;</a>`);
    if (item.o) links.push(`<a class="ext-link" href="https://orcid.org/${esc(item.o)}" target="_blank" rel="noopener">ORCID: ${esc(item.o)} &nearr;</a>`);

    const papersHtml =
      item.p && item.p.length > 0
        ? item.p
            .map(
              (pp) => `
            <div class="paper-item">
              <h4 class="paper-title">
                ${pp.u ? `<a href="${esc(pp.u)}" target="_blank" rel="noopener">${esc(pp.t)}</a>` : esc(pp.t)}
              </h4>
              <div class="paper-meta">
                ${[pp.y, pp.v].filter(Boolean).map(esc).join(" · ") || "Published Work"}
              </div>
              ${pp.a ? `<p class="paper-abstract">${esc(pp.a)}</p>` : `<p class="paper-abstract" style="font-style:italic;">Abstract not publicly indexed — no tags assumed.</p>`}
              ${
                pp.b && pp.b.length > 0
                  ? `<div class="paper-tag-row">
                <span class="paper-tag-label">Broad Tags</span>
                <div class="tags-section">
                  ${pp.b.map((t) => `<button type="button" class="tag-broad" data-drawer-broad="${esc(t)}">${esc(t)}</button>`).join("")}
                </div>
              </div>`
                  : ""
              }
              ${
                pp.s && pp.s.length > 0
                  ? `<div class="paper-tag-row">
                <span class="paper-tag-label">Specific Tags</span>
                <div class="tags-section">
                  ${pp.s.map((t) => `<button type="button" class="tag-specific" data-drawer-spec="${esc(t)}">${esc(t)}</button>`).join("")}
                </div>
              </div>`
                  : ""
              }
            </div>
          `
            )
            .join("")
        : `<p style="color: var(--ink-muted); font-size: 14px;">No published papers indexed via ORCID/Crossref yet for this profile. Many early-stage PhD students have not yet published DOI-indexed papers.</p>`;

    elDrawerBody.innerHTML = `
      <div style="display:flex; gap:14px; flex-wrap:wrap; margin-bottom:14px;">
        <span class="badge ${badgeClass(item.c)}">${esc(item.c)}</span>
        <span class="badge ${item.f === "Law" ? "badge-law" : "badge-cs"}">${esc(item.f)}</span>
        ${links.join(" ")}
      </div>
      <div class="drawer-section-title">Specialty &amp; Thesis Focus</div>
      <p style="margin:0; font-size:14.5px;">${esc(item.sp)}</p>
      <div class="drawer-section-title">Published Papers (${item.pc || 0})</div>
      ${papersHtml}
    `;

    elBackdrop.classList.add("open");
    elDrawer.classList.add("open");
    elDrawer.setAttribute("aria-hidden", "false");
  }

  function closeDrawer() {
    elBackdrop.classList.remove("open");
    elDrawer.classList.remove("open");
    elDrawer.setAttribute("aria-hidden", "true");
  }

  function setCategory(val) {
    state.category = val;
    state.visibleCount = 36;
    document.querySelectorAll("[data-category]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.category === val);
    });
    render();
  }

  function setField(val) {
    state.field = val;
    state.visibleCount = 36;
    document.querySelectorAll("[data-field]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.field === val);
    });
    render();
  }

  function setBroadTag(val) {
    state.broadTag = state.broadTag === val ? "" : val;
    state.visibleCount = 36;
    document.querySelectorAll("[data-broad]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.broad === state.broadTag);
    });
    render();
  }

  // Event Listeners
  document.querySelectorAll("[data-category]").forEach((btn) => {
    btn.addEventListener("click", () => setCategory(btn.dataset.category));
  });

  document.querySelectorAll("[data-field]").forEach((btn) => {
    btn.addEventListener("click", () => setField(btn.dataset.field));
  });

  elTopicCloud.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-broad]");
    if (btn) setBroadTag(btn.dataset.broad);
  });

  let searchTimer = null;
  elSearch.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.query = elSearch.value;
      state.visibleCount = 36;
      render();
    }, 120);
  });

  elUniSelect.addEventListener("change", () => {
    state.university = elUniSelect.value;
    state.visibleCount = 36;
    render();
  });

  elSpecificInput.addEventListener("input", () => {
    state.specificTag = elSpecificInput.value;
    state.visibleCount = 36;
    render();
  });

  elOnlyPapers.addEventListener("change", () => {
    state.onlyWithPapers = elOnlyPapers.checked;
    state.visibleCount = 36;
    render();
  });

  elSort.addEventListener("change", () => {
    state.sortBy = elSort.value;
    render();
  });

  elLoadMoreBtn.addEventListener("click", () => {
    state.visibleCount += 36;
    render();
  });

  elReset.addEventListener("click", () => {
    state.query = "";
    state.category = "ALL";
    state.field = "ALL";
    state.university = "ALL";
    state.broadTag = "";
    state.specificTag = "";
    state.onlyWithPapers = false;
    state.visibleCount = 36;
    elSearch.value = "";
    elUniSelect.value = "ALL";
    elSpecificInput.value = "";
    elOnlyPapers.checked = false;
    setCategory("ALL");
    setField("ALL");
    document.querySelectorAll("[data-broad]").forEach((b) => b.classList.remove("active"));
    render();
  });

  // Delegated card clicks
  elGrid.addEventListener("click", (e) => {
    const openBtn = e.target.closest("[data-open-idx]");
    if (openBtn) {
      openDrawer(Number(openBtn.dataset.openIdx));
      return;
    }
    const bTag = e.target.closest("[data-broad-click]");
    if (bTag) {
      setBroadTag(bTag.dataset.broadClick);
      return;
    }
    const sTag = e.target.closest("[data-spec-click]");
    if (sTag) {
      state.specificTag = sTag.dataset.specClick;
      elSpecificInput.value = state.specificTag;
      state.visibleCount = 36;
      render();
    }
  });

  // Delegated drawer tag clicks
  elDrawerBody.addEventListener("click", (e) => {
    const bTag = e.target.closest("[data-drawer-broad]");
    if (bTag) {
      closeDrawer();
      state.broadTag = "";
      setBroadTag(bTag.dataset.drawerBroad);
      return;
    }
    const sTag = e.target.closest("[data-drawer-spec]");
    if (sTag) {
      closeDrawer();
      state.specificTag = sTag.dataset.drawerSpec;
      elSpecificInput.value = state.specificTag;
      state.visibleCount = 36;
      render();
    }
  });

  elDrawerClose.addEventListener("click", closeDrawer);
  elBackdrop.addEventListener("click", closeDrawer);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeDrawer();
  });

  initMetadata();
  render();
})();
