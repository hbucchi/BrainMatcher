/* BrainMatcher — Interactive Student, PhD & Faculty Discovery App */
(function () {
  const DATA = window.BRAINMATCHER_DATA || [];

  const state = {
    query: "",
    category: "ALL",
    field: "ALL",
    universities: new Set(),
    broadTags: new Set(),
    specificTags: new Set(),
    tagMatchMode: "ANY", // "ANY" or "ALL"
    onlyWithPapers: false,
    sortBy: "papers",
    visibleCount: 36,
  };

  // Pre-build search index and tag sets per person for instant filtering
  const INDEXED = DATA.map((item, idx) => {
    const allBroad = new Set(item.bt || []);
    const allSpecific = new Set(item.st || []);
    const paperText = (item.p || [])
      .map((pp) => {
        (pp.b || []).forEach((t) => allBroad.add(t));
        (pp.s || []).forEach((t) => allSpecific.add(t));
        return `${pp.t || ""} ${pp.a || ""} ${(pp.b || []).join(" ")} ${(pp.s || []).join(" ")}`;
      })
      .join(" ");
    const blob = `${item.n} ${item.u} ${item.f} ${item.c} ${item.r} ${item.sp} ${(item.bt || []).join(" ")} ${(item.st || []).join(" ")} ${paperText}`.toLowerCase();
    return {
      ...item,
      _idx: idx,
      _blob: blob,
      _broadSet: allBroad,
      _specSet: allSpecific,
    };
  });

  // Elements
  const elGrid = document.getElementById("cards-grid");
  const elCount = document.getElementById("results-count");
  const elActiveFilters = document.getElementById("active-filters");
  const elLoadMoreWrap = document.getElementById("load-more-wrap");
  const elLoadMoreBtn = document.getElementById("btn-load-more");
  const elSearch = document.getElementById("search-input");
  const elOnlyPapers = document.getElementById("only-papers-checkbox");
  const elSort = document.getElementById("sort-select");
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

  // Reusable Searchable Multi-Select Dropdown
  const openDropdowns = new Set();

  function createMultiSelect({ containerId, placeholder, pluralLabel, searchPlaceholder, options, selectedSet, onChange }) {
    const wrap = document.getElementById(containerId);
    let filterText = "";

    wrap.innerHTML = `
      <button type="button" class="ms-trigger" aria-haspopup="listbox" aria-expanded="false">
        <span class="ms-trigger-text">${esc(placeholder)}</span>
        <svg class="ms-chevron" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <polyline points="6 9 12 15 18 9"></polyline>
        </svg>
      </button>
      <div class="ms-menu" role="listbox" aria-multiselectable="true">
        <div class="ms-search-box">
          <input type="text" class="ms-search-input" placeholder="${esc(searchPlaceholder)}" autocomplete="off" />
          <button type="button" class="ms-clear-btn">Clear</button>
        </div>
        <div class="ms-options"></div>
      </div>
    `;

    const trigger = wrap.querySelector(".ms-trigger");
    const triggerText = wrap.querySelector(".ms-trigger-text");
    const searchInput = wrap.querySelector(".ms-search-input");
    const clearBtn = wrap.querySelector(".ms-clear-btn");
    const optionsEl = wrap.querySelector(".ms-options");

    function updateTriggerLabel() {
      const n = selectedSet.size;
      if (n === 0) {
        triggerText.textContent = placeholder;
        triggerText.classList.remove("has-selection");
      } else if (n === 1) {
        triggerText.textContent = Array.from(selectedSet)[0];
        triggerText.classList.add("has-selection");
      } else {
        triggerText.textContent = `${n} ${pluralLabel} selected`;
        triggerText.classList.add("has-selection");
      }
    }

    function renderOptions() {
      const q = filterText.trim().toLowerCase();
      // Show selected items first, then filtered options (cap DOM at 150 for huge specific-tag lists)
      const matched = options.filter(([val]) => !q || val.toLowerCase().includes(q));
      const sorted = matched.sort((a, b) => {
        const as = selectedSet.has(a[0]) ? 0 : 1;
        const bs = selectedSet.has(b[0]) ? 0 : 1;
        if (as !== bs) return as - bs;
        return b[1] - a[1] || a[0].localeCompare(b[0]);
      });
      const shown = sorted.slice(0, 150);

      if (shown.length === 0) {
        optionsEl.innerHTML = `<div class="ms-empty">No matching options</div>`;
        return;
      }

      optionsEl.innerHTML = shown
        .map(([val, count]) => {
          const checked = selectedSet.has(val) ? "checked" : "";
          return `
            <label class="ms-option" title="${esc(val)}">
              <input type="checkbox" value="${esc(val)}" ${checked} />
              <span class="ms-option-label">${esc(val)}</span>
              <span class="ms-option-count">${count}</span>
            </label>
          `;
        })
        .join("");

      if (sorted.length > 150) {
        optionsEl.insertAdjacentHTML(
          "beforeend",
          `<div class="ms-empty">Type to search ${(sorted.length - 150).toLocaleString()} more...</div>`
        );
      }
    }

    function close() {
      wrap.classList.remove("open");
      trigger.setAttribute("aria-expanded", "false");
      openDropdowns.delete(api);
    }

    function open() {
      openDropdowns.forEach((other) => {
        if (other !== api) other.close();
      });
      wrap.classList.add("open");
      trigger.setAttribute("aria-expanded", "true");
      openDropdowns.add(api);
      renderOptions();
      searchInput.focus();
    }

    trigger.addEventListener("click", (e) => {
      e.stopPropagation();
      if (wrap.classList.contains("open")) close();
      else open();
    });

    wrap.addEventListener("click", (e) => e.stopPropagation());

    searchInput.addEventListener("input", () => {
      filterText = searchInput.value;
      renderOptions();
    });

    clearBtn.addEventListener("click", () => {
      selectedSet.clear();
      filterText = "";
      searchInput.value = "";
      updateTriggerLabel();
      renderOptions();
      onChange();
    });

    optionsEl.addEventListener("change", (e) => {
      const cb = e.target;
      if (cb.type !== "checkbox") return;
      if (cb.checked) selectedSet.add(cb.value);
      else selectedSet.delete(cb.value);
      updateTriggerLabel();
      onChange();
    });

    const api = {
      refresh() {
        updateTriggerLabel();
        if (wrap.classList.contains("open")) renderOptions();
      },
      close,
    };

    updateTriggerLabel();
    return api;
  }

  document.addEventListener("click", () => {
    openDropdowns.forEach((dd) => dd.close());
  });

  let msUni, msBroad, msSpecific;

  function initMetadata() {
    const totalPeople = INDEXED.length;
    const totalPhds = INDEXED.filter((x) => x.c === "PhD").length;
    const totalPapers = INDEXED.reduce((acc, x) => acc + (x.pc || 0), 0);
    elHeaderStats.innerHTML = `
      <span><strong>${totalPeople.toLocaleString()}</strong> Profiles</span>
      <span><strong>${totalPhds.toLocaleString()}</strong> PhD Students</span>
      <span><strong>${totalPapers.toLocaleString()}</strong> Papers</span>
    `;

    // Counts for Universities, Broad Tags, Specific Tags
    const uniCounts = {};
    const broadCounts = {};
    const specCounts = {};

    INDEXED.forEach((x) => {
      uniCounts[x.u] = (uniCounts[x.u] || 0) + 1;
      x._broadSet.forEach((t) => {
        broadCounts[t] = (broadCounts[t] || 0) + 1;
      });
      x._specSet.forEach((t) => {
        specCounts[t] = (specCounts[t] || 0) + 1;
      });
    });

    const uniOpts = Object.entries(uniCounts).sort((a, b) => a[0].localeCompare(b[0]));
    const broadOpts = Object.entries(broadCounts).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
    const specOpts = Object.entries(specCounts).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));

    msUni = createMultiSelect({
      containerId: "ms-university",
      placeholder: "All 12 Irish Universities",
      pluralLabel: "universities",
      searchPlaceholder: "Filter universities...",
      options: uniOpts,
      selectedSet: state.universities,
      onChange: () => {
        state.visibleCount = 36;
        render();
      },
    });

    msBroad = createMultiSelect({
      containerId: "ms-broad",
      placeholder: "Any broad topic",
      pluralLabel: "broad topics",
      searchPlaceholder: "Search broad topics...",
      options: broadOpts,
      selectedSet: state.broadTags,
      onChange: () => {
        state.visibleCount = 36;
        render();
      },
    });

    msSpecific = createMultiSelect({
      containerId: "ms-specific",
      placeholder: "Any specific tag",
      pluralLabel: "specific tags",
      searchPlaceholder: "Search specific paper tags...",
      options: specOpts,
      selectedSet: state.specificTags,
      onChange: () => {
        state.visibleCount = 36;
        render();
      },
    });
  }

  function matchesTagSet(itemSet, selectedSet, mode) {
    if (selectedSet.size === 0) return true;
    const arr = Array.from(selectedSet);
    if (mode === "ALL") {
      return arr.every((t) => itemSet.has(t));
    }
    return arr.some((t) => itemSet.has(t));
  }

  function getFiltered() {
    const q = state.query.trim().toLowerCase();

    let list = INDEXED.filter((x) => {
      if (state.category !== "ALL" && x.c !== state.category) return false;
      if (state.field !== "ALL" && x.f !== state.field) return false;
      if (state.universities.size > 0 && !state.universities.has(x.u)) return false;
      if (state.onlyWithPapers && !(x.pc > 0)) return false;
      if (!matchesTagSet(x._broadSet, state.broadTags, state.tagMatchMode)) return false;
      if (!matchesTagSet(x._specSet, state.specificTags, state.tagMatchMode)) return false;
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

    state.universities.forEach((u) => {
      pills.push({
        label: u,
        clear: () => {
          state.universities.delete(u);
          msUni.refresh();
          render();
        },
      });
    });

    state.broadTags.forEach((t) => {
      pills.push({
        label: `Topic: ${t}`,
        clear: () => {
          state.broadTags.delete(t);
          msBroad.refresh();
          render();
        },
      });
    });

    state.specificTags.forEach((t) => {
      pills.push({
        label: `Tag: ${t}`,
        clear: () => {
          state.specificTags.delete(t);
          msSpecific.refresh();
          render();
        },
      });
    });

    if (state.onlyWithPapers) {
      pills.push({
        label: "Has Papers",
        clear: () => {
          state.onlyWithPapers = false;
          elOnlyPapers.checked = false;
          render();
        },
      });
    }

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
          <p style="margin: 0;">Try removing one of your active filters or switching Multi-tag match to "Any".</p>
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

  function toggleBroadTag(val) {
    if (state.broadTags.has(val)) state.broadTags.delete(val);
    else state.broadTags.add(val);
    state.visibleCount = 36;
    msBroad.refresh();
    render();
  }

  function toggleSpecificTag(val) {
    if (state.specificTags.has(val)) state.specificTags.delete(val);
    else state.specificTags.add(val);
    state.visibleCount = 36;
    msSpecific.refresh();
    render();
  }

  // Event Listeners
  document.querySelectorAll("[data-category]").forEach((btn) => {
    btn.addEventListener("click", () => setCategory(btn.dataset.category));
  });

  document.querySelectorAll("[data-field]").forEach((btn) => {
    btn.addEventListener("click", () => setField(btn.dataset.field));
  });

  document.querySelectorAll("[data-tag-mode]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.tagMatchMode = btn.dataset.tagMode;
      document.querySelectorAll("[data-tag-mode]").forEach((b) => {
        b.classList.toggle("active", b.dataset.tagMode === state.tagMatchMode);
      });
      state.visibleCount = 36;
      render();
    });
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
    state.universities.clear();
    state.broadTags.clear();
    state.specificTags.clear();
    state.tagMatchMode = "ANY";
    state.onlyWithPapers = false;
    state.visibleCount = 36;
    elSearch.value = "";
    elOnlyPapers.checked = false;
    document.querySelectorAll("[data-tag-mode]").forEach((b) => {
      b.classList.toggle("active", b.dataset.tagMode === "ANY");
    });
    msUni.refresh();
    msBroad.refresh();
    msSpecific.refresh();
    setCategory("ALL");
    setField("ALL");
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
      toggleBroadTag(bTag.dataset.broadClick);
      return;
    }
    const sTag = e.target.closest("[data-spec-click]");
    if (sTag) {
      toggleSpecificTag(sTag.dataset.specClick);
    }
  });

  // Delegated drawer tag clicks
  elDrawerBody.addEventListener("click", (e) => {
    const bTag = e.target.closest("[data-drawer-broad]");
    if (bTag) {
      closeDrawer();
      toggleBroadTag(bTag.dataset.drawerBroad);
      return;
    }
    const sTag = e.target.closest("[data-drawer-spec]");
    if (sTag) {
      closeDrawer();
      toggleSpecificTag(sTag.dataset.drawerSpec);
    }
  });

  elDrawerClose.addEventListener("click", closeDrawer);
  elBackdrop.addEventListener("click", closeDrawer);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeDrawer();
      openDropdowns.forEach((dd) => dd.close());
    }
  });

  initMetadata();
  render();
})();
