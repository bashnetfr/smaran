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
        hint.textContent = "Camera is on. Video stays in this browser and never leaves your computer.";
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
    } catch (error) {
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

  function stopCamera() {
    if (cameraStream) {
      cameraStream.getTracks().forEach(function (track) { track.stop(); });
      cameraStream = null;
    }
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

  function capturePhoto(button) {
    const video = document.querySelector("[data-webcam]");
    const status = document.querySelector("[data-capture-status]");
    const personId = button.getAttribute("data-person-id");

    if (!video || !cameraStream || video.readyState < 2) {
      if (status) status.textContent = "Start the camera first, then capture a photo.";
      return;
    }

    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;
    const context = canvas.getContext("2d");
    // Match the mirrored preview, so the saved photo looks how it did on screen.
    context.translate(canvas.width, 0);
    context.scale(-1, 1);
    context.drawImage(video, 0, 0, canvas.width, canvas.height);

    if (status) status.textContent = "Saving photo…";
    canvas.toBlob(function (blob) {
      if (!blob) return;
      const formData = new FormData();
      formData.append("photo", blob, "capture.png");
      fetch("/people/" + personId + "/photos/capture", {
        method: "POST",
        body: formData,
      })
        .then(function (response) { return response.json(); })
        .then(function (data) {
          if (data.ok) {
            appendCapturedThumb(data, personId);
            if (status) {
              status.textContent = data.path
                ? "Photo captured and saved to " + data.path + " (" + data.count + " total)."
                : "Photo captured and saved to the local database (" + data.count + " total).";
            }
            if (data.recognition) {
              updateRecognitionUI(data.recognition);
              scheduleRecognitionPoll(personId, status);
            }
          } else if (status) {
            status.textContent = data.error || "Could not save the photo.";
          }
        })
        .catch(function () {
          if (status) status.textContent = "Could not save the photo. Is the server running?";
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
          if (statusEl && data.message) statusEl.textContent = data.message;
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
      button.addEventListener("click", function () { capturePhoto(button); });
    });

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
