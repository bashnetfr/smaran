// Caregiver dashboard interactions: live Life Card preview, browser webcam,
// photo capture, enrolment uploads, and voice recordings. No framework needed.

(function () {
  "use strict";

  // -------------------------------------------------------------------------
  // Life Card live preview
  // -------------------------------------------------------------------------
  function fieldValue(name) {
    const input = document.querySelector('[data-field="' + name + '"]');
    return input ? input.value.trim() : "";
  }

  function selectedLevel() {
    const checked = document.querySelector('input[name="cue_level"]:checked');
    return checked ? parseInt(checked.value, 10) || 1 : 1;
  }

  function setText(selector, text) {
    const element = document.querySelector(selector);
    if (element) element.textContent = text;
  }

  function toggle(selector, visible) {
    const element = document.querySelector(selector);
    if (element) element.style.display = visible ? "" : "none";
  }

  function updatePreview() {
    const name = fieldValue("preferred_name");
    const relationship = fieldValue("relationship");
    const cue = fieldValue("memory_cue");
    const level = selectedLevel();

    setText("[data-preview-name]", name || "Preferred name");
    setText("[data-preview-relationship]", relationship);
    setText("[data-preview-cue]", cue);

    toggle("[data-preview-relationship]", level >= 2 && relationship !== "");
    toggle("[data-preview-cue]", level >= 3 && cue !== "");
    toggle("[data-preview-empty]", !name && !relationship && !cue);
  }

  function initEditor() {
    const fields = document.querySelectorAll("[data-field]");
    if (!fields.length) return;
    fields.forEach(function (field) {
      field.addEventListener("input", updatePreview);
      field.addEventListener("change", updatePreview);
    });
    document.querySelectorAll('input[name="cue_level"]').forEach(function (radio) {
      radio.addEventListener("change", updatePreview);
    });
    updatePreview();
  }

  function initPhotoPreviews() {
    document.querySelectorAll("input[type=file][data-photo-input]").forEach(function (input) {
      input.addEventListener("change", function () {
        const file = input.files && input.files[0];
        if (!file) return;
        const form = input.closest("form");
        const preview = form ? form.querySelector("[data-photo-preview]") : null;
        if (preview) preview.src = URL.createObjectURL(file);
      });
    });
  }

  // -------------------------------------------------------------------------
  // Browser webcam (getUserMedia) + capture
  // -------------------------------------------------------------------------
  let cameraStream = null;

  function setCameraStatus(state, message) {
    const badge = document.querySelector("[data-camera-badge]");
    const hint = document.querySelector("[data-camera-hint]");
    const startBtn = document.querySelector("[data-camera-start]");

    if (badge) {
      badge.textContent = state === "on" ? "Camera on" : "Camera off";
      badge.classList.toggle("off", state !== "on");
    }
    if (hint) {
      if (state === "on") {
        hint.textContent = "Camera is on. The live check looks for one sharp, well-lit face — a green box means ready to capture. Frames are checked on this computer only and are not saved.";
      } else {
        hint.textContent =
          message || "Camera is off. Click “Enable camera” and allow access when your browser asks.";
      }
    }
    if (startBtn) startBtn.style.display = state === "on" ? "none" : "";
  }

  async function startCamera() {
    const video = document.querySelector("[data-webcam]");
    if (!video) return;

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      stopLiveCheck();
      setCameraStatus("error", "This browser does not support camera access. Try a recent Chrome, Firefox, or Safari.");
      return;
    }

    setCameraStatus("off", "Asking for camera permission…");
    try {
      cameraStream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: "user" },
        audio: false,
      });
      video.srcObject = cameraStream;
      await video.play().catch(function () {});
      setCameraStatus("on");
      startLiveCheck();
    } catch (error) {
      stopLiveCheck();
      const reasons = {
        NotAllowedError: "Camera permission was blocked. Click the camera icon in your browser's address bar, allow access, then press Enable camera.",
        PermissionDeniedError: "Camera permission was blocked. Allow access in your browser settings and try again.",
        NotFoundError: "No webcam was found. Connect a camera and try again.",
        DevicesNotFoundError: "No webcam was found. Connect a camera and try again.",
        NotReadableError: "The camera is already in use by another app. Close it and try again.",
        OverconstrainedError: "This camera does not support the requested settings.",
      };
      setCameraStatus("error", reasons[error.name] || "Could not start the camera: " + error.message);
    }
  }

  // -------------------------------------------------------------------------
  // Live enrolment-quality check: throttled frames -> /camera/analyze.
  // The server verdict uses the same gate as enrolment, so a green box
  // (ready) means "this frame would be embedded". Capture stays disabled
  // until then (with a Capture anyway override), unless the check itself
  // is unavailable — then capture falls back to the previous flow.
  // -------------------------------------------------------------------------
  let liveTimer = null;
  let liveInFlight = false;
  let liveVerdict = null;
  let liveState = "off"; // off | starting | ready | warn | unavailable
  let liveFrameSize = { width: 0, height: 0 };
  let captureInFlight = false;
  let overlayTracks = [];
  let overlayLoopStarted = false;

  function grabFrameCanvas() {
    const video = document.querySelector("[data-webcam]");
    if (!video || video.readyState < 2 || !video.videoWidth) return null;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const context = canvas.getContext("2d");
    // Match the mirrored preview, so boxes line up with what is on screen
    // and the saved photo looks how it did on screen.
    context.translate(canvas.width, 0);
    context.scale(-1, 1);
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    return canvas;
  }

  function setLiveBanner(state, text) {
    const banner = document.querySelector("[data-live-banner]");
    if (!banner) return;
    if (banner.dataset.state === state && banner.textContent === text) return;
    banner.dataset.state = state;
    banner.textContent = text;
  }

  function renderLiveChecklist(checks, waitingText) {
    document.querySelectorAll("[data-live-check]").forEach(function (row) {
      const check = checks ? checks[row.dataset.liveCheck] : null;
      const state = check ? check.state || "unknown" : "unknown";
      const detail = check ? check.message || "" : waitingText || "";
      row.dataset.state = state;
      const icon = row.querySelector(".live-check-icon");
      if (icon) icon.textContent = state === "pass" ? "✓" : state === "fail" ? "!" : "–";
      const detailEl = row.querySelector("[data-live-detail]");
      if (detailEl && detailEl.textContent !== detail) detailEl.textContent = detail;
    });
  }

  function updateCaptureGate() {
    const captureBtn = document.querySelector("[data-capture-photo]");
    const anywayBtn = document.querySelector("[data-capture-anyway]");
    let enabled = false;
    let showAnyway = false;
    if (cameraStream && !captureInFlight) {
      if (liveVerdict && liveVerdict.ready) enabled = true;
      else if (liveState === "unavailable") enabled = true;
      else if (liveVerdict || liveState === "starting") showAnyway = true;
    }
    if (captureBtn) captureBtn.disabled = !enabled;
    if (anywayBtn) anywayBtn.hidden = !showAnyway;
  }

  function stopLiveCheck() {
    if (liveTimer) {
      clearTimeout(liveTimer);
      liveTimer = null;
    }
    liveVerdict = null;
    liveState = "off";
    liveFrameSize = { width: 0, height: 0 };
    overlayTracks = [];
    setLiveBanner("off", "Live check starts when the camera is on");
    renderLiveChecklist(null, "Waiting for the camera");
    updateCaptureGate();
  }

  function startLiveCheck() {
    liveState = "starting";
    setLiveBanner("starting", "Starting live check…");
    renderLiveChecklist(null, "Starting…");
    updateCaptureGate();
    scheduleLiveTick(150);
  }

  function scheduleLiveTick(delay) {
    if (liveTimer) clearTimeout(liveTimer);
    liveTimer = setTimeout(liveTick, delay);
  }

  function cameraSectionVisible() {
    const sections = document.querySelectorAll('[data-life-section="camera"]');
    if (!sections.length) return true;
    return Array.prototype.some.call(sections, function (section) { return !section.hidden; });
  }

  function applyLiveVerdict(data) {
    liveVerdict = data;
    liveState = data.ready ? "ready" : "warn";
    liveFrameSize = { width: data.width || 0, height: data.height || 0 };
    if (data.ready) {
      setLiveBanner("ready", "✓ Ready to capture — this photo should enrol");
    } else {
      const first = data.issues && data.issues[0];
      setLiveBanner("warn", first ? first.message : "Not ready yet — see the checklist");
    }
    renderLiveChecklist(data.checks, "");
    updateOverlayTargets(data);
    updateCaptureGate();
  }

  function applyLiveUnavailable(data) {
    liveVerdict = null;
    overlayTracks = [];
    if (data && data.starting) {
      liveState = "starting";
      setLiveBanner("starting", "Starting live check…");
      renderLiveChecklist(null, "Starting…");
    } else {
      liveState = "unavailable";
      setLiveBanner("warn", "Live check unavailable — photos are still checked after capture");
      renderLiveChecklist(null, "Live check unavailable");
    }
    updateCaptureGate();
  }

  async function liveTick() {
    liveTimer = null;
    if (!cameraStream) return;
    if (document.hidden || !cameraSectionVisible()) {
      scheduleLiveTick(800);
      return;
    }
    if (liveInFlight) {
      scheduleLiveTick(250);
      return;
    }
    const canvas = grabFrameCanvas();
    if (!canvas) {
      scheduleLiveTick(400);
      return;
    }
    liveInFlight = true;
    let delay = 1200;
    try {
      const blob = await new Promise(function (resolve) {
        canvas.toBlob(resolve, "image/jpeg", 0.92);
      });
      if (!blob) throw new Error("blank frame");
      const formData = new FormData();
      formData.append("frame", blob, "frame.jpg");
      const response = await fetch("/camera/analyze", { method: "POST", body: formData });
      let data = null;
      try {
        data = await response.json();
      } catch (error) {
        data = null;
      }
      if (data && data.ok) {
        delay = 250;
        applyLiveVerdict(data);
      } else if (data && data.available === false) {
        delay = data.starting ? 900 : 2000;
        applyLiveUnavailable(data);
      } else {
        delay = 800; // unreadable frame: keep the last verdict
      }
    } catch (error) {
      applyLiveUnavailable({ starting: false });
    } finally {
      liveInFlight = false;
    }
    if (cameraStream) scheduleLiveTick(delay);
  }

  // Face boxes: targets arrive a few times a second; a rAF loop lerps the
  // drawn boxes toward them so they track heads smoothly instead of jumping.
  function updateOverlayTargets(data) {
    const now = performance.now();
    const faces = data.faces || [];
    const used = new Set();
    const maxDist = Math.max(data.width || 0, data.height || 0) * 0.35;
    faces.forEach(function (face) {
      const target = face.box;
      const cx = (target[0] + target[2]) / 2;
      const cy = (target[1] + target[3]) / 2;
      let bestIndex = -1;
      let bestDist = Infinity;
      overlayTracks.forEach(function (track, index) {
        if (used.has(index)) return;
        const tx = (track.targetBox[0] + track.targetBox[2]) / 2;
        const ty = (track.targetBox[1] + track.targetBox[3]) / 2;
        const dist = Math.hypot(tx - cx, ty - cy);
        if (dist < bestDist) {
          bestDist = dist;
          bestIndex = index;
        }
      });
      const style = face.is_main ? (data.ready ? "ready" : "warn") : "other";
      if (bestIndex >= 0 && bestDist < maxDist) {
        used.add(bestIndex);
        const track = overlayTracks[bestIndex];
        track.targetBox = target.slice();
        track.style = style;
        track.label = face.label || "";
        track.seenAt = now;
      } else {
        overlayTracks.push({
          box: target.slice(),
          targetBox: target.slice(),
          style: style,
          label: face.label || "",
          seenAt: now,
        });
      }
    });
  }

  function roundRectPath(ctx, x, y, w, h, r) {
    ctx.beginPath();
    if (typeof ctx.roundRect === "function") ctx.roundRect(x, y, w, h, r);
    else ctx.rect(x, y, w, h);
  }

  function drawOverlay() {
    const view = document.querySelector("[data-camera-view]");
    const canvas = document.querySelector("[data-camera-overlay]");
    if (!view || !canvas) return;
    const wCss = view.clientWidth;
    const hCss = view.clientHeight;
    if (!wCss || !hCss) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const bw = Math.round(wCss * dpr);
    const bh = Math.round(hCss * dpr);
    if (canvas.width !== bw || canvas.height !== bh) {
      canvas.width = bw;
      canvas.height = bh;
    }
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, wCss, hCss);
    if (!liveFrameSize.width || !overlayTracks.length) return;

    const now = performance.now();
    overlayTracks = overlayTracks.filter(function (track) { return now - track.seenAt < 900; });
    // The video uses object-fit: cover, so map frame -> view with the same
    // scale-and-centre-crop maths (the analysed frame is already mirrored,
    // exactly like the preview, so no horizontal flip is needed here).
    const scale = Math.max(wCss / liveFrameSize.width, hCss / liveFrameSize.height);
    const offX = (wCss - liveFrameSize.width * scale) / 2;
    const offY = (hCss - liveFrameSize.height * scale) / 2;

    overlayTracks.forEach(function (track) {
      for (let i = 0; i < 4; i++) track.box[i] += (track.targetBox[i] - track.box[i]) * 0.4;
      const x = offX + track.box[0] * scale;
      const y = offY + track.box[1] * scale;
      const w = (track.box[2] - track.box[0]) * scale;
      const h = (track.box[3] - track.box[1]) * scale;
      if (w <= 0 || h <= 0) return;
      const colors = { ready: "#2fbf71", warn: "#f2a93b", other: "rgba(242,169,59,0.9)" };
      const color = colors[track.style] || colors.warn;

      ctx.save();
      if (track.style === "ready") {
        ctx.fillStyle = "rgba(47,191,113,0.10)";
        roundRectPath(ctx, x, y, w, h, 10);
        ctx.fill();
      }
      ctx.strokeStyle = color;
      ctx.lineWidth = track.style === "other" ? 2 : 3;
      if (track.style === "other") ctx.setLineDash([7, 5]);
      roundRectPath(ctx, x, y, w, h, 10);
      ctx.stroke();
      ctx.restore();

      if (track.label) {
        ctx.font = "600 12px Inter, sans-serif";
        const tw = ctx.measureText(track.label).width + 16;
        let lx = Math.max(4, Math.min(x, wCss - tw - 4));
        let ly = y - 26;
        if (ly < 4) ly = y + 8;
        ctx.fillStyle = color;
        roundRectPath(ctx, lx, ly, tw, 20, 10);
        ctx.fill();
        ctx.fillStyle = "#10201c";
        ctx.textBaseline = "middle";
        ctx.fillText(track.label, lx + 8, ly + 11);
      }
    });
  }

  function startOverlayLoop() {
    if (overlayLoopStarted) return;
    overlayLoopStarted = true;
    const loop = function () {
      drawOverlay();
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
  }

  function stopCamera() {
    if (cameraStream) {
      cameraStream.getTracks().forEach(function (track) { track.stop(); });
      cameraStream = null;
    }
    stopLiveCheck();
  }

  function appendCapturedThumb(data, personId) {
    const gallery = document.querySelector("[data-enrolment-gallery]");
    if (!gallery) return;

    const wrap = document.createElement("div");
    wrap.className = "thumb";
    wrap.setAttribute("data-photo-id", data.id);

    const img = document.createElement("img");
    img.src = data.url;
    img.alt = "Captured photo";
    wrap.appendChild(img);

    const actions = document.createElement("div");
    actions.className = "thumb-actions";

    const primaryForm = document.createElement("form");
    primaryForm.method = "post";
    primaryForm.action = "/people/" + personId + "/photos/" + data.id + "/primary";
    const primaryButton = document.createElement("button");
    primaryButton.className = "thumb-btn";
    primaryButton.type = "submit";
    primaryButton.title = "Use as profile photo";
    primaryButton.setAttribute("aria-label", "Use as profile photo");
    primaryButton.textContent = "★";
    primaryForm.appendChild(primaryButton);

    const deleteForm = document.createElement("form");
    deleteForm.method = "post";
    deleteForm.action = "/people/" + personId + "/photos/" + data.id + "/delete";
    deleteForm.dataset.confirm = "Remove this photo? The file will be deleted from this computer.";
    deleteForm.dataset.confirmTitle = "Remove photo?";
    deleteForm.dataset.confirmAction = "Remove photo";
    const deleteButton = document.createElement("button");
    deleteButton.className = "thumb-btn danger";
    deleteButton.type = "submit";
    deleteButton.title = "Delete photo";
    deleteButton.setAttribute("aria-label", "Delete photo");
    deleteButton.textContent = "×";
    deleteForm.appendChild(deleteButton);

    actions.appendChild(primaryForm);
    actions.appendChild(deleteForm);
    wrap.appendChild(actions);
    gallery.appendChild(wrap);

    const empty = document.querySelector("[data-gallery-empty]");
    if (empty) empty.style.display = "none";
    const count = document.querySelector("[data-photo-count]");
    if (count) count.textContent = data.count;
  }

  function capturePhoto(button, force) {
    const video = document.querySelector("[data-webcam]");
    const status = document.querySelector("[data-capture-status]");
    const personId = button.getAttribute("data-person-id");

    if (!video || !cameraStream || video.readyState < 2) {
      if (status) status.textContent = "Start the camera first, then capture a photo.";
      return;
    }
    if (captureInFlight) return;
    // Capture is only enabled on a green verdict (or when the live check
    // is unavailable); guard here too in case the verdict changed between
    // the last check and the click. "Capture anyway" forces the shot.
    if (!force && liveVerdict && !liveVerdict.ready) {
      const first = liveVerdict.issues && liveVerdict.issues[0];
      if (status) {
        status.textContent = first
          ? first.message
          : "Not ready yet — see the checklist below the camera.";
      }
      return;
    }

    const canvas = grabFrameCanvas();
    if (!canvas) {
      if (status) status.textContent = "Start the camera first, then capture a photo.";
      return;
    }

    if (status) status.textContent = "Saving photo…";
    captureInFlight = true;
    updateCaptureGate();
    canvas.toBlob(function (blob) {
      if (!blob) {
        captureInFlight = false;
        updateCaptureGate();
        return;
      }
      const formData = new FormData();
      formData.append("photo", blob, "capture.png");
      fetch("/people/" + personId + "/photos/capture", {
        method: "POST",
        body: formData,
      })
        .then(function (response) { return response.json(); })
        .then(function (data) {
          captureInFlight = false;
          if (data.ok) {
            appendCapturedThumb(data, personId);
            if (status) {
              let message = data.path
                ? "Photo captured and saved to " + data.path + " (" + data.count + " total)."
                : "Photo captured and saved to the local database (" + data.count + " total).";
              // The server ran the same quality gate on the saved frame:
              // report its verdict now, not after background embedding.
              if (data.quality) {
                message += data.quality.ready
                  ? " Live check: ready ✓"
                  : data.quality.issues && data.quality.issues.length
                    ? " Live check: " + data.quality.issues.join(" ")
                    : "";
              }
              status.textContent = message;
            }
            if (data.recognition) {
              updateRecognitionUI(data.recognition);
              scheduleRecognitionPoll(personId, status);
            }
          } else if (status) {
            status.textContent = data.error || "Could not save the photo.";
          }
          updateCaptureGate();
        })
        .catch(function () {
          captureInFlight = false;
          if (status) status.textContent = "Could not save the photo. Is the server running?";
          updateCaptureGate();
        });
    }, "image/png");
  }

  // Face-model status: the server embeds photos in the background after a
  // camera capture, so poll /recognition until it settles and reflect the
  // outcome in the Photos status panel (and the capture status line).
  function updateRecognitionUI(data) {
    const el = document.querySelector("[data-recognition-status]");
    if (!el || !data) return;
    if (data.state) el.setAttribute("data-recognition-state", data.state);
    const message = el.querySelector("[data-recognition-message]");
    if (message && data.message) message.textContent = data.message;
  }

  function scheduleRecognitionPoll(personId, statusEl) {
    let attempts = 0;
    function tick() {
      attempts += 1;
      fetch("/people/" + personId + "/recognition")
        .then(function (response) {
          return response.json();
        })
        .then(function (data) {
          if (!data.ok) return;
          updateRecognitionUI(data);
          // Only replace the capture line once embedding settles, so it
          // doesn't clobber the just-saved / live-check message.
          if (statusEl && data.message && data.state !== "pending" && data.state !== "running") {
            statusEl.textContent = data.message;
          }
          if ((data.state === "pending" || data.state === "running") && attempts < 40) {
            setTimeout(tick, 1500);
          }
        })
        .catch(function () {
          if (attempts < 40) setTimeout(tick, 3000);
        });
    }
    tick();
  }

  function initRecognitionStatus() {
    const el = document.querySelector("[data-recognition-status]");
    if (!el) return;
    const state = el.getAttribute("data-recognition-state");
    const personId = el.getAttribute("data-person-id");
    if ((state === "pending" || state === "running") && personId) {
      scheduleRecognitionPoll(personId, document.querySelector("[data-capture-status]"));
    }
  }

  function initWebcam() {
    const video = document.querySelector("[data-webcam]");
    if (!video) return;

    const startBtn = document.querySelector("[data-camera-start]");
    if (startBtn) {
      startBtn.addEventListener("click", function () { startCamera(); });
    }
    document.querySelectorAll("[data-capture-photo]").forEach(function (button) {
      button.addEventListener("click", function () { capturePhoto(button, false); });
    });
    document.querySelectorAll("[data-capture-anyway]").forEach(function (button) {
      button.addEventListener("click", function () { capturePhoto(button, true); });
    });
    startOverlayLoop();

    // Ask for permission as soon as the page opens.
    startCamera();
    window.addEventListener("beforeunload", stopCamera);
  }

  // -------------------------------------------------------------------------
  // Voice greeting recording (MediaRecorder)
  // -------------------------------------------------------------------------
  function initVoiceRecorder() {
    const recordBtn = document.querySelector("[data-record-audio]");
    const stopBtn = document.querySelector("[data-stop-audio]");
    if (!recordBtn || !stopBtn) return;

    const status = document.querySelector("[data-record-status]");
    const audio = document.querySelector("[data-audio-preview]");
    const personId = recordBtn.getAttribute("data-person-id");
    let recorder = null;
    let chunks = [];
    let micStream = null;

    function setStatus(message) {
      if (status) status.textContent = message;
    }

    function setRecording(isRecording) {
      recordBtn.disabled = isRecording;
      stopBtn.disabled = !isRecording;
      recordBtn.classList.toggle("recording", isRecording);
    }

    async function uploadRecording(blob) {
      const type = blob.type || "audio/webm";
      let extension = "webm";
      if (type.indexOf("ogg") !== -1) extension = "ogg";
      else if (type.indexOf("mp4") !== -1 || type.indexOf("m4a") !== -1) extension = "m4a";
      else if (type.indexOf("wav") !== -1) extension = "wav";
      else if (type.indexOf("mpeg") !== -1 || type.indexOf("mp3") !== -1) extension = "mp3";

      const formData = new FormData();
      formData.append("audio", blob, "greeting." + extension);
      setStatus("Saving voice greeting…");
      try {
        const response = await fetch("/people/" + personId + "/voice", {
          method: "POST",
          body: formData,
        });
        const data = await response.json();
        if (data.ok) {
          if (audio) {
            audio.src = data.url + "?t=" + Date.now();
            audio.style.display = "";
            audio.play().catch(function () {});
          }
          // Keep the Life Card form in sync so a later save does not clear it.
          const pathInput = document.querySelector('[name="voice_path"]');
          if (pathInput) pathInput.value = data.filename;
          const enabled = document.querySelector('[name="voice_enabled"]');
          if (enabled) enabled.checked = true;
          setStatus("Voice greeting saved.");
        } else {
          setStatus(data.error || "Could not save the voice greeting.");
        }
      } catch (error) {
        setStatus("Could not save the voice greeting. Is the server running?");
      }
    }

    async function startRecording() {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        setStatus("This browser does not support microphone recording.");
        return;
      }
      try {
        micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      } catch (error) {
        const reasons = {
          NotAllowedError: "Microphone permission was blocked. Allow access in your browser settings.",
          PermissionDeniedError: "Microphone permission was blocked. Allow access in your browser settings.",
          NotFoundError: "No microphone was found.",
        };
        setStatus(reasons[error.name] || "Could not start recording: " + error.message);
        return;
      }

      chunks = [];
      let options = {};
      if (window.MediaRecorder && MediaRecorder.isTypeSupported) {
        if (MediaRecorder.isTypeSupported("audio/webm;codecs=opus")) {
          options = { mimeType: "audio/webm;codecs=opus" };
        } else if (MediaRecorder.isTypeSupported("audio/ogg;codecs=opus")) {
          options = { mimeType: "audio/ogg;codecs=opus" };
        }
      }

      recorder = new MediaRecorder(micStream, options);
      recorder.addEventListener("dataavailable", function (event) {
        if (event.data && event.data.size > 0) chunks.push(event.data);
      });
      recorder.addEventListener("stop", function () {
        if (micStream) {
          micStream.getTracks().forEach(function (track) { track.stop(); });
          micStream = null;
        }
        const blob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
        setRecording(false);
        if (blob.size > 0) uploadRecording(blob);
        else setStatus("Nothing was recorded. Try again.");
      });

      recorder.start();
      setRecording(true);
      setStatus("Recording… press Stop when you are done.");
    }

    function stopRecording() {
      if (recorder && recorder.state !== "inactive") recorder.stop();
    }

    recordBtn.addEventListener("click", startRecording);
    stopBtn.addEventListener("click", stopRecording);
  }

  // -------------------------------------------------------------------------
  // In-page confirmation dialog (replaces browser confirm boxes)
  // -------------------------------------------------------------------------
  function initConfirmDialog() {
    const dialog = document.querySelector("[data-confirm-dialog]");
    if (!dialog) return;

    const titleEl = dialog.querySelector("[data-confirm-title]");
    const messageEl = dialog.querySelector("[data-confirm-message]");
    const acceptBtn = dialog.querySelector("[data-confirm-accept]");
    const cancelBtn = dialog.querySelector("[data-confirm-cancel]");
    let pending = null;

    function submitPending(source) {
      if (!source) return;
      if (source.tagName === "FORM") {
        source.dataset.confirmBypass = "1";
        if (typeof source.requestSubmit === "function") source.requestSubmit();
        else source.submit();
      } else if (source.form) {
        if (source.form.dataset.confirm !== undefined) {
          source.form.dataset.confirmBypass = "1";
        }
        if (typeof source.form.requestSubmit === "function") {
          source.form.requestSubmit(source);
        } else {
          source.form.submit();
        }
      }
    }

    function openConfirm(source) {
      pending = source;
      if (titleEl) titleEl.textContent = source.dataset.confirmTitle || "Are you sure?";
      if (messageEl) messageEl.textContent = source.dataset.confirm || "This action cannot be undone.";
      if (acceptBtn) acceptBtn.textContent = source.dataset.confirmAction || "Remove";
      dialog.showModal();
    }

    document.addEventListener("click", function (event) {
      if (!(event.target instanceof Element)) return;
      const button = event.target.closest("button[data-confirm]");
      if (!button) return;
      event.preventDefault();
      openConfirm(button);
    });

    document.addEventListener("submit", function (event) {
      const form = event.target;
      if (!(form instanceof HTMLFormElement) || !form.dataset.confirm) return;
      if (form.dataset.confirmBypass === "1") {
        delete form.dataset.confirmBypass;
        return;
      }
      event.preventDefault();
      openConfirm(form);
    });

    if (cancelBtn) {
      cancelBtn.addEventListener("click", function () {
        pending = null;
        dialog.close();
      });
    }
    if (acceptBtn) {
      acceptBtn.addEventListener("click", function () {
        const source = pending;
        pending = null;
        dialog.close();
        submitPending(source);
      });
    }
    dialog.addEventListener("close", function () { pending = null; });
    dialog.addEventListener("click", function (event) {
      if (event.target === dialog) {
        pending = null;
        dialog.close();
      }
    });
  }

  // -------------------------------------------------------------------------
  // Scroll restoration: only a form submission (save / delete / upload)
  // remembers the position, so the redirect back to the same page lands
  // where you were. Opening a new page — sidebar tab, person switch, any
  // link — starts at the top.
  // -------------------------------------------------------------------------
  function initScrollRestoration() {
    const key = "dashboard-scroll:" + window.location.pathname;
    let target = null;

    try {
      const saved = window.sessionStorage.getItem(key);
      if (saved !== null) {
        target = parseInt(saved, 10) || 0;
        window.sessionStorage.removeItem(key);
      }
    } catch (error) {
      target = null;
    }

    if (target !== null && target > 0) {
      if ("scrollRestoration" in window.history) {
        window.history.scrollRestoration = "manual";
      }
      const restore = function () {
        window.scrollTo(0, target);
      };
      restore();
      // Images above the fold may still be loading; restore again once done.
      window.addEventListener("load", restore);
    }

    // Remember the position only when a form is being submitted.
    document.addEventListener(
      "submit",
      function () {
        try {
          window.sessionStorage.setItem(key, String(window.scrollY));
        } catch (error) {
          // Storage can be unavailable; scrolling still works without it.
        }
      },
      true
    );

    // Following a link to another page (or another person) is a fresh
    // start: drop any remembered position so the new page opens at the top.
    document.addEventListener(
      "click",
      function (event) {
        if (!(event.target instanceof Element)) return;
        const link = event.target.closest("a[href]");
        if (!link || !link.href) return;
        try {
          const url = new URL(link.href, window.location.href);
          if (
            url.origin === window.location.origin &&
            (url.pathname !== window.location.pathname ||
              url.search !== window.location.search)
          ) {
            window.sessionStorage.removeItem(key);
          }
        } catch (error) {
          // Malformed URL: leave storage alone.
        }
      },
      true
    );
  }

  // -------------------------------------------------------------------------
  // People list search/filter
  // -------------------------------------------------------------------------
  function initPeopleSearch() {
    const input = document.querySelector("[data-people-search]");
    if (!input) return;
    const cards = Array.prototype.slice.call(document.querySelectorAll("[data-person-card]"));
    const noResults = document.querySelector("[data-people-noresults]");
    input.addEventListener("input", function () {
      const query = input.value.trim().toLowerCase();
      let visible = 0;
      cards.forEach(function (card) {
        const match = !query || card.textContent.toLowerCase().indexOf(query) !== -1;
        card.style.display = match ? "" : "none";
        if (match) visible += 1;
      });
      if (noResults) noResults.style.display = visible ? "none" : "";
    });
  }

  // -------------------------------------------------------------------------
  // Life Card vertical section tabs (one panel visible at a time)
  // -------------------------------------------------------------------------
  function initLifeCardTabs() {
    const tabs = Array.prototype.slice.call(document.querySelectorAll("[data-life-tab]"));
    const sections = Array.prototype.slice.call(
      document.querySelectorAll("[data-life-section]")
    );
    if (!tabs.length || !sections.length) return;

    function activate(id, updateHash) {
      const known = sections.some(function (section) {
        return section.dataset.lifeSection === id;
      });
      const active = known ? id : "life-card";
      tabs.forEach(function (tab) {
        const on = tab.dataset.lifeTab === active;
        tab.classList.toggle("active", on);
        if (on) tab.setAttribute("aria-current", "true");
        else tab.removeAttribute("aria-current");
      });
      sections.forEach(function (section) {
        section.hidden = section.dataset.lifeSection !== active;
      });
      if (updateHash) {
        try {
          window.history.replaceState(null, "", "#" + active);
        } catch (error) {
          // Hash is cosmetic; ignore failures.
        }
      }
    }

    activate((window.location.hash || "").replace("#", ""), false);
    tabs.forEach(function (tab) {
      tab.addEventListener("click", function (event) {
        event.preventDefault();
        activate(tab.dataset.lifeTab, true);
      });
    });
    window.addEventListener("hashchange", function () {
      activate((window.location.hash || "").replace("#", ""), false);
    });
  }

  // -------------------------------------------------------------------------
  // Highlight the consent field in yellow until consent is granted
  // -------------------------------------------------------------------------
  function initConsentHighlight() {
    const select = document.querySelector("#consent_status");
    const ticks = Array.prototype.slice.call(
      document.querySelectorAll("[data-consent-tick]")
    );
    const targets = Array.prototype.slice.call(
      document.querySelectorAll("[data-consent-highlight]")
    );
    if (!select && !ticks.length) return;

    function bothTicked() {
      return ticks.length > 0 && ticks.every(function (tick) { return tick.checked; });
    }
    function update() {
      if (select) {
        if (bothTicked()) select.value = "granted";
        else if (select.value === "granted" && ticks.length) select.value = "pending";
      }
      const granted = select ? select.value === "granted" : bothTicked();
      targets.forEach(function (target) {
        target.classList.toggle("consent-missing", !granted);
      });
    }
    ticks.forEach(function (tick) {
      tick.addEventListener("change", update);
    });
    if (select) select.addEventListener("change", update);
    update();
  }

  document.addEventListener("DOMContentLoaded", function () {
    initScrollRestoration();
    initLifeCardTabs();
    initConsentHighlight();
    initPeopleSearch();
    initEditor();
    initPhotoPreviews();
    initRecognitionStatus();
    initWebcam();
    initVoiceRecorder();
    initConfirmDialog();
  });
})();
