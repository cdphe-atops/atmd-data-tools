/* Lightweight Leaflet map + bidirectional table/tab filter for explorer.md */
(function () {
  "use strict";

  const LEAFLET_CSS = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
  const LEAFLET_JS = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
  const LEAFLET_CSS_SRI = "sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=";
  const LEAFLET_JS_SRI = "sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=";

  const STYLES = {
    fixed: { color: "#00796b", fillColor: "#009688", fillOpacity: 0.88, radius: 7, weight: 2 },
    hb21_route: { color: "#3949ab", fillColor: "#5c6bc0", fillOpacity: 0.18, radius: 6, weight: 2 },
    campaign: { color: "#d97706", fillColor: "#f59e0b", fillOpacity: 0.18, radius: 6, weight: 2 },
  };

  let leafletCssPromise = null;
  let leafletJsPromise = null;
  let activeMap = null;

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function loadLeafletCss() {
    const existing = document.querySelector('link[data-atmd-leaflet="css"]');
    if (existing) {
      if (existing.dataset.loaded === "true" || Boolean(existing.sheet)) {
        return Promise.resolve();
      }
      if (leafletCssPromise) return leafletCssPromise;
    }

    leafletCssPromise = new Promise((resolve, reject) => {
      const link = existing || document.createElement("link");
      if (!existing) {
        link.rel = "stylesheet";
        link.href = LEAFLET_CSS;
        link.integrity = LEAFLET_CSS_SRI;
        link.crossOrigin = "";
        link.dataset.atmdLeaflet = "css";
      }

      link.addEventListener(
        "load",
        () => {
          link.dataset.loaded = "true";
          resolve();
        },
        { once: true }
      );
      link.addEventListener(
        "error",
        () => {
          leafletCssPromise = null;
          link.remove();
          reject(new Error("Failed to load Leaflet CSS from CDN."));
        },
        { once: true }
      );

      if (!existing) {
        document.head.appendChild(link);
      }
    });

    return leafletCssPromise;
  }

  function loadLeafletJs() {
    if (window.L) return Promise.resolve(window.L);
    if (leafletJsPromise) return leafletJsPromise;

    leafletJsPromise = new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = LEAFLET_JS;
      script.integrity = LEAFLET_JS_SRI;
      script.crossOrigin = "";
      script.onload = () => resolve(window.L);
      script.onerror = () => {
        leafletJsPromise = null;
        reject(new Error("Failed to load Leaflet JS from CDN."));
      };
      document.head.appendChild(script);
    });

    return leafletJsPromise;
  }

  function loadLeaflet() {
    return Promise.all([loadLeafletCss(), loadLeafletJs()]).then(([, L]) => L);
  }

  function extractRowCode(row) {
    const firstCell = row.cells && row.cells[0];
    if (!firstCell) return "";
    const raw = firstCell.textContent.trim().replace(/^`+|`+$/g, "").replace(/^"+|"+$/g, "");
    return raw === "None" ? "" : raw;
  }

  function buildPopupHtml(loc) {
    const codeDisplay = loc.code ? `"${escapeHtml(loc.code)}"` : "None";
    const assetsHtml = (loc.assets || [])
      .map((a) => `<code>${escapeHtml(a)}</code>`)
      .join(", ");
    const coordsText =
      loc.map_display === "area" && loc.bbox
        ? `bbox: (${loc.bbox.map((v) => Number(v).toFixed(4)).join(", ")})`
        : `${Number(loc.lat).toFixed(4)}, ${Number(loc.lon).toFixed(4)}`;

    const colocatedHtml =
      loc.colocated_with && loc.colocated_with.length
        ? `<div class="atmd-popup-colocated">Colocated with: ${loc.colocated_with
            .map(
              (c) =>
                `<button type="button" class="atmd-popup-link" data-focus-code="${escapeHtml(c)}">"${escapeHtml(c)}"</button>`
            )
            .join(", ")}</div>`
        : "";

    const filterBtn = loc.code
      ? `<button type="button" class="atmd-popup-btn" data-filter-code="${escapeHtml(loc.code)}">Filter tables to ${codeDisplay}</button>`
      : "";

    return `
      <div class="atmd-popup">
        <div class="atmd-popup-title">${escapeHtml(loc.name)}</div>
        <div class="atmd-popup-sub">${escapeHtml(loc.county)} County &middot; <code>${escapeHtml((loc.programs || []).join(", "))}</code></div>
        <div class="atmd-popup-row"><strong>Filter:</strong> <code>monitoring_location=${codeDisplay}</code></div>
        <div class="atmd-popup-row"><strong>Coords:</strong> <code>${escapeHtml(coordsText)}</code></div>
        <div class="atmd-popup-row"><strong>Dates:</strong> <code>${escapeHtml(loc.date_coverage)}</code></div>
        <div class="atmd-popup-row"><strong>Assets:</strong> ${assetsHtml || "—"}</div>
        ${colocatedHtml}
        ${filterBtn}
      </div>
    `;
  }

  function initExplorer() {
    const root = document.getElementById("atmd-catalog-explorer");
    const mapEl = document.getElementById("atmd-catalog-map");
    const dataEl = document.getElementById("atmd-catalog-data");
    const filterInput = document.getElementById("atmd-catalog-filter");
    const clearBtn = document.getElementById("atmd-catalog-clear");
    const statusEl = document.getElementById("atmd-catalog-status");

    if (!root || !mapEl || !dataEl || root.dataset.initialized === "true") {
      return;
    }
    root.dataset.initialized = "true";

    if (activeMap) {
      try {
        activeMap.remove();
      } catch (_err) {
        /* ignore stale instance cleanup */
      }
      activeMap = null;
    }

    let catalog = { assets: {}, locations: [] };
    try {
      catalog = JSON.parse(dataEl.textContent || "{}");
    } catch (_err) {
      return;
    }

    const locationsByCode = {};
    (catalog.locations || []).forEach((loc) => {
      locationsByCode[loc.code] = loc;
    });

    // Classify Markdown tables on this page by their first header cell
    const assetRows = [];
    const locationRows = [];
    const locationTabSets = new Set();

    document.querySelectorAll(".md-typeset table").forEach((table) => {
      const firstTh = table.querySelector("thead th");
      if (!firstTh) return;
      const thText = firstTh.textContent || "";
      const isAssetTable = thText.includes("asset");
      const isLocationTable = thText.includes("monitoring_location");
      if (!isAssetTable && !isLocationTable) return;

      const tabBlock = table.closest(".tabbed-block");
      const tabSet = table.closest(".tabbed-set");
      if (isLocationTable && tabSet) {
        locationTabSets.add(tabSet);
      }

      table.querySelectorAll("tbody tr").forEach((tr) => {
        const code = extractRowCode(tr);
        const meta = isAssetTable ? (catalog.assets || {})[code] : locationsByCode[code];
        const haystack = ((meta && meta.search ? meta.search : "") + " " + tr.textContent).toLowerCase();
        const item = { tr, code, haystack, tabBlock, tabSet };
        if (isAssetTable) {
          assetRows.push(item);
        } else {
          locationRows.push(item);
        }
      });
    });

    const mapLayersByCode = {};
    let defaultBounds = null;

    function applyFilter() {
      const rawQuery = (filterInput ? filterInput.value : "").trim();
      const tokens = rawQuery.toLowerCase().split(/\s+/).filter(Boolean);
      const matchesTokens = (haystack) => tokens.every((tok) => haystack.includes(tok));

      if (clearBtn) {
        clearBtn.hidden = tokens.length === 0;
      }

      let visibleAssetCount = 0;
      assetRows.forEach((item) => {
        const show = tokens.length === 0 || matchesTokens(item.haystack);
        item.tr.hidden = !show;
        if (show) visibleAssetCount += 1;
      });

      const matchedLocationCodes = new Set();
      (catalog.locations || []).forEach((loc) => {
        if (tokens.length === 0 || matchesTokens((loc.search || "").toLowerCase())) {
          matchedLocationCodes.add(loc.code);
        }
      });

      locationRows.forEach((item) => {
        const show = tokens.length === 0 || matchedLocationCodes.has(item.code) || matchesTokens(item.haystack);
        item.tr.hidden = !show;
        if (show) matchedLocationCodes.add(item.code);
      });

      // Update location tab match badges and auto-switch if active tab has 0 matches
      locationTabSets.forEach((tabSet) => {
        const labels = Array.from(tabSet.querySelectorAll(":scope > .tabbed-labels > label"));
        const blocks = Array.from(tabSet.querySelectorAll(":scope > .tabbed-content > .tabbed-block"));
        const inputs = Array.from(tabSet.querySelectorAll(":scope > input[type='radio']"));

        let activeIndex = inputs.findIndex((inp) => inp.checked);
        let firstMatchIndex = -1;
        const counts = blocks.map((block, idx) => {
          const rowsInBlock = locationRows.filter((r) => r.tabBlock === block);
          if (rowsInBlock.length === 0) return null;
          const count = rowsInBlock.filter((r) => !r.tr.hidden).length;
          if (count > 0 && firstMatchIndex === -1) firstMatchIndex = idx;
          return count;
        });

        labels.forEach((label, idx) => {
          let badge = label.querySelector(".atmd-tab-badge");
          if (tokens.length === 0 || counts[idx] === null) {
            if (badge) badge.remove();
          } else {
            if (!badge) {
              badge = document.createElement("span");
              badge.className = "atmd-tab-badge";
              label.appendChild(badge);
            }
            badge.textContent = String(counts[idx]);
          }
        });

        if (
          tokens.length > 0 &&
          activeIndex >= 0 &&
          counts[activeIndex] === 0 &&
          firstMatchIndex >= 0 &&
          labels[firstMatchIndex]
        ) {
          labels[firstMatchIndex].click();
        }
      });

      // Sync Leaflet map layers
      if (activeMap && window.L) {
        Object.keys(mapLayersByCode).forEach((code) => {
          const entry = mapLayersByCode[code];
          const show = tokens.length === 0 || matchedLocationCodes.has(code);
          entry.layers.forEach((layer) => {
            if (show && !activeMap.hasLayer(layer)) {
              layer.addTo(activeMap);
            } else if (!show && activeMap.hasLayer(layer)) {
              activeMap.removeLayer(layer);
            }
          });
        });
      }

      const totalAssets = assetRows.length;
      const totalLocations = (catalog.locations || []).length;
      if (statusEl) {
        statusEl.textContent =
          tokens.length === 0
            ? `${totalAssets} assets · ${totalLocations} locations`
            : `${visibleAssetCount} of ${totalAssets} assets · ${matchedLocationCodes.size} of ${totalLocations} locations`;
      }
    }

    if (filterInput) {
      filterInput.addEventListener("input", applyFilter);
    }
    if (clearBtn) {
      clearBtn.addEventListener("click", () => {
        if (filterInput) {
          filterInput.value = "";
          filterInput.focus();
        }
        applyFilter();
      });
    }

    applyFilter();

    loadLeaflet()
      .then((L) => {
        if (!document.body.contains(mapEl)) return;

        const map = L.map(mapEl, { scrollWheelZoom: false });
        map.attributionControl.setPrefix("Leaflet");
        activeMap = map;

        L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
          maxZoom: 18,
          attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
        }).addTo(map);

        const boundsPoints = [];

        (catalog.locations || []).forEach((loc) => {
          if (loc.map_display === "none" || loc.lat === null || loc.lon === null) return;

          const style = STYLES[loc.category] || STYLES.fixed;
          const layers = [];
          const popupHtml = buildPopupHtml(loc);

          if (loc.map_display === "area" && Array.isArray(loc.bbox)) {
            const rectBounds = [
              [loc.bbox[1], loc.bbox[0]],
              [loc.bbox[3], loc.bbox[2]],
            ];
            const rect = L.rectangle(rectBounds, {
              color: style.color,
              fillColor: style.fillColor,
              fillOpacity: style.fillOpacity,
              weight: 2,
              dashArray: "5, 4",
            }).bindPopup(popupHtml);
            rect.addTo(map);
            layers.push(rect);
            boundsPoints.push(rectBounds[0], rectBounds[1]);
          }

          const markerLat = loc.plot_lat !== null ? loc.plot_lat : loc.lat;
          const markerLon = loc.plot_lon !== null ? loc.plot_lon : loc.lon;
          const marker = L.circleMarker([markerLat, markerLon], {
            radius: style.radius,
            color: "#ffffff",
            weight: style.weight,
            fillColor: style.color,
            fillOpacity: 0.92,
          })
            .bindTooltip(`${loc.name} (${loc.code})`, { direction: "top", offset: [0, -6] })
            .bindPopup(popupHtml);

          marker.addTo(map);
          layers.push(marker);
          boundsPoints.push([markerLat, markerLon]);

          mapLayersByCode[loc.code] = { layers, marker };
        });

        defaultBounds =
          boundsPoints.length > 0
            ? L.latLngBounds(boundsPoints).pad(0.08)
            : L.latLngBounds([36.99, -109.06], [41.0, -102.04]);
        map.fitBounds(defaultBounds);

        requestAnimationFrame(() => {
          if (activeMap === map && document.body.contains(mapEl)) {
            map.invalidateSize(false);
            map.fitBounds(defaultBounds);
          }
        });

        // Add lightweight Reset View control
        const ResetControl = L.Control.extend({
          options: { position: "topright" },
          onAdd: function () {
            const btn = L.DomUtil.create("button", "atmd-map-reset");
            btn.type = "button";
            btn.textContent = "Reset view";
            btn.title = "Zoom to all visible Colorado sites";
            L.DomEvent.on(btn, "click", (ev) => {
              L.DomEvent.stopPropagation(ev);
              const activePts = [];
              Object.keys(mapLayersByCode).forEach((code) => {
                const entry = mapLayersByCode[code];
                if (map.hasLayer(entry.marker)) {
                  activePts.push(entry.marker.getLatLng());
                }
              });
              map.fitBounds(
                activePts.length > 0 ? L.latLngBounds(activePts).pad(0.12) : defaultBounds
              );
            });
            return btn;
          },
        });
        map.addControl(new ResetControl());

        // Wire popup interactive buttons (colocated site jump + table filter)
        mapEl.addEventListener("click", (ev) => {
          const target = ev.target;
          if (!(target instanceof HTMLElement)) return;

          const focusCode = target.getAttribute("data-focus-code");
          if (focusCode && mapLayersByCode[focusCode]) {
            ev.preventDefault();
            mapLayersByCode[focusCode].marker.openPopup();
            return;
          }

          const filterCode = target.getAttribute("data-filter-code");
          if (filterCode && filterInput) {
            ev.preventDefault();
            filterInput.value = filterCode;
            applyFilter();
          }
        });

        applyFilter();
      })
      .catch((err) => {
        console.error("[atmd-catalog] Map initialization failed:", err);
        mapEl.innerHTML =
          '<p class="atmd-map-fallback">Interactive map unavailable offline — use the filter box and tables below.</p>';
      });
  }

  if (typeof window.document$ !== "undefined" && window.document$.subscribe) {
    window.document$.subscribe(() => initExplorer());
  } else if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initExplorer);
  } else {
    initExplorer();
  }
})();
