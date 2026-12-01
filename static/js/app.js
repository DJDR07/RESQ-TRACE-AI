"use strict";

(() => {
  const MAX_BYTES = 5 * 1024 * 1024;
  const ALLOWED_MIME_TYPES = new Set(["image/jpeg", "image/png"]);

  const sidebar = document.getElementById("sidebar-nav");
  const mobileMenuBtn = document.getElementById("mobile-menu-btn");
  const navButtons = Array.from(document.querySelectorAll(".nav-button"));
  const panels = Array.from(document.querySelectorAll(".module-panel"));
  const jumpButtons = Array.from(document.querySelectorAll("[data-jump-panel]"));

  const healthDot = document.getElementById("sidebar-health-dot");
  const healthText = document.getElementById("sidebar-health-text");
  const mcHealthStatus = document.getElementById("mc-health-status");
  const mcHealthDetail = document.getElementById("mc-health-detail");
  const refreshHealthBtn = document.getElementById("refresh-health-btn");

  const uploadForm = document.getElementById("upload-form");
  const fileInput = document.getElementById("evidence-file-input");
  const dropzone = document.getElementById("dropzone");
  const selectedFileName = document.getElementById("selected-file-name");
  const uploadSubmitBtn = document.getElementById("upload-submit-btn");
  const analyzeImageBtn = document.getElementById("analyze-image-btn");
  const clearPreviewBtn = document.getElementById("clear-preview-btn");
  const uploadStatus = document.getElementById("upload-status");

  const analysisSection = document.getElementById("analysis-results-section");
  const analysisBadge = document.getElementById("analysis-badge");
  const noticeScopeText = document.getElementById("notice-scope-text");
  const noticeHumanText = document.getElementById("notice-human-text");

  const anaFormatBadge = document.getElementById("ana-format-badge");
  const anaDimensionsVal = document.getElementById("ana-dimensions-val");
  const anaDimensionsSub = document.getElementById("ana-dimensions-sub");
  const anaDimensionsMeaning = document.getElementById("ana-dimensions-meaning");
  const anaDimensionsLimit = document.getElementById("ana-dimensions-limit");

  const anaBrightnessBadge = document.getElementById("ana-brightness-badge");
  const anaBrightnessVal = document.getElementById("ana-brightness-val");
  const anaBrightnessMeter = document.getElementById("ana-brightness-meter");
  const anaBrightnessSub = document.getElementById("ana-brightness-sub");
  const anaBrightnessMeaning = document.getElementById("ana-brightness-meaning");
  const anaBrightnessLimit = document.getElementById("ana-brightness-limit");

  const anaContrastBadge = document.getElementById("ana-contrast-badge");
  const anaContrastVal = document.getElementById("ana-contrast-val");
  const anaContrastMeter = document.getElementById("ana-contrast-meter");
  const anaContrastSub = document.getElementById("ana-contrast-sub");
  const anaContrastMeaning = document.getElementById("ana-contrast-meaning");
  const anaContrastLimit = document.getElementById("ana-contrast-limit");

  const anaSharpnessBadge = document.getElementById("ana-sharpness-badge");
  const anaSharpnessVal = document.getElementById("ana-sharpness-val");
  const anaSharpnessSub = document.getElementById("ana-sharpness-sub");
  const anaSharpnessMeaning = document.getElementById("ana-sharpness-meaning");
  const anaSharpnessLimit = document.getElementById("ana-sharpness-limit");

  const anaEdgeBadge = document.getElementById("ana-edge-badge");
  const anaEdgeVal = document.getElementById("ana-edge-val");
  const anaEdgeMeter = document.getElementById("ana-edge-meter");
  const anaEdgeSub = document.getElementById("ana-edge-sub");
  const anaEdgeMeaning = document.getElementById("ana-edge-meaning");
  const anaEdgeLimit = document.getElementById("ana-edge-limit");

  const anaColorsList = document.getElementById("ana-colors-list");
  const anaColorsMeaning = document.getElementById("ana-colors-meaning");
  const anaColorsLimit = document.getElementById("ana-colors-limit");

  const previewImg = document.getElementById("image-preview");
  const previewPlaceholder = document.getElementById("preview-placeholder");
  const previewBadge = document.getElementById("preview-badge");

  const metaFormat = document.getElementById("meta-format");
  const metaDimensions = document.getElementById("meta-dimensions");
  const metaSize = document.getElementById("meta-size");
  const metaMode = document.getElementById("meta-mode");
  const metaHash = document.getElementById("meta-hash");
  const metaAi = document.getElementById("meta-ai");

  let activeObjectUrl = null;
  let stagedFilename = null;

  // Geospatial Intelligence controls
  const geoDistrictSelect = document.getElementById("geo-district-select");
  const geoFacilityFilter = document.getElementById("geo-facility-filter");
  const geoBoundaryBadge = document.getElementById("geo-boundary-badge");
  const geoIncludeDemo = document.getElementById("geo-include-demo");
  const geoDistrictHazard = document.getElementById("geo-district-hazard");
  const geoMapEl = document.getElementById("odisha-map");
  const geoMapStatus = document.getElementById("geo-map-status");
  const geoLayerToggles = document.getElementById("geo-layer-toggles");
  const geoEvidenceCount = document.getElementById("geo-evidence-count");
  const geoEvidenceTbody = document.getElementById("geo-evidence-tbody");

  const geoLocateBtn = document.getElementById("geo-locate-btn");
  const locStatusBadge = document.getElementById("loc-status-badge");
  const locSourceLabel = document.getElementById("loc-source-label");
  const locLat = document.getElementById("loc-lat");
  const locLon = document.getElementById("loc-lon");
  const locAcc = document.getElementById("loc-acc");
  const locTime = document.getElementById("loc-time");
  const navicForm = document.getElementById("navic-form");
  const navicReceiverId = document.getElementById("navic-receiver-id");
  const navicConstellation = document.getElementById("navic-constellation");
  const navicLat = document.getElementById("navic-lat");
  const navicLon = document.getElementById("navic-lon");

  const routeForm = document.getElementById("geo-route-form");
  const routeOriginSelect = document.getElementById("route-origin-select");
  const routeDestSelect = document.getElementById("route-dest-select");
  const geoRouteBtn = document.getElementById("geo-route-btn");
  const geoClearRouteBtn = document.getElementById("geo-clear-route-btn");
  const geoRouteResult = document.getElementById("geo-route-result");
  const routeDistance = document.getElementById("route-distance");
  const routeDuration = document.getElementById("route-duration");
  const routeWarningText = document.getElementById("route-warning-text");
  const routeHazardCount = document.getElementById("route-hazard-count");
  const geoRouteStatus = document.getElementById("geo-route-status");

  const evForm = document.getElementById("geo-evidence-form");
  const evType = document.getElementById("ev-type");
  const evTitle = document.getElementById("ev-title");
  const evSource = document.getElementById("ev-source");
  const evLat = document.getElementById("ev-lat");
  const evLon = document.getElementById("ev-lon");
  const evDesc = document.getElementById("ev-desc");
  const evLinkImage = document.getElementById("ev-link-image");
  const evLinkImageLabel = document.getElementById("ev-link-image-label");
  const geoEvidenceStatus = document.getElementById("geo-evidence-status");

  // Disaster Memory controls
  const memDeploymentNotice = document.getElementById("mem-deployment-notice");
  const memTotalCount = document.getElementById("mem-total-count");
  const memVerifiedSummary = document.getElementById("mem-verified-summary");
  const memProximityBadge = document.getElementById("mem-proximity-badge");
  const memClustersCount = document.getElementById("mem-clusters-count");
  const memDailySeries = document.getElementById("mem-daily-series");
  const memDistrictFilter = document.getElementById("mem-district-filter");
  const memCategoryFilter = document.getElementById("mem-category-filter");
  const memSortSelect = document.getElementById("mem-sort-select");
  const memProximityInput = document.getElementById("mem-proximity-input");
  const memRefreshBtn = document.getElementById("mem-refresh-btn");
  const memTimelineBadge = document.getElementById("mem-timeline-badge");
  const memTimelineTbody = document.getElementById("mem-timeline-tbody");

  const memDetailCard = document.getElementById("mem-detail-card");
  const memDetailTitle = document.getElementById("mem-detail-title");
  const memDetailStatus = document.getElementById("mem-detail-status");
  const memDetailDesc = document.getElementById("mem-detail-desc");
  const memDetailId = document.getElementById("mem-detail-id");
  const memDetailCoords = document.getElementById("mem-detail-coords");
  const memDetailSource = document.getElementById("mem-detail-source");
  const memDetailTime = document.getElementById("mem-detail-time");
  const memDetailImg = document.getElementById("mem-detail-img");
  const memDetailImgMsg = document.getElementById("mem-detail-img-msg");
  const memClustersList = document.getElementById("mem-clusters-list");

  const memCreateForm = document.getElementById("mem-create-form");
  const memNewDistrict = document.getElementById("mem-new-district");
  const memNewCategory = document.getElementById("mem-new-category");
  const memNewTitle = document.getElementById("mem-new-title");
  const memNewSource = document.getElementById("mem-new-source");
  const memNewLat = document.getElementById("mem-new-lat");
  const memNewLon = document.getElementById("mem-new-lon");
  const memNewTime = document.getElementById("mem-new-time");
  const memNewDesc = document.getElementById("mem-new-desc");
  const memLinkImage = document.getElementById("mem-link-image");
  const memLinkImageLabel = document.getElementById("mem-link-image-label");
  const memCreateStatus = document.getElementById("mem-create-status");

  const memCompareForm = document.getElementById("mem-compare-form");
  const memCompareA = document.getElementById("mem-compare-a");
  const memCompareB = document.getElementById("mem-compare-b");
  const memCompareBtn = document.getElementById("mem-compare-btn");
  const memCompareStatus = document.getElementById("mem-compare-status");
  const memCompareResult = document.getElementById("mem-compare-result");
  const memCompareNotice = document.getElementById("mem-compare-notice");
  const memCmpCapA = document.getElementById("mem-cmp-cap-a");
  const memCmpImgA = document.getElementById("mem-cmp-img-a");
  const memCmpMetaA = document.getElementById("mem-cmp-meta-a");
  const memCmpCapB = document.getElementById("mem-cmp-cap-b");
  const memCmpImgB = document.getElementById("mem-cmp-img-b");
  const memCmpMetaB = document.getElementById("mem-cmp-meta-b");
  const memCmpBrightDelta = document.getElementById("mem-cmp-bright-delta");
  const memCmpContrastDelta = document.getElementById("mem-cmp-contrast-delta");
  const memCmpPixelSim = document.getElementById("mem-cmp-pixel-sim");
  const memCmpHistSim = document.getElementById("mem-cmp-hist-sim");
  const memCmpNote = document.getElementById("mem-cmp-note");

  // Agent Command Centre controls
  const agentRecordSelect = document.getElementById("agent-record-select");
  const agentProximityInput = document.getElementById("agent-proximity-input");
  const agentRunBtn = document.getElementById("agent-run-btn");
  const agentRefreshBtn = document.getElementById("agent-refresh-btn");
  const agentExportJsonBtn = document.getElementById("agent-export-json-btn");
  const agentExportMdBtn = document.getElementById("agent-export-md-btn");
  const agentPipelineStatus = document.getElementById("agent-pipeline-status");
  const agentResultsPanel = document.getElementById("agent-results-panel");
  const agPriorityBadge = document.getElementById("ag-priority-badge");
  const agPriorityScore = document.getElementById("ag-priority-score");
  const agPriorityMeter = document.getElementById("ag-priority-meter");
  const agOverviewLine = document.getElementById("ag-overview-line");
  const agFactorsTbody = document.getElementById("ag-factors-tbody");
  const agRecCount = document.getElementById("ag-rec-count");
  const agRecList = document.getElementById("ag-rec-list");
  const agStructuredOutputs = document.getElementById("ag-structured-outputs");
  const agVerifyCurrent = document.getElementById("ag-verify-current");
  const agVerifyNote = document.getElementById("ag-verify-note");
  const agVerifyStatusBanner = document.getElementById("ag-verify-status-banner");
  const agVerifyButtons = Array.from(document.querySelectorAll("[data-verify-status]"));
  const agMissingList = document.getElementById("ag-missing-list");
  const agLimitationsList = document.getElementById("ag-limitations-list");
  const agTraceId = document.getElementById("ag-trace-id");
  const agTraceSource = document.getElementById("ag-trace-source");
  const agTraceTime = document.getElementById("ag-trace-time");
  const agTraceContext = document.getElementById("ag-trace-context");
  const agHistoryCount = document.getElementById("ag-history-count");
  const agHistoryTbody = document.getElementById("ag-history-tbody");
  const agPrevBtn = document.getElementById("ag-prev-btn");
  const agPageInfo = document.getElementById("ag-page-info");
  const agNextBtn = document.getElementById("ag-next-btn");
  const memPrevBtn = document.getElementById("mem-prev-btn");
  const memPageInfo = document.getElementById("mem-page-info");
  const memNextBtn = document.getElementById("mem-next-btn");

  let activeAgentRunId = null;
  let memoryPage = 1;
  let agentsHistoryPage = 1;
  let memoryDirty = true;
  let agentsDirty = true;
  let geoAbortCtrl = null;
  let memoryAbortCtrl = null;
  let agentAbortCtrl = null;

  function debounce(fn, waitMs = 250) {
    let timer = null;
    return (...args) => {
      if (timer) clearTimeout(timer);
      timer = setTimeout(() => fn(...args), waitMs);
    };
  }

  function invalidateCachedViews() {
    memoryDirty = true;
    agentsDirty = true;
  }
  const demoProgressBadge = document.getElementById("demo-progress-badge");
  const completedDemoSteps = new Set();

  function markDemoStep(stepKey) {
    if (!stepKey || completedDemoSteps.has(stepKey)) return;
    completedDemoSteps.add(stepKey);
    const badge = document.getElementById(`step-badge-${stepKey}`);
    if (badge) {
      badge.textContent = "Completed";
      badge.className = "badge badge-operational";
    }
    if (demoProgressBadge) {
      demoProgressBadge.textContent = `${completedDemoSteps.size} / 9 Completed`;
    }
  }

  let leafletMap = null;
  let stateBoundaryLayer = null;
  let districtBoundaryLayer = null;
  let markerLayerGroup = null;
  let userLocMarker = null;
  let routeLayerGroup = null;
  let geoInitialized = false;
  let fallbackSvgActive = false;
  let geoStateBoundary = null;
  let selectedDistrictId = "kendrapara";
  let activeRouteGeometry = null;
  let geoDistricts = [];
  let geoEvidenceItems = [];
  let geoLayersMeta = [];
  const activeLayers = new Set([
    "flood_observations",
    "cyclone_damage",
    "blocked_roads",
    "infrastructure_damage",
    "emergency_facilities",
  ]);
  let latestUserLocation = null;

  function activatePanel(panelId) {
    navButtons.forEach((btn) => {
      const isTarget = btn.dataset.targetPanel === panelId;
      btn.classList.toggle("is-active", isTarget);
      btn.setAttribute("aria-selected", String(isTarget));
    });

    panels.forEach((panel) => {
      const isTarget = panel.id === panelId;
      panel.hidden = !isTarget;
      panel.classList.toggle("is-active", isTarget);
    });

    if (sidebar && sidebar.classList.contains("is-open")) {
      sidebar.classList.remove("is-open");
      if (mobileMenuBtn) {
        mobileMenuBtn.setAttribute("aria-expanded", "false");
      }
    }

    if (panelId === "panel-geospatial-intelligence") {
      initGeospatialModule().then(() => {
        if (leafletMap) {
          requestAnimationFrame(() => setTimeout(() => leafletMap.invalidateSize(), 100));
        } else if (fallbackSvgActive) {
          renderFallbackSvgMap();
        }
      });
    } else if (panelId === "panel-disaster-memory") {
      if (memoryDirty) {
        loadDisasterMemory();
      }
    } else if (panelId === "panel-agent-command-centre") {
      if (agentsDirty) {
        loadAgentCommandCentre();
      }
    }
  }

  navButtons.forEach((btn, idx) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.targetPanel) {
        activatePanel(btn.dataset.targetPanel);
      }
    });
    btn.addEventListener("keydown", (event) => {
      let nextIdx = null;
      if (event.key === "ArrowDown" || event.key === "ArrowRight") {
        nextIdx = (idx + 1) % navButtons.length;
      } else if (event.key === "ArrowUp" || event.key === "ArrowLeft") {
        nextIdx = (idx - 1 + navButtons.length) % navButtons.length;
      } else if (event.key === "Home") {
        nextIdx = 0;
      } else if (event.key === "End") {
        nextIdx = navButtons.length - 1;
      }
      if (nextIdx !== null) {
        event.preventDefault();
        const targetBtn = navButtons[nextIdx];
        targetBtn.focus();
        if (targetBtn.dataset.targetPanel) {
          activatePanel(targetBtn.dataset.targetPanel);
        }
      }
    });
  });

  jumpButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.jumpPanel;
      if (target) {
        activatePanel(target);
      }
    });
  });

  if (mobileMenuBtn && sidebar) {
    mobileMenuBtn.addEventListener("click", () => {
      const expanded = mobileMenuBtn.getAttribute("aria-expanded") === "true";
      mobileMenuBtn.setAttribute("aria-expanded", String(!expanded));
      sidebar.classList.toggle("is-open", !expanded);
    });
  }

  async function refreshHealth() {
    try {
      const response = await fetch("/health", { cache: "no-store" });
      const data = await response.json();
      const healthy = response.ok && data.status === "healthy";

      if (healthDot) {
        healthDot.classList.toggle("is-healthy", healthy);
        healthDot.classList.toggle("is-error", !healthy);
      }
      if (healthText) {
        healthText.textContent = healthy ? "Healthy" : "Degraded";
      }
      if (mcHealthStatus) {
        mcHealthStatus.textContent = healthy ? "Healthy (HTTP 200)" : "Degraded";
      }
      if (mcHealthDetail && data.checks) {
        mcHealthDetail.textContent =
          `Storage: ${data.checks.temp_storage} · Pillow: ${data.checks.pillow_validator} · AI Model: ${data.checks.ai_vision_model}`;
      }
    } catch (_err) {
      if (healthDot) {
        healthDot.classList.remove("is-healthy");
        healthDot.classList.add("is-error");
      }
      if (healthText) {
        healthText.textContent = "Unreachable";
      }
      if (mcHealthStatus) {
        mcHealthStatus.textContent = "Unreachable";
      }
    }
  }

  if (refreshHealthBtn) {
    refreshHealthBtn.addEventListener("click", refreshHealth);
  }

  function formatBytes(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function setStatus(message, tone = "neutral") {
    if (!uploadStatus) return;
    uploadStatus.textContent = message;
    uploadStatus.classList.remove("is-success", "is-error");
    if (tone === "success") uploadStatus.classList.add("is-success");
    if (tone === "error") uploadStatus.classList.add("is-error");
  }

  function setPreviewBadge(label, variant) {
    if (!previewBadge) return;
    previewBadge.textContent = label;
    previewBadge.className = `badge ${variant}`;
  }

  function revokeObjectUrl() {
    if (activeObjectUrl) {
      URL.revokeObjectURL(activeObjectUrl);
      activeObjectUrl = null;
    }
  }

  function resetMetadata() {
    metaFormat.textContent = "—";
    metaDimensions.textContent = "—";
    metaSize.textContent = "—";
    metaMode.textContent = "—";
    metaHash.textContent = "—";
    metaAi.textContent = "Model Not Connected";
  }

  function resetAnalysis() {
    if (analysisSection) {
      analysisSection.hidden = true;
    }
    if (anaColorsList) {
      anaColorsList.replaceChildren();
    }
  }

  function renderDominantColors(colors) {
    if (!anaColorsList) return;
    anaColorsList.replaceChildren();
    colors.forEach((item) => {
      const li = document.createElement("li");
      li.className = "color-swatch-item";

      const canvas = document.createElement("canvas");
      canvas.className = "color-swatch-canvas";
      canvas.width = 28;
      canvas.height = 28;
      canvas.setAttribute("aria-hidden", "true");
      const ctx = canvas.getContext("2d");
      if (ctx) {
        ctx.fillStyle = item.hex;
        ctx.fillRect(0, 0, 28, 28);
      }

      const meta = document.createElement("div");
      meta.className = "color-swatch-meta";
      const strong = document.createElement("strong");
      strong.textContent = `${item.hex} · ${item.percent}%`;
      const span = document.createElement("span");
      span.textContent = `${item.label} (RGB ${item.rgb.join(", ")})`;

      meta.appendChild(strong);
      meta.appendChild(span);
      li.appendChild(canvas);
      li.appendChild(meta);
      anaColorsList.appendChild(li);
    });
  }

  function renderAnalysisResults(payload) {
    if (!analysisSection || !payload.measurements) return;
    const m = payload.measurements;
    const notice = payload.epistemic_notice || {};

    if (analysisBadge) {
      analysisBadge.textContent = "Pixel Signal Analysis Complete";
    }
    if (noticeScopeText && notice.scope && notice.not_detected) {
      noticeScopeText.textContent = `${notice.scope} ${notice.not_detected}`;
    }
    if (noticeHumanText && notice.human_verification_required) {
      noticeHumanText.textContent = notice.human_verification_required;
    }

    anaFormatBadge.textContent = m.dimensions.format;
    anaDimensionsVal.textContent = `${m.dimensions.width} × ${m.dimensions.height} px`;
    anaDimensionsSub.textContent =
      `Aspect ${m.dimensions.aspect_ratio}:1 · ${m.dimensions.megapixels} MP · Mode ${m.dimensions.color_mode}`;
    anaDimensionsMeaning.textContent = m.dimensions.meaning;
    anaDimensionsLimit.textContent = `Note: ${m.dimensions.limitation}`;

    anaBrightnessBadge.textContent = m.brightness.rating;
    anaBrightnessVal.textContent = `${m.brightness.percent}%`;
    anaBrightnessMeter.value = m.brightness.percent;
    anaBrightnessSub.textContent = `Mean luminance: ${m.brightness.mean_luminance} / 255`;
    anaBrightnessMeaning.textContent = m.brightness.meaning;
    anaBrightnessLimit.textContent = `Note: ${m.brightness.limitation}`;

    anaContrastBadge.textContent = m.contrast.rating;
    anaContrastVal.textContent = `${m.contrast.score_percent}%`;
    anaContrastMeter.value = m.contrast.score_percent;
    anaContrastSub.textContent = `Luminance stddev: ${m.contrast.stddev_luminance}`;
    anaContrastMeaning.textContent = m.contrast.meaning;
    anaContrastLimit.textContent = `Note: ${m.contrast.limitation}`;

    anaSharpnessBadge.textContent = m.sharpness.rating;
    anaSharpnessVal.textContent = `${m.sharpness.laplacian_variance}`;
    anaSharpnessSub.textContent = "3×3 Laplacian variance (sampled frame)";
    anaSharpnessMeaning.textContent = m.sharpness.meaning;
    anaSharpnessLimit.textContent = `Note: ${m.sharpness.limitation}`;

    anaEdgeBadge.textContent = m.edge_density.rating;
    anaEdgeVal.textContent = `${m.edge_density.edge_pixel_percent}%`;
    anaEdgeMeter.value = m.edge_density.edge_pixel_percent;
    anaEdgeSub.textContent = "Pixels above gradient threshold";
    anaEdgeMeaning.textContent = m.edge_density.meaning;
    anaEdgeLimit.textContent = `Note: ${m.edge_density.limitation}`;

    renderDominantColors(m.dominant_colors.colors || []);
    anaColorsMeaning.textContent = m.dominant_colors.meaning;
    anaColorsLimit.textContent = `Note: ${m.dominant_colors.limitation}`;

    analysisSection.hidden = false;
  }

  function showLocalPreview(file) {
    revokeObjectUrl();

    if (!file) {
      previewImg.hidden = true;
      previewImg.removeAttribute("src");
      previewPlaceholder.hidden = false;
      selectedFileName.textContent = "No file selected";
      if (clearPreviewBtn) clearPreviewBtn.disabled = true;
      if (analyzeImageBtn) analyzeImageBtn.disabled = true;
      updateEvidenceImageCheckbox();
      setPreviewBadge("Awaiting Image", "badge-operational");
      resetMetadata();
      resetAnalysis();
      return;
    }

    selectedFileName.textContent = `${file.name} (${formatBytes(file.size)})`;
    clearPreviewBtn.disabled = false;
    if (analyzeImageBtn) analyzeImageBtn.disabled = true;
    resetAnalysis();

    if (file.size > MAX_BYTES) {
      previewImg.hidden = true;
      previewPlaceholder.hidden = false;
      setPreviewBadge("Size Limit Exceeded", "badge-error");
      setStatus("Selected file exceeds the 5 MB limit.", "error");
      return;
    }

    if (file.type && !ALLOWED_MIME_TYPES.has(file.type)) {
      previewImg.hidden = true;
      previewPlaceholder.hidden = false;
      setPreviewBadge("Unsupported Type", "badge-error");
      setStatus("Only JPG and PNG images are permitted.", "error");
      return;
    }

    activeObjectUrl = URL.createObjectURL(file);
    previewImg.src = activeObjectUrl;
    previewImg.hidden = false;
    previewPlaceholder.hidden = true;
    metaSize.textContent = formatBytes(file.size);
    setPreviewBadge("Local Preview (Unverified)", "badge-pending");
    setStatus("Local preview ready. Click 'Validate & Stage Image' to verify on the server.", "neutral");
  }

  async function deleteStagedOnServer(filename) {
    if (!filename) return;
    try {
      await fetch(`/api/uploads/${encodeURIComponent(filename)}`, { method: "DELETE" });
    } catch (_err) {
      // Best-effort cleanup of temporary preview
    }
  }

  if (dropzone && fileInput) {
    dropzone.addEventListener("click", () => fileInput.click());

    dropzone.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        fileInput.click();
      }
    });

    dropzone.addEventListener("dragover", (event) => {
      event.preventDefault();
      dropzone.classList.add("is-dragover");
    });

    dropzone.addEventListener("dragleave", () => {
      dropzone.classList.remove("is-dragover");
    });

    dropzone.addEventListener("drop", (event) => {
      event.preventDefault();
      dropzone.classList.remove("is-dragover");
      const files = event.dataTransfer && event.dataTransfer.files;
      if (files && files.length > 0) {
        fileInput.files = files;
        showLocalPreview(files[0]);
      }
    });

    fileInput.addEventListener("change", () => {
      const file = fileInput.files && fileInput.files[0];
      showLocalPreview(file || null);
    });
  }

  if (clearPreviewBtn) {
    clearPreviewBtn.addEventListener("click", async () => {
      if (stagedFilename) {
        await deleteStagedOnServer(stagedFilename);
        stagedFilename = null;
        invalidateCachedViews();
      }
      updateEvidenceImageCheckbox();
      if (fileInput) {
        fileInput.value = "";
      }
      showLocalPreview(null);
      setStatus("Preview cleared and temporary staged file removed.", "neutral");
    });
  }

  if (uploadForm) {
    uploadForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const file = fileInput && fileInput.files && fileInput.files[0];
      if (!file) {
        setStatus("Please choose a JPG or PNG image before submitting.", "error");
        return;
      }

      if (file.size > MAX_BYTES) {
        setStatus("Image exceeds the 5 MB maximum upload limit.", "error");
        return;
      }

      uploadSubmitBtn.disabled = true;
      setStatus("Validating binary image payload with Pillow...", "neutral");

      const formData = new FormData();
      formData.append("image", file);

      try {
        const response = await fetch("/api/upload", {
          method: "POST",
          body: formData,
        });
        const payload = await response.json();

        if (!response.ok || !payload.ok) {
          setPreviewBadge("Validation Failed", "badge-error");
          setStatus(payload.error || "Image validation failed.", "error");
          return;
        }

        if (stagedFilename && stagedFilename !== payload.stored_filename) {
          await deleteStagedOnServer(stagedFilename);
        }
        stagedFilename = payload.stored_filename;
        invalidateCachedViews();
        updateEvidenceImageCheckbox();

        revokeObjectUrl();
        previewImg.src = payload.preview_url;
        previewImg.hidden = false;
        previewPlaceholder.hidden = true;
        clearPreviewBtn.disabled = false;

        metaFormat.textContent = `${payload.format} (${payload.mime_type})`;
        metaDimensions.textContent = `${payload.width} × ${payload.height} px`;
        metaSize.textContent = formatBytes(payload.size_bytes);
        metaMode.textContent = payload.color_mode;
        metaHash.textContent = payload.sha256_prefix;
        metaAi.textContent = "Signal Analysis Ready · Detection Pending";
        if (analyzeImageBtn) analyzeImageBtn.disabled = false;

        setPreviewBadge("Server Verified", "badge-operational");
        markDemoStep("upload");
        setStatus(
          "Image verified and staged. Click 'Analyse Image' to measure image signal properties.",
          "success"
        );
      } catch (_err) {
        setPreviewBadge("Upload Error", "badge-error");
        setStatus("Network error while validating the image.", "error");
      } finally {
        uploadSubmitBtn.disabled = false;
      }
    });
  }

  if (analyzeImageBtn) {
    analyzeImageBtn.addEventListener("click", async () => {
      if (!stagedFilename) {
        setStatus("Please validate and stage an image before running analysis.", "error");
        return;
      }

      analyzeImageBtn.disabled = true;
      setStatus("Computing measurable image properties with Pillow...", "neutral");

      try {
        const response = await fetch("/api/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ stored_filename: stagedFilename }),
        });
        const payload = await response.json();

        if (!response.ok || !payload.ok) {
          setStatus(payload.error || "Image analysis failed.", "error");
          return;
        }

        renderAnalysisResults(payload);
        markDemoStep("analyze");
        metaAi.textContent = "Signal Metrics Computed · Detection Pending";
        setStatus(
          "Image signal analysis complete. Review limitations and perform human verification.",
          "success"
        );
      } catch (_err) {
        setStatus("Network error while analyzing the staged image.", "error");
      } finally {
        if (stagedFilename) {
          analyzeImageBtn.disabled = false;
        }
      }
    });
  }

  function updateEvidenceImageCheckbox() {
    if (evLinkImage && evLinkImageLabel) {
      if (stagedFilename) {
        evLinkImage.disabled = false;
        evLinkImageLabel.textContent = `Link staged AI Vision Lab image (${stagedFilename})`;
      } else {
        evLinkImage.checked = false;
        evLinkImage.disabled = true;
        evLinkImageLabel.textContent = "Link staged AI Vision Lab image (none staged)";
      }
    }
    if (memLinkImage && memLinkImageLabel) {
      if (stagedFilename) {
        memLinkImage.disabled = false;
        memLinkImageLabel.textContent = `Attach staged AI Vision Lab image (${stagedFilename})`;
      } else {
        memLinkImage.checked = false;
        memLinkImage.disabled = true;
        memLinkImageLabel.textContent = "Attach staged AI Vision Lab image (none staged)";
      }
    }
  }

  function projectOdishaCoord(lon, lat) {
    const minLon = 81.6;
    const maxLon = 87.8;
    const minLat = 18.0;
    const maxLat = 22.3;
    const width = 760;
    const height = 420;
    const x = ((lon - minLon) / (maxLon - minLon)) * width;
    const y = height - ((lat - minLat) / (maxLat - minLat)) * height;
    return [x, y];
  }

  function unprojectOdishaSvg(x, y) {
    const minLon = 81.6;
    const maxLon = 87.8;
    const minLat = 18.0;
    const maxLat = 22.3;
    const width = 760;
    const height = 420;
    const lon = minLon + (x / width) * (maxLon - minLon);
    const lat = minLat + ((height - y) / height) * (maxLat - minLat);
    return [lat, lon];
  }

  function geoJsonToSvgPath(geometry) {
    if (!geometry) return "";
    const ringToPath = (ring) =>
      ring
        .map((pt, idx) => {
          const [x, y] = projectOdishaCoord(Number(pt[0]), Number(pt[1]));
          return `${idx === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
        })
        .join(" ") + " Z";

    if (geometry.type === "Polygon") {
      return (geometry.coordinates || []).map(ringToPath).join(" ");
    }
    if (geometry.type === "MultiPolygon") {
      return (geometry.coordinates || [])
        .map((poly) => poly.map(ringToPath).join(" "))
        .join(" ");
    }
    return "";
  }

  function renderFallbackSvgMap() {
    if (!fallbackSvgActive || !geoMapEl) return;
    const svgNs = "http://www.w3.org/2000/svg";
    geoMapEl.replaceChildren();
    geoMapEl.classList.remove("preview-placeholder");

    const svg = document.createElementNS(svgNs, "svg");
    svg.setAttribute("viewBox", "0 0 760 420");
    svg.setAttribute("class", "svg-fallback-map");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "Local SVG GeoJSON fallback map of Odisha coastal pilot districts");

    // Subtle coordinate grid
    for (let lon = 82; lon <= 87; lon += 1) {
      const [gx] = projectOdishaCoord(lon, 18.0);
      const line = document.createElementNS(svgNs, "line");
      line.setAttribute("x1", gx.toFixed(1));
      line.setAttribute("y1", "0");
      line.setAttribute("x2", gx.toFixed(1));
      line.setAttribute("y2", "420");
      line.setAttribute("stroke", "#162642");
      line.setAttribute("stroke-width", "1");
      svg.appendChild(line);
    }
    for (let lat = 18.5; lat <= 22.0; lat += 0.5) {
      const [, gy] = projectOdishaCoord(81.6, lat);
      const line = document.createElementNS(svgNs, "line");
      line.setAttribute("x1", "0");
      line.setAttribute("y1", gy.toFixed(1));
      line.setAttribute("x2", "760");
      line.setAttribute("y2", gy.toFixed(1));
      line.setAttribute("stroke", "#162642");
      line.setAttribute("stroke-width", "1");
      svg.appendChild(line);
    }

    // Odisha state outline
    if (geoStateBoundary && geoStateBoundary.geometry) {
      const statePath = document.createElementNS(svgNs, "path");
      statePath.setAttribute("d", geoJsonToSvgPath(geoStateBoundary.geometry));
      statePath.setAttribute("fill", "#0c1a30");
      statePath.setAttribute("stroke", "#475569");
      statePath.setAttribute("stroke-width", "1.5");
      statePath.setAttribute("stroke-dasharray", "5 4");
      svg.appendChild(statePath);
    }

    // Seven Odisha district boundaries
    geoDistricts.forEach((d) => {
      const geom = d.boundary && d.boundary.geometry;
      if (!geom) return;
      const isSelected = d.id === selectedDistrictId;
      const path = document.createElementNS(svgNs, "path");
      path.setAttribute("d", geoJsonToSvgPath(geom));
      path.setAttribute("fill", isSelected ? "rgba(245, 158, 11, 0.24)" : "rgba(30, 58, 95, 0.32)");
      path.setAttribute("stroke", isSelected ? "#fbbf24" : "#3b5b8c");
      path.setAttribute("stroke-width", isSelected ? "2.4" : "1.2");
      path.addEventListener("click", (evt) => {
        evt.stopPropagation();
        if (geoDistrictSelect && geoDistrictSelect.value !== d.id) {
          geoDistrictSelect.value = d.id;
          selectDistrictAndLoadEvidence(d.id);
        }
      });
      svg.appendChild(path);

      const [lx, ly] = projectOdishaCoord(Number(d.center[1]), Number(d.center[0]));
      const text = document.createElementNS(svgNs, "text");
      text.setAttribute("x", lx.toFixed(1));
      text.setAttribute("y", (ly - 6).toFixed(1));
      text.setAttribute("fill", isSelected ? "#fbbf24" : "#cbd5e1");
      text.setAttribute("font-size", isSelected ? "12" : "10");
      text.setAttribute("font-weight", isSelected ? "700" : "500");
      text.setAttribute("text-anchor", "middle");
      text.textContent = d.name;
      svg.appendChild(text);
    });

    // Route polyline if present
    if (activeRouteGeometry && activeRouteGeometry.type === "LineString") {
      const pts = (activeRouteGeometry.coordinates || [])
        .map((c) => projectOdishaCoord(Number(c[0]), Number(c[1])).map((v) => v.toFixed(1)).join(","))
        .join(" ");
      if (pts) {
        const poly = document.createElementNS(svgNs, "polyline");
        poly.setAttribute("points", pts);
        poly.setAttribute("fill", "none");
        poly.setAttribute("stroke", "#fbbf24");
        poly.setAttribute("stroke-width", "3");
        poly.setAttribute("stroke-dasharray", "6 4");
        svg.appendChild(poly);
      }
    }

    // Visible evidence markers
    const visible = geoEvidenceItems.filter(
      (item) => activeLayers.has(item.evidence_type) && matchesFacilityFilter(item)
    );
    visible.forEach((item) => {
      const meta = getLayerMeta(item.evidence_type);
      const [mx, my] = projectOdishaCoord(Number(item.location.lon), Number(item.location.lat));
      const dot = document.createElementNS(svgNs, "circle");
      dot.setAttribute("cx", mx.toFixed(1));
      dot.setAttribute("cy", my.toFixed(1));
      dot.setAttribute("r", item.is_simulated ? "5.5" : "7");
      dot.setAttribute("fill", meta.color);
      dot.setAttribute("fill-opacity", item.is_simulated ? "0.6" : "0.95");
      dot.setAttribute("stroke", "#060d1a");
      dot.setAttribute("stroke-width", "1.5");
      dot.addEventListener("click", (evt) => {
        evt.stopPropagation();
        if (geoMapStatus) {
          geoMapStatus.textContent =
            `${item.title} (${item.location.lat}, ${item.location.lon}) · Source: ${item.source} · Status: ${item.verification_status}`;
        }
      });
      svg.appendChild(dot);
    });

    // User GNSS marker
    if (latestUserLocation) {
      const [ux, uy] = projectOdishaCoord(
        Number(latestUserLocation.longitude),
        Number(latestUserLocation.latitude)
      );
      const uDot = document.createElementNS(svgNs, "circle");
      uDot.setAttribute("cx", ux.toFixed(1));
      uDot.setAttribute("cy", uy.toFixed(1));
      uDot.setAttribute("r", "7");
      uDot.setAttribute("fill", "#f59e0b");
      uDot.setAttribute("stroke", "#ffffff");
      uDot.setAttribute("stroke-width", "2");
      svg.appendChild(uDot);
    }

    svg.addEventListener("click", (event) => {
      const rect = svg.getBoundingClientRect();
      const sx = ((event.clientX - rect.left) / (rect.width || 1)) * 760;
      const sy = ((event.clientY - rect.top) / (rect.height || 1)) * 420;
      const [latVal, lonVal] = unprojectOdishaSvg(sx, sy);
      const lat = latVal.toFixed(6);
      const lon = lonVal.toFixed(6);
      if (evLat) evLat.value = lat;
      if (evLon) evLon.value = lon;
      if (navicLat) navicLat.value = lat;
      if (navicLon) navicLon.value = lon;
      if (geoMapStatus) {
        geoMapStatus.textContent =
          `Selected map point: ${lat}, ${lon} (copied to report & receiver coordinate inputs). Local SVG fallback active.`;
      }
    });

    const overlayNote = document.createElement("div");
    overlayNote.className = "svg-map-overlay-note";
    overlayNote.textContent = "Local SVG/GeoJSON Fallback Map (Offline) · APPROXIMATE DEMO BOUNDARIES";

    geoMapEl.appendChild(svg);
    geoMapEl.appendChild(overlayNote);
  }

  function ensureLeafletMap(stateBoundary) {
    geoStateBoundary = stateBoundary;
    if (leafletMap || !geoMapEl) return;
    if (typeof window.L === "undefined") {
      fallbackSvgActive = true;
      renderFallbackSvgMap();
      if (geoMapStatus) {
        geoMapStatus.textContent =
          "External Leaflet/OSM tiles unavailable; displaying interactive Local SVG/GeoJSON Odisha fallback map. Click map to select coordinates.";
      }
      return;
    }

    leafletMap = window.L.map(geoMapEl, {
      center: [20.5, 86.42],
      zoom: 9,
      scrollWheelZoom: true,
    });

    const tileLayer = window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18,
      attribution: "&copy; OpenStreetMap contributors",
    }).addTo(leafletMap);

    let tileErrorNotified = false;
    tileLayer.on("tileerror", () => {
      if (!tileErrorNotified && geoMapStatus) {
        tileErrorNotified = true;
        geoMapStatus.textContent =
          "OpenStreetMap tiles could not load (network unavailable). GeoJSON boundaries, markers, and map click selection remain interactive.";
      }
    });

    if (stateBoundary) {
      stateBoundaryLayer = window.L.geoJSON(stateBoundary, {
        style: {
          color: "#64748b",
          weight: 1.5,
          dashArray: "5 5",
          fillOpacity: 0.03,
        },
      }).addTo(leafletMap);
    }

    markerLayerGroup = window.L.layerGroup().addTo(leafletMap);
    routeLayerGroup = window.L.layerGroup().addTo(leafletMap);

    leafletMap.on("click", (event) => {
      const lat = event.latlng.lat.toFixed(6);
      const lon = event.latlng.lng.toFixed(6);
      if (evLat) evLat.value = lat;
      if (evLon) evLon.value = lon;
      if (navicLat) navicLat.value = lat;
      if (navicLon) navicLon.value = lon;
      if (geoMapStatus) {
        geoMapStatus.textContent =
          `Selected map point: ${lat}, ${lon} (copied to report & receiver coordinate inputs). Map data © OpenStreetMap contributors.`;
      }
    });
  }

  function getLayerMeta(layerId) {
    return geoLayersMeta.find((l) => l.id === layerId) || {
      id: layerId,
      label: layerId,
      color: "#fbbf24",
    };
  }

  function renderLayerCheckboxes() {
    if (!geoLayerToggles) return;
    geoLayerToggles.replaceChildren();
    geoLayersMeta.forEach((layer) => {
      const label = document.createElement("label");
      label.className = "checkbox-label";
      const input = document.createElement("input");
      input.type = "checkbox";
      input.checked = activeLayers.has(layer.id);
      input.addEventListener("change", () => {
        if (input.checked) {
          activeLayers.add(layer.id);
        } else {
          activeLayers.delete(layer.id);
        }
        renderEvidenceOnMapAndTable();
      });
      const text = document.createElement("span");
      text.textContent = layer.label;
      label.appendChild(input);
      label.appendChild(text);
      geoLayerToggles.appendChild(label);
    });
  }

  function matchesFacilityFilter(item) {
    if (item.evidence_type !== "emergency_facilities") return true;
    const filterVal = geoFacilityFilter ? geoFacilityFilter.value : "all";
    if (filterVal === "all") return true;
    const cat = item.facility_category || "other";
    if (filterVal === "hospital_clinic") return cat === "hospital" || cat === "clinic";
    if (filterVal === "cyclone_shelter") return cat === "cyclone_shelter";
    return cat !== "hospital" && cat !== "clinic" && cat !== "cyclone_shelter";
  }

  function renderEvidenceOnMapAndTable() {
    const visible = geoEvidenceItems.filter(
      (item) => activeLayers.has(item.evidence_type) && matchesFacilityFilter(item)
    );
    if (geoEvidenceCount) {
      geoEvidenceCount.textContent = `${visible.length} shown`;
    }

    if (markerLayerGroup && window.L) {
      markerLayerGroup.clearLayers();
      visible.forEach((item) => {
        const meta = getLayerMeta(item.evidence_type);
        const marker = window.L.circleMarker([item.location.lat, item.location.lon], {
          radius: item.is_simulated ? 7 : 9,
          color: meta.color,
          fillColor: meta.color,
          fillOpacity: item.is_simulated ? 0.55 : 0.9,
          weight: 2,
        });

        const popup = document.createElement("div");
        const titleEl = document.createElement("strong");
        titleEl.textContent = item.title;
        const typeEl = document.createElement("div");
        typeEl.textContent = `Layer: ${meta.label} · Status: ${item.verification_status}`;
        const srcEl = document.createElement("div");
        srcEl.textContent = `Source: ${item.source}`;
        const timeEl = document.createElement("div");
        timeEl.textContent = `Time: ${item.timestamp}`;
        popup.appendChild(titleEl);
        popup.appendChild(typeEl);
        popup.appendChild(srcEl);
        popup.appendChild(timeEl);
        if (item.stored_filename) {
          const imgEl = document.createElement("div");
          imgEl.textContent = `Linked Evidence ID: ${item.stored_filename}`;
          popup.appendChild(imgEl);
        }
        marker.bindPopup(popup);
        marker.addTo(markerLayerGroup);
      });
    }

    if (geoEvidenceTbody) {
      geoEvidenceTbody.replaceChildren();
      if (visible.length === 0) {
        const tr = document.createElement("tr");
        const td = document.createElement("td");
        td.colSpan = 5;
        td.textContent = "No evidence items match the active filters for this district.";
        tr.appendChild(td);
        geoEvidenceTbody.appendChild(tr);
      } else {
        const frag = document.createDocumentFragment();
        visible.forEach((item) => {
          const meta = getLayerMeta(item.evidence_type);
          const tr = document.createElement("tr");

          const tdId = document.createElement("td");
          tdId.textContent = item.id;

          const tdType = document.createElement("td");
          tdType.textContent = meta.label;

          const tdTitle = document.createElement("td");
          const titleStrong = document.createElement("strong");
          titleStrong.textContent = item.title;
          const coordDiv = document.createElement("div");
          coordDiv.textContent = `${item.location.lat}, ${item.location.lon}`;
          tdTitle.appendChild(titleStrong);
          tdTitle.appendChild(coordDiv);

          const tdSrc = document.createElement("td");
          const srcDiv = document.createElement("div");
          srcDiv.textContent = item.source;
          const timeDiv = document.createElement("div");
          timeDiv.textContent = item.timestamp;
          tdSrc.appendChild(srcDiv);
          tdSrc.appendChild(timeDiv);

          const tdVer = document.createElement("td");
          const badge = document.createElement("span");
          if (item.is_simulated) {
            badge.className = "badge badge-simulated";
            badge.textContent = "SIMULATED DEMONSTRATION DATA";
          } else if (item.verification_status === "verified") {
            badge.className = "badge badge-operational";
            badge.textContent = "Verified";
          } else if (item.verification_status === "osm_mapped_unverified") {
            badge.className = "badge badge-pending";
            badge.textContent = "OSM Mapped · Local Verification Required";
          } else {
            badge.className = "badge badge-pending";
            badge.textContent = "Unverified Report";
          }
          const confDiv = document.createElement("div");
          confDiv.textContent = item.confidence === null ? "Confidence: N/A (No AI model)" : `Confidence: ${item.confidence}`;
          tdVer.appendChild(badge);
          tdVer.appendChild(confDiv);

          tr.appendChild(tdId);
          tr.appendChild(tdType);
          tr.appendChild(tdTitle);
          tr.appendChild(tdSrc);
          tr.appendChild(tdVer);
          frag.appendChild(tr);
        });
        geoEvidenceTbody.appendChild(frag);
      }
    }

    populateRouteSelectors();
    if (fallbackSvgActive) {
      renderFallbackSvgMap();
    }
  }

  function populateRouteSelectors() {
    if (!routeOriginSelect || !routeDestSelect) return;
    const prevOrigin = routeOriginSelect.value;
    const prevDest = routeDestSelect.value;
    routeOriginSelect.replaceChildren();
    routeDestSelect.replaceChildren();

    const addOpt = (select, label, lat, lon) => {
      const opt = document.createElement("option");
      opt.value = `${lat},${lon}`;
      opt.textContent = label;
      select.appendChild(opt);
    };

    if (latestUserLocation) {
      addOpt(
        routeOriginSelect,
        `Device Location (${latestUserLocation.latitude}, ${latestUserLocation.longitude})`,
        latestUserLocation.latitude,
        latestUserLocation.longitude
      );
    }

    const selectedDistrict = geoDistricts.find((d) => d.id === (geoDistrictSelect && geoDistrictSelect.value));
    if (selectedDistrict) {
      addOpt(
        routeOriginSelect,
        `${selectedDistrict.name} HQ (${selectedDistrict.center[0]}, ${selectedDistrict.center[1]})`,
        selectedDistrict.center[0],
        selectedDistrict.center[1]
      );
    }

    geoEvidenceItems.forEach((item) => {
      const tag = item.is_simulated ? "[DEMO]" : "[USER]";
      const text = `${tag} ${item.title} (${item.location.lat}, ${item.location.lon})`;
      addOpt(routeOriginSelect, text, item.location.lat, item.location.lon);
      addOpt(routeDestSelect, text, item.location.lat, item.location.lon);
    });

    geoDistricts.forEach((d) => {
      addOpt(routeDestSelect, `${d.name} District Center`, d.center[0], d.center[1]);
    });

    if (prevOrigin && Array.from(routeOriginSelect.options).some((o) => o.value === prevOrigin)) {
      routeOriginSelect.value = prevOrigin;
    }
    if (prevDest && Array.from(routeDestSelect.options).some((o) => o.value === prevDest)) {
      routeDestSelect.value = prevDest;
    } else {
      const facilityOpt = Array.from(routeDestSelect.options).find((o) =>
        o.textContent.toLowerCase().includes("facility") || o.textContent.toLowerCase().includes("hospital")
      );
      if (facilityOpt) {
        routeDestSelect.value = facilityOpt.value;
      }
    }
  }

  async function selectDistrictAndLoadEvidence(districtId) {
    if (!districtId) return;
    selectedDistrictId = districtId;
    if (geoAbortCtrl) geoAbortCtrl.abort();
    geoAbortCtrl = new AbortController();
    const { signal } = geoAbortCtrl;
    try {
      const includeDemo = geoIncludeDemo ? geoIncludeDemo.checked : true;
      const [distResp, evResp] = await Promise.all([
        fetch(`/api/geo/districts/${encodeURIComponent(districtId)}`, { signal }),
        fetch(
          `/api/geo/evidence?district=${encodeURIComponent(districtId)}&include_demo=${includeDemo}`,
          { signal }
        ),
      ]);
      const [distData, evData] = await Promise.all([distResp.json(), evResp.json()]);
      if (distResp.ok && distData.ok && distData.district) {
        const d = distData.district;
        if (geoDistrictHazard) {
          const bLabel = d.boundary_classification || "APPROXIMATE DEMO BOUNDARIES";
          geoDistrictHazard.textContent =
            `${d.priority_label} · ${d.hazard_profile} · Center (${d.center[0]}, ${d.center[1]}) · Boundaries: ${bLabel}`;
        }
        if (geoBoundaryBadge) {
          const isOpenGis = d.boundary_classification === "OPEN_GIS_DATASET";
          geoBoundaryBadge.textContent = isOpenGis
            ? "Open GIS Boundaries (ODbL)"
            : "APPROXIMATE DEMO BOUNDARIES";
          geoBoundaryBadge.className = isOpenGis ? "badge badge-operational" : "badge badge-simulated";
        }
        if (evLat && !evLat.value) evLat.value = d.center[0];
        if (evLon && !evLon.value) evLon.value = d.center[1];

        if (leafletMap && window.L) {
          if (districtBoundaryLayer) {
            leafletMap.removeLayer(districtBoundaryLayer);
          }
          districtBoundaryLayer = window.L.geoJSON(d.boundary, {
            style: {
              color: "#f59e0b",
              weight: 2.5,
              fillColor: "#f59e0b",
              fillOpacity: 0.08,
            },
          }).addTo(leafletMap);
          leafletMap.setView(d.center, d.zoom);
        }
      }

      if (evResp.ok && evData.ok) {
        geoEvidenceItems = evData.items || [];
        if (geoLayersMeta.length === 0 && evData.layers) {
          geoLayersMeta = evData.layers;
          renderLayerCheckboxes();
        }
        renderEvidenceOnMapAndTable();
      }
    } catch (err) {
      if (err && err.name === "AbortError") return;
      if (geoMapStatus) {
        geoMapStatus.textContent = "Failed to load district or evidence data from server.";
      }
    }
  }

  async function initGeospatialModule() {
    if (geoInitialized) return;
    geoInitialized = true;
    try {
      const resp = await fetch("/api/geo/districts");
      const data = await resp.json();
      if (!resp.ok || !data.ok) return;

      geoDistricts = data.districts || [];
      if (geoDistrictSelect) {
        geoDistrictSelect.replaceChildren();
        geoDistricts.forEach((d) => {
          const opt = document.createElement("option");
          opt.value = d.id;
          opt.textContent = d.priority ? `${d.name} (Priority Pilot)` : d.name;
          geoDistrictSelect.appendChild(opt);
        });
        geoDistrictSelect.value = (data.pilot_region && data.pilot_region.default_district_id) || "kendrapara";
      }

      ensureLeafletMap(data.state_boundary);
      await selectDistrictAndLoadEvidence(geoDistrictSelect ? geoDistrictSelect.value : "kendrapara");
    } catch (_err) {
      if (geoMapStatus) {
        geoMapStatus.textContent = "Unable to initialize Geospatial Intelligence module.";
      }
    }
  }

  function displayLocationReading(loc) {
    if (!loc) return;
    latestUserLocation = loc;
    markDemoStep("location");
    if (locLat) locLat.textContent = String(loc.latitude);
    if (locLon) locLon.textContent = String(loc.longitude);
    if (locAcc) locAcc.textContent = loc.accuracy_meters !== null ? `${loc.accuracy_meters} m` : "Not reported";
    if (locTime) locTime.textContent = loc.timestamp;
    if (locSourceLabel) {
      const regionNote = loc.in_odisha_pilot_region
        ? "Coordinates fall within Odisha pilot bounds."
        : "Note: Coordinates are outside Odisha pilot bounds.";
      locSourceLabel.textContent = `${loc.display_label}. ${regionNote}`;
    }
    if (locStatusBadge) {
      locStatusBadge.textContent = loc.navic_confirmed ? "NavIC Metadata Present" : "Device GNSS Active";
      locStatusBadge.className = "badge badge-operational";
    }
    if (leafletMap && window.L) {
      if (userLocMarker) {
        leafletMap.removeLayer(userLocMarker);
      }
      userLocMarker = window.L.circleMarker([loc.latitude, loc.longitude], {
        radius: 9,
        color: "#fbbf24",
        fillColor: "#f59e0b",
        fillOpacity: 0.95,
        weight: 3,
      }).addTo(leafletMap);
      userLocMarker.bindPopup(loc.display_label);
    }
    populateRouteSelectors();
    if (fallbackSvgActive) {
      renderFallbackSvgMap();
    }
  }

  async function submitLocationPayload(payload) {
    const resp = await fetch("/api/geo/location", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!resp.ok || !data.ok) {
      throw new Error(data.error || "Location submission failed.");
    }
    displayLocationReading(data.location);
  }

  if (geoDistrictSelect) {
    geoDistrictSelect.addEventListener("change", () => {
      if (evLat) evLat.value = "";
      if (evLon) evLon.value = "";
      selectDistrictAndLoadEvidence(geoDistrictSelect.value);
    });
  }

  if (geoIncludeDemo) {
    geoIncludeDemo.addEventListener("change", () => {
      selectDistrictAndLoadEvidence(geoDistrictSelect ? geoDistrictSelect.value : "kendrapara");
    });
  }

  if (geoFacilityFilter) {
    geoFacilityFilter.addEventListener("change", () => {
      renderEvidenceOnMapAndTable();
    });
  }

  if (geoLocateBtn) {
    geoLocateBtn.addEventListener("click", () => {
      if (!navigator.geolocation) {
        if (locStatusBadge) {
          locStatusBadge.textContent = "Unsupported";
          locStatusBadge.className = "badge badge-error";
        }
        if (locSourceLabel) {
          locSourceLabel.textContent = "Browser Geolocation API is not supported in this browser.";
        }
        return;
      }

      if (locStatusBadge) {
        locStatusBadge.textContent = "Requesting Permission...";
        locStatusBadge.className = "badge badge-pending";
      }

      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          try {
            await submitLocationPayload({
              latitude: pos.coords.latitude,
              longitude: pos.coords.longitude,
              accuracy_meters: pos.coords.accuracy,
              timestamp: pos.timestamp,
              source_type: "browser_geolocation",
            });
          } catch (err) {
            if (locSourceLabel) locSourceLabel.textContent = err.message;
          }
        },
        (err) => {
          if (locStatusBadge) {
            locStatusBadge.textContent = "Permission / Fix Failed";
            locStatusBadge.className = "badge badge-error";
          }
          if (locSourceLabel) {
            locSourceLabel.textContent = `Location permission or GNSS fix failed (${err.message}).`;
          }
        },
        { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
      );
    });
  }

  if (navicForm) {
    navicForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      try {
        const constellation = navicConstellation && navicConstellation.value.trim();
        await submitLocationPayload({
          latitude: navicLat ? navicLat.value : "",
          longitude: navicLon ? navicLon.value : "",
          receiver_id: navicReceiverId ? navicReceiverId.value.trim() : "",
          source_type: "navic_receiver",
          satellite_metadata: constellation ? { constellation } : null,
        });
      } catch (err) {
        if (locStatusBadge) {
          locStatusBadge.textContent = "Receiver Error";
          locStatusBadge.className = "badge badge-error";
        }
        if (locSourceLabel) locSourceLabel.textContent = err.message;
      }
    });
  }

  if (routeForm) {
    routeForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!routeOriginSelect.value || !routeDestSelect.value) {
        geoRouteStatus.textContent = "Select both origin and destination coordinates.";
        return;
      }
      const [oLat, oLon] = routeOriginSelect.value.split(",");
      const [dLat, dLon] = routeDestSelect.value.split(",");
      geoRouteBtn.disabled = true;
      geoRouteStatus.textContent = "Querying OSRM road routing service...";
      geoRouteStatus.classList.remove("is-success", "is-error");

      try {
        const resp = await fetch("/api/geo/route", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            origin_lat: Number(oLat),
            origin_lon: Number(oLon),
            dest_lat: Number(dLat),
            dest_lon: Number(dLon),
            district_id: geoDistrictSelect ? geoDistrictSelect.value : null,
          }),
        });
        const data = await resp.json();
        if (!resp.ok || !data.ok) {
          geoRouteStatus.textContent = data.error || "Routing request failed.";
          geoRouteStatus.classList.add("is-error");
          return;
        }

        const r = data.route;
        routeDistance.textContent = `${r.distance_km} km (${r.distance_meters} m)`;
        routeDuration.textContent = `${r.duration_minutes} min`;
        routeWarningText.textContent = r.safety_warning;
        routeHazardCount.textContent =
          `Reported road-hazard / blockage items in district: ${r.reported_road_hazards_count} (unverified/sample: ${r.unverified_road_hazards_count}).`;
        geoRouteResult.hidden = false;
        geoClearRouteBtn.disabled = false;
        geoRouteStatus.textContent = `OSRM route retrieved from ${r.provider}.`;
        geoRouteStatus.classList.add("is-success");

        activeRouteGeometry = r.geometry || null;
        if (routeLayerGroup && window.L && r.geometry) {
          routeLayerGroup.clearLayers();
          const line = window.L.geoJSON(r.geometry, {
            style: { color: "#fbbf24", weight: 4, dashArray: "8 4" },
          }).addTo(routeLayerGroup);
          if (leafletMap && line.getBounds && line.getBounds().isValid()) {
            leafletMap.fitBounds(line.getBounds(), { padding: [24, 24] });
          }
        } else if (fallbackSvgActive) {
          renderFallbackSvgMap();
        }
      } catch (_err) {
        geoRouteStatus.textContent = "Network error while contacting routing API.";
        geoRouteStatus.classList.add("is-error");
      } finally {
        geoRouteBtn.disabled = false;
      }
    });
  }

  if (geoClearRouteBtn) {
    geoClearRouteBtn.addEventListener("click", () => {
      activeRouteGeometry = null;
      if (routeLayerGroup) routeLayerGroup.clearLayers();
      if (fallbackSvgActive) renderFallbackSvgMap();
      if (geoRouteResult) geoRouteResult.hidden = true;
      geoClearRouteBtn.disabled = true;
      geoRouteStatus.textContent = "Route overlay cleared.";
      geoRouteStatus.classList.remove("is-success", "is-error");
    });
  }

  if (evForm) {
    evForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      geoEvidenceStatus.classList.remove("is-success", "is-error");
      try {
        const resp = await fetch("/api/geo/evidence", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            district_id: geoDistrictSelect ? geoDistrictSelect.value : "kendrapara",
            evidence_type: evType ? evType.value : "flood_observations",
            title: evTitle ? evTitle.value.trim() : "",
            source: evSource ? evSource.value.trim() : "",
            latitude: evLat ? evLat.value : "",
            longitude: evLon ? evLon.value : "",
            description: evDesc ? evDesc.value.trim() : "",
            stored_filename: evLinkImage && evLinkImage.checked ? stagedFilename : null,
          }),
        });
        const data = await resp.json();
        if (!resp.ok || !data.ok) {
          geoEvidenceStatus.textContent = data.error || "Could not record field report.";
          geoEvidenceStatus.classList.add("is-error");
          return;
        }
        if (evTitle) evTitle.value = "";
        if (evDesc) evDesc.value = "";
        geoEvidenceStatus.textContent =
          `Recorded ${data.evidence.id} (${data.evidence.verification_status}). Responders must verify before dispatch.`;
        geoEvidenceStatus.classList.add("is-success");
        invalidateCachedViews();
        markDemoStep("observe");
        await selectDistrictAndLoadEvidence(geoDistrictSelect ? geoDistrictSelect.value : "kendrapara");
        markDemoStep("map");
      } catch (_err) {
        geoEvidenceStatus.textContent = "Network error while submitting field report.";
        geoEvidenceStatus.classList.add("is-error");
      }
    });
  }

  async function openMemoryRecordDetail(recordId) {
    if (!memDetailCard) return;
    try {
      const resp = await fetch(`/api/memory/records/${encodeURIComponent(recordId)}`);
      const data = await resp.json();
      if (!resp.ok || !data.ok) return;
      const r = data.record;
      memDetailTitle.textContent = r.title;
      memDetailStatus.textContent = r.verification_status;
      memDetailStatus.className =
        r.verification_status === "verified" ? "badge badge-operational" : "badge badge-pending";
      memDetailDesc.textContent = r.description;
      memDetailId.textContent = r.id;
      memDetailCoords.textContent = `${r.district_name} (${r.latitude}, ${r.longitude})`;
      memDetailSource.textContent = r.source;
      memDetailTime.textContent = r.timestamp;

      if (r.image_available && r.preview_url) {
        memDetailImg.src = r.preview_url;
        memDetailImg.hidden = false;
        memDetailImgMsg.hidden = true;
      } else {
        memDetailImg.hidden = true;
        memDetailImg.removeAttribute("src");
        memDetailImgMsg.hidden = false;
        memDetailImgMsg.textContent = r.stored_filename
          ? `Linked image (${r.stored_filename}) is no longer present in temporary storage.`
          : "No image attached to this observation.";
      }
      memDetailCard.hidden = false;
    } catch (_err) {
      // Ignore transient network errors
    }
  }

  function renderMemoryDashboard(data) {
    const stats = data.stats || {};
    if (memDeploymentNotice && data.deployment_notice) {
      memDeploymentNotice.textContent = data.deployment_notice;
    }
    if (memTotalCount) memTotalCount.textContent = String(stats.total_records || 0);
    if (memVerifiedSummary) {
      memVerifiedSummary.textContent = `${stats.verified_count || 0} Verified · ${stats.unverified_count || 0} Unverified`;
    }
    if (memProximityBadge) {
      memProximityBadge.textContent = `${data.proximity_threshold_meters || 500} m radius`;
    }
    if (memClustersCount) {
      memClustersCount.textContent = String(stats.location_clusters_count || 0);
    }

    if (memDailySeries) {
      memDailySeries.replaceChildren();
      const series = stats.observations_over_time || [];
      if (series.length === 0) {
        const li = document.createElement("li");
        li.textContent = "No observations recorded yet.";
        memDailySeries.appendChild(li);
      } else {
        series.forEach((pt) => {
          const li = document.createElement("li");
          li.textContent = `${pt.date}: ${pt.count} observation(s)`;
          memDailySeries.appendChild(li);
        });
      }
    }

    const records = data.records || [];
    const pag = data.pagination || { page: 1, total_pages: 1, total_records: records.length, has_prev: false, has_next: false };
    if (memTimelineBadge) {
      memTimelineBadge.textContent = `${records.length} of ${pag.total_records} record(s)`;
    }
    if (memPageInfo) memPageInfo.textContent = `Page ${pag.page} of ${pag.total_pages}`;
    if (memPrevBtn) memPrevBtn.disabled = !pag.has_prev;
    if (memNextBtn) memNextBtn.disabled = !pag.has_next;

    if (memTimelineTbody) {
      memTimelineTbody.replaceChildren();
      if (records.length === 0) {
        const tr = document.createElement("tr");
        const td = document.createElement("td");
        td.colSpan = 5;
        td.textContent = "No evidence records match the current filters.";
        tr.appendChild(td);
        memTimelineTbody.appendChild(tr);
      } else {
        const frag = document.createDocumentFragment();
        records.forEach((rec) => {
          const tr = document.createElement("tr");

          const tdId = document.createElement("td");
          tdId.textContent = rec.id;

          const tdDist = document.createElement("td");
          tdDist.textContent = `${rec.district_name} (${rec.latitude}, ${rec.longitude})`;

          const tdTitle = document.createElement("td");
          const strong = document.createElement("strong");
          strong.textContent = rec.title;
          const catDiv = document.createElement("div");
          catDiv.textContent = `${rec.evidence_category}${rec.image_available ? " · Image attached" : ""}`;
          tdTitle.appendChild(strong);
          tdTitle.appendChild(catDiv);

          const tdSrc = document.createElement("td");
          const sDiv = document.createElement("div");
          sDiv.textContent = rec.source;
          const tDiv = document.createElement("div");
          tDiv.textContent = rec.timestamp;
          tdSrc.appendChild(sDiv);
          tdSrc.appendChild(tDiv);

          const tdAct = document.createElement("td");
          const badge = document.createElement("span");
          badge.className =
            rec.verification_status === "verified" ? "badge badge-operational" : "badge badge-pending";
          badge.textContent = rec.verification_status;
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "btn btn-ghost btn-sm";
          btn.textContent = "Inspect";
          btn.addEventListener("click", () => openMemoryRecordDetail(rec.id));
          tdAct.appendChild(badge);
          tdAct.appendChild(document.createTextNode(" "));
          tdAct.appendChild(btn);

          tr.appendChild(tdId);
          tr.appendChild(tdDist);
          tr.appendChild(tdTitle);
          tr.appendChild(tdSrc);
          tr.appendChild(tdAct);
          frag.appendChild(tr);
        });
        memTimelineTbody.appendChild(frag);
      }
    }

    const groups = data.location_groups || [];
    if (memClustersList) {
      memClustersList.replaceChildren();
      if (groups.length === 0) {
        const p = document.createElement("p");
        p.className = "field-help";
        p.textContent = "No location clusters recorded yet.";
        memClustersList.appendChild(p);
      } else {
        groups.forEach((grp) => {
          const card = document.createElement("div");
          card.className = "mem-cluster-card";
          const head = document.createElement("div");
          head.className = "mem-cluster-head";
          const title = document.createElement("strong");
          title.textContent = `${grp.cluster_id} · ${grp.district_name} (${grp.anchor_lat}, ${grp.anchor_lon})`;
          const badge = document.createElement("span");
          badge.className = "badge badge-operational";
          badge.textContent = `${grp.records_count} obs · max ${grp.max_distance_meters} m`;
          head.appendChild(title);
          head.appendChild(badge);

          const note = document.createElement("p");
          note.className = "field-help";
          note.textContent =
            `Grouped within ${grp.proximity_threshold_meters} m threshold · Images available: ${grp.comparable_images_count}`;

          card.appendChild(head);
          card.appendChild(note);

          const imgRecs = (grp.records || []).filter((r) => r.image_available);
          if (imgRecs.length >= 2) {
            const cmpBtn = document.createElement("button");
            cmpBtn.type = "button";
            cmpBtn.className = "btn btn-ghost btn-sm";
            cmpBtn.textContent = "Load First 2 Images into Comparison";
            cmpBtn.addEventListener("click", () => {
              if (memCompareA) memCompareA.value = imgRecs[0].id;
              if (memCompareB) memCompareB.value = imgRecs[1].id;
            });
            card.appendChild(cmpBtn);
          }

          memClustersList.appendChild(card);
        });
      }
    }

    if (memCompareA && memCompareB) {
      const withImgs = records.filter((r) => r.image_available);
      const prevA = memCompareA.value;
      const prevB = memCompareB.value;
      memCompareA.replaceChildren();
      memCompareB.replaceChildren();

      if (withImgs.length === 0) {
        const optA = document.createElement("option");
        optA.value = "";
        optA.textContent = "No records with available images";
        const optB = optA.cloneNode(true);
        memCompareA.appendChild(optA);
        memCompareB.appendChild(optB);
      } else {
        withImgs.forEach((r) => {
          const label = `${r.id} · ${r.title} (${r.latitude}, ${r.longitude}) [${r.timestamp.slice(0, 16)}]`;
          const optA = document.createElement("option");
          optA.value = r.id;
          optA.textContent = label;
          const optB = optA.cloneNode(true);
          memCompareA.appendChild(optA);
          memCompareB.appendChild(optB);
        });
        if (prevA && withImgs.some((r) => r.id === prevA)) memCompareA.value = prevA;
        if (prevB && withImgs.some((r) => r.id === prevB)) {
          memCompareB.value = prevB;
        } else if (withImgs.length >= 2) {
          memCompareB.value = withImgs[1].id;
        }
      }
    }
  }

  async function loadDisasterMemory() {
    if (!memTimelineTbody) return;
    if (memoryAbortCtrl) memoryAbortCtrl.abort();
    memoryAbortCtrl = new AbortController();
    const params = new URLSearchParams();
    params.set("page", String(memoryPage));
    params.set("per_page", "25");
    if (memDistrictFilter && memDistrictFilter.value) params.set("district", memDistrictFilter.value);
    if (memCategoryFilter && memCategoryFilter.value) params.set("category", memCategoryFilter.value);
    if (memSortSelect && memSortSelect.value) params.set("sort", memSortSelect.value);
    if (memProximityInput && memProximityInput.value) params.set("proximity_m", memProximityInput.value);

    try {
      const resp = await fetch(`/api/memory/records?${params.toString()}`, {
        cache: "no-store",
        signal: memoryAbortCtrl.signal,
      });
      const data = await resp.json();
      if (resp.ok && data.ok) {
        memoryDirty = false;
        renderMemoryDashboard(data);
        if ((data.records || []).length > 0) {
          markDemoStep("memory");
        }
      }
    } catch (err) {
      if (err && err.name === "AbortError") return;
    }
  }

  const debouncedMemoryReload = debounce(() => {
    memoryPage = 1;
    loadDisasterMemory();
  }, 250);

  [memDistrictFilter, memCategoryFilter, memSortSelect].forEach((el) => {
    if (el) {
      el.addEventListener("change", () => {
        memoryPage = 1;
        loadDisasterMemory();
      });
    }
  });
  if (memProximityInput) {
    memProximityInput.addEventListener("input", debouncedMemoryReload);
    memProximityInput.addEventListener("change", debouncedMemoryReload);
  }
  if (memRefreshBtn) memRefreshBtn.addEventListener("click", loadDisasterMemory);
  if (memPrevBtn) {
    memPrevBtn.addEventListener("click", () => {
      if (memoryPage > 1) {
        memoryPage -= 1;
        loadDisasterMemory();
      }
    });
  }
  if (memNextBtn) {
    memNextBtn.addEventListener("click", () => {
      memoryPage += 1;
      loadDisasterMemory();
    });
  }

  if (memCreateForm) {
    memCreateForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      memCreateStatus.classList.remove("is-success", "is-error");
      try {
        const resp = await fetch("/api/memory/records", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            district_id: memNewDistrict ? memNewDistrict.value : "kendrapara",
            evidence_category: memNewCategory ? memNewCategory.value : "flood_observations",
            title: memNewTitle ? memNewTitle.value.trim() : "",
            source: memNewSource ? memNewSource.value.trim() : "",
            latitude: memNewLat ? memNewLat.value : "",
            longitude: memNewLon ? memNewLon.value : "",
            timestamp: memNewTime ? memNewTime.value.trim() : "",
            description: memNewDesc ? memNewDesc.value.trim() : "",
            stored_filename: memLinkImage && memLinkImage.checked ? stagedFilename : null,
          }),
        });
        const data = await resp.json();
        if (!resp.ok || !data.ok) {
          memCreateStatus.textContent = data.error || "Failed to save observation.";
          memCreateStatus.classList.add("is-error");
          return;
        }
        if (memNewTitle) memNewTitle.value = "";
        if (memNewDesc) memNewDesc.value = "";
        memCreateStatus.textContent = `Saved ${data.record.id} (${data.record.verification_status}).`;
        memCreateStatus.classList.add("is-success");
        invalidateCachedViews();
        markDemoStep("observe");
        markDemoStep("memory");
        memoryPage = 1;
        await loadDisasterMemory();
      } catch (_err) {
        memCreateStatus.textContent = "Network error while saving observation.";
        memCreateStatus.classList.add("is-error");
      }
    });
  }

  if (memCompareForm) {
    memCompareForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      memCompareStatus.classList.remove("is-success", "is-error");
      if (memCompareResult) memCompareResult.hidden = true;
      if (!memCompareA.value || !memCompareB.value) {
        memCompareStatus.textContent = "Two records with linked images are required.";
        memCompareStatus.classList.add("is-error");
        return;
      }

      if (memCompareBtn) memCompareBtn.disabled = true;
      try {
        const resp = await fetch("/api/memory/compare", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            record_id_a: memCompareA.value,
            record_id_b: memCompareB.value,
            proximity_meters: memProximityInput ? Number(memProximityInput.value) : 500,
          }),
        });
        const data = await resp.json();
        if (!resp.ok || !data.ok) {
          memCompareStatus.textContent = data.error || "Image comparison failed.";
          memCompareStatus.classList.add("is-error");
          return;
        }

        const a = data.record_a;
        const b = data.record_b;
        memCompareNotice.textContent = data.preliminary_notice;
        memCmpCapA.textContent = `A: ${a.title} (${a.timestamp})`;
        memCmpImgA.src = a.preview_url;
        memCmpMetaA.textContent =
          `${a.dimensions.width}×${a.dimensions.height} ${a.dimensions.format} · Bright ${a.brightness.percent}% · Contrast ${a.contrast.stddev_luminance}`;

        memCmpCapB.textContent = `B: ${b.title} (${b.timestamp})`;
        memCmpImgB.src = b.preview_url;
        memCmpMetaB.textContent =
          `${b.dimensions.width}×${b.dimensions.height} ${b.dimensions.format} · Bright ${b.brightness.percent}% · Contrast ${b.contrast.stddev_luminance}`;

        memCmpBrightDelta.textContent = `${data.deltas.brightness_percent_diff >= 0 ? "+" : ""}${data.deltas.brightness_percent_diff}%`;
        memCmpContrastDelta.textContent = `${data.deltas.contrast_stddev_diff >= 0 ? "+" : ""}${data.deltas.contrast_stddev_diff}`;

        if (data.similarity.comparable) {
          memCmpPixelSim.textContent = `${data.similarity.pixel_similarity_percent}%`;
          memCmpHistSim.textContent = `${data.similarity.histogram_similarity_percent}%`;
        } else {
          memCmpPixelSim.textContent = "Withheld (Incomparable)";
          memCmpHistSim.textContent = "Withheld";
        }
        memCmpNote.textContent =
          `${data.similarity.comparability_note} Distance between observations: ${data.distance_between_records_meters} m.`;
        memCompareResult.hidden = false;
        memCompareStatus.textContent = "Preliminary comparison complete. Human verification required.";
        memCompareStatus.classList.add("is-success");
      } catch (_err) {
        memCompareStatus.textContent = "Network error while comparing images.";
        memCompareStatus.classList.add("is-error");
      } finally {
        if (memCompareBtn) memCompareBtn.disabled = false;
      }
    });
  }

  function renderAgentAssessment(assessment) {
    if (!assessment) return;
    activeAgentRunId = assessment.run_id;
    if (agentExportJsonBtn) agentExportJsonBtn.disabled = false;
    if (agentExportMdBtn) agentExportMdBtn.disabled = false;

    (assessment.agents || []).forEach((ag) => {
      const badgeEl = document.getElementById(`ag-status-${ag.agent_id}`);
      const metaEl = document.getElementById(`ag-meta-${ag.agent_id}`);
      const sumEl = document.getElementById(`ag-summary-${ag.agent_id}`);
      if (badgeEl) {
        badgeEl.textContent = ag.status;
        badgeEl.className =
          ag.status === "completed" ? "badge badge-operational" : "badge badge-pending";
      }
      if (metaEl) {
        metaEl.textContent = `Rule-based · ${ag.duration_ms ?? 0} ms`;
      }
      if (sumEl) {
        sumEl.textContent = ag.summary;
      }
    });

    const pa = assessment.priority_assessment;
    const ov = assessment.incident_overview;
    if (agPriorityScore) agPriorityScore.textContent = `${pa.priority_score} / 100`;
    if (agPriorityMeter) agPriorityMeter.value = pa.priority_score;
    if (agPriorityBadge) {
      agPriorityBadge.textContent = pa.priority_category;
      agPriorityBadge.className = pa.human_verified ? "badge badge-operational" : "badge badge-pending";
    }
    if (agOverviewLine) {
      agOverviewLine.textContent =
        `Run ${assessment.run_id} · ${ov.title} (${ov.district_name}, ${ov.evidence_category}) · Verification: ${ov.verification_status}`;
    }

    if (agFactorsTbody) {
      agFactorsTbody.replaceChildren();
      (pa.factors || []).forEach((f) => {
        const tr = document.createElement("tr");
        const td1 = document.createElement("td");
        td1.textContent = f.label;
        const td2 = document.createElement("td");
        td2.textContent = `${f.weight_percent}%`;
        const td3 = document.createElement("td");
        td3.textContent = `${f.points_awarded}`;
        const td4 = document.createElement("td");
        td4.textContent = f.reason;
        tr.append(td1, td2, td3, td4);
        agFactorsTbody.appendChild(tr);
      });
    }

    const recs = assessment.recommendations || [];
    if (agRecCount) agRecCount.textContent = `${recs.length} action(s)`;
    if (agRecList) {
      agRecList.replaceChildren();
      recs.forEach((r) => {
        const li = document.createElement("li");
        li.className = "agent-rec-item";
        const strong = document.createElement("strong");
        strong.textContent = `[${r.priority}] ${r.action}`;
        const p = document.createElement("p");
        p.className = "card-note";
        p.textContent = `${r.reason} (Agents: ${(r.source_agents || []).join(", ")})`;
        li.append(strong, p);
        agRecList.appendChild(li);
      });
    }

    if (agStructuredOutputs) {
      agStructuredOutputs.replaceChildren();
      (assessment.agents || []).forEach((ag) => {
        const box = document.createElement("div");
        box.className = "agent-detail-box";
        const title = document.createElement("strong");
        title.textContent = `${ag.agent_name} — ${ag.status}`;
        const pre = document.createElement("pre");
        pre.textContent = JSON.stringify(ag, null, 2);
        box.append(title, pre);
        agStructuredOutputs.appendChild(box);
      });
    }

    if (agVerifyCurrent) {
      agVerifyCurrent.textContent = ov.verification_status;
      agVerifyCurrent.className =
        ov.verification_status === "verified" ? "badge badge-operational" : "badge badge-pending";
    }

    const renderList = (ul, items, fallbackText) => {
      if (!ul) return;
      ul.replaceChildren();
      if (!items || items.length === 0) {
        const li = document.createElement("li");
        li.textContent = fallbackText;
        ul.appendChild(li);
        return;
      }
      items.forEach((txt) => {
        const li = document.createElement("li");
        li.textContent = txt;
        ul.appendChild(li);
      });
    };
    renderList(agMissingList, assessment.missing_information, "No missing information flagged.");
    renderList(agLimitationsList, assessment.confidence_limitations, "None reported.");

    const tr = assessment.evidence_traceability || {};
    if (agTraceId) agTraceId.textContent = ov.id;
    if (agTraceSource) agTraceSource.textContent = ov.source;
    if (agTraceTime) agTraceTime.textContent = ov.timestamp;
    if (agTraceContext) {
      agTraceContext.textContent =
        `${(tr.nearby_user_reports || []).length} nearby · ${tr.osm_facilities_count || 0} OSM / ${tr.simulated_demo_facilities_count || 0} demo facilities`;
    }

    if (agentResultsPanel) agentResultsPanel.hidden = false;
  }

  async function loadAgentCommandCentre() {
    if (!agentRecordSelect) return;
    if (agentAbortCtrl) agentAbortCtrl.abort();
    agentAbortCtrl = new AbortController();
    const { signal } = agentAbortCtrl;
    try {
      const [recResp, histResp] = await Promise.all([
        fetch("/api/memory/records?page=1&per_page=100", { cache: "no-store", signal }),
        fetch(`/api/agents/history?page=${agentsHistoryPage}&per_page=15`, { cache: "no-store", signal }),
      ]);
      const recData = await recResp.json();
      const histData = await histResp.json();

      if (recResp.ok && recData.ok) {
        const prev = agentRecordSelect.value;
        agentRecordSelect.replaceChildren();
        const records = recData.records || [];
        if (records.length === 0) {
          const opt = document.createElement("option");
          opt.value = "";
          opt.textContent = "No evidence records persisted yet (add one in Geospatial or Disaster Memory)";
          agentRecordSelect.appendChild(opt);
        } else {
          const frag = document.createDocumentFragment();
          records.forEach((r) => {
            const opt = document.createElement("option");
            opt.value = r.id;
            opt.textContent = `${r.id} · ${r.title} (${r.district_name}, ${r.verification_status})`;
            frag.appendChild(opt);
          });
          agentRecordSelect.appendChild(frag);
          if (prev && records.some((r) => r.id === prev)) {
            agentRecordSelect.value = prev;
          }
        }
      }

      if (histResp.ok && histData.ok && agHistoryTbody) {
        const runs = histData.runs || [];
        const pag = histData.pagination || { page: 1, total_pages: 1, total_records: runs.length, has_prev: false, has_next: false };
        if (agHistoryCount) agHistoryCount.textContent = `${pag.total_records} run(s)`;
        if (agPageInfo) agPageInfo.textContent = `Page ${pag.page} of ${pag.total_pages}`;
        if (agPrevBtn) agPrevBtn.disabled = !pag.has_prev;
        if (agNextBtn) agNextBtn.disabled = !pag.has_next;

        agHistoryTbody.replaceChildren();
        if (runs.length === 0) {
          const tr = document.createElement("tr");
          const td = document.createElement("td");
          td.colSpan = 5;
          td.textContent = "No multi-agent runs executed yet.";
          tr.appendChild(td);
          agHistoryTbody.appendChild(tr);
        } else {
          const frag = document.createDocumentFragment();
          runs.forEach((run) => {
            const tr = document.createElement("tr");
            const td1 = document.createElement("td");
            td1.textContent = run.run_id;
            const td2 = document.createElement("td");
            td2.textContent = run.record_id;
            const td3 = document.createElement("td");
            td3.textContent = `${run.priority_score} / 100`;
            const td4 = document.createElement("td");
            td4.textContent = run.priority_category;
            const td5 = document.createElement("td");
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "btn btn-ghost btn-sm";
            btn.textContent = "Load";
            btn.addEventListener("click", async () => {
              const r = await fetch(`/api/agents/runs/${encodeURIComponent(run.run_id)}`);
              const d = await r.json();
              if (r.ok && d.ok) renderAgentAssessment(d);
            });
            td5.append(document.createTextNode(`${run.executed_at_utc} `), btn);
            tr.append(td1, td2, td3, td4, td5);
            frag.appendChild(tr);
          });
          agHistoryTbody.appendChild(frag);
        }
        agentsDirty = false;
      }
    } catch (err) {
      if (err && err.name === "AbortError") return;
    }
  }

  if (agentRefreshBtn) {
    agentRefreshBtn.addEventListener("click", loadAgentCommandCentre);
  }
  if (agPrevBtn) {
    agPrevBtn.addEventListener("click", () => {
      if (agentsHistoryPage > 1) {
        agentsHistoryPage -= 1;
        loadAgentCommandCentre();
      }
    });
  }
  if (agNextBtn) {
    agNextBtn.addEventListener("click", () => {
      agentsHistoryPage += 1;
      loadAgentCommandCentre();
    });
  }

  if (agentRunBtn) {
    agentRunBtn.addEventListener("click", async () => {
      const recordId = agentRecordSelect ? agentRecordSelect.value : "";
      if (!recordId) {
        agentPipelineStatus.textContent = "Create or select an evidence record before running assessment.";
        agentPipelineStatus.className = "status-banner is-error";
        return;
      }

      agentRunBtn.disabled = true;
      agentPipelineStatus.textContent = "Executing 5 explainable rule-based agents...";
      agentPipelineStatus.className = "status-banner";

      try {
        const resp = await fetch("/api/agents/assess", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            record_id: recordId,
            proximity_meters: agentProximityInput ? Number(agentProximityInput.value) : 500,
          }),
        });
        const data = await resp.json();
        if (!resp.ok || !data.ok) {
          agentPipelineStatus.textContent = data.error || "Assessment pipeline failed.";
          agentPipelineStatus.className = "status-banner is-error";
          return;
        }
        renderAgentAssessment(data);
        markDemoStep("agents");
        markDemoStep("priority");
        agentsDirty = true;
        agentsHistoryPage = 1;
        agentPipelineStatus.textContent =
          `Pipeline completed (${data.run_id}). Priority: ${data.priority_assessment.priority_score}/100.`;
        agentPipelineStatus.className = "status-banner is-success";
        await loadAgentCommandCentre();
      } catch (_err) {
        agentPipelineStatus.textContent = "Network error while running multi-agent pipeline.";
        agentPipelineStatus.className = "status-banner is-error";
      } finally {
        agentRunBtn.disabled = false;
      }
    });
  }

  agVerifyButtons.forEach((btn) => {
    btn.addEventListener("click", async () => {
      const recordId = (agTraceId && agTraceId.textContent !== "—")
        ? agTraceId.textContent
        : (agentRecordSelect ? agentRecordSelect.value : "");
      if (!recordId) return;

      const statusVal = btn.dataset.verifyStatus;
      try {
        const resp = await fetch(`/api/memory/records/${encodeURIComponent(recordId)}/verify`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            verification_status: statusVal,
            verifier_note: agVerifyNote ? agVerifyNote.value.trim() : "",
          }),
        });
        const data = await resp.json();
        if (!resp.ok || !data.ok) {
          agVerifyStatusBanner.textContent = data.error || "Verification update failed.";
          agVerifyStatusBanner.className = "status-banner is-error";
          return;
        }
        if (agVerifyCurrent) {
          agVerifyCurrent.textContent = data.record.verification_status;
          agVerifyCurrent.className =
            data.record.verification_status === "verified" ? "badge badge-operational" : "badge badge-pending";
        }
        agVerifyStatusBanner.textContent =
          `Record ${recordId} updated to '${data.record.verification_status}'. Click 'Run 5-Agent Assessment' to recompute priority score.`;
        agVerifyStatusBanner.className = "status-banner is-success";
        invalidateCachedViews();
        await loadAgentCommandCentre();
      } catch (_err) {
        agVerifyStatusBanner.textContent = "Network error while updating verification status.";
        agVerifyStatusBanner.className = "status-banner is-error";
      }
    });
  });

  if (agentExportJsonBtn) {
    agentExportJsonBtn.addEventListener("click", () => {
      if (activeAgentRunId) {
        markDemoStep("export");
        window.location.href = `/api/agents/runs/${encodeURIComponent(activeAgentRunId)}/export?format=json`;
      }
    });
  }

  if (agentExportMdBtn) {
    agentExportMdBtn.addEventListener("click", () => {
      if (activeAgentRunId) {
        markDemoStep("export");
        window.location.href = `/api/agents/runs/${encodeURIComponent(activeAgentRunId)}/export?format=markdown`;
      }
    });
  }

  refreshHealth();
})();
