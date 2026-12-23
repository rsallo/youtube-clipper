(() => {
  const state = { videoId: null, start: null, end: null, preview: false };
  let ui = null;

  const player = () => document.querySelector("#movie_player");
  const video = () => player()?.querySelector("video");

  function currentVideoId() {
    return location.pathname === "/watch" ? new URLSearchParams(location.search).get("v") : null;
  }

  function formatTime(seconds) {
    const tenths = Math.round(seconds * 10);
    const h = Math.floor(tenths / 36000);
    const m = Math.floor(tenths / 600) % 60;
    const s = ((tenths % 600) / 10).toFixed(1).padStart(4, "0");
    return h ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`;
  }

  // Accepts "83", "1:23", "1:23.5" and "1:02:03". Returns null if it isn't a time.
  function parseTime(text) {
    const value = text.trim();
    if (!/^(\d+:){0,2}\d+(\.\d+)?$/.test(value)) return null;
    return value.split(":").reduce((total, part) => total * 60 + Number(part), 0);
  }

  function el(tag, props = {}, ...children) {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children);
    return node;
  }

  function build() {
    const button = (text, title, onclick) => el("button", { type: "button", textContent: text, title, onclick });
    const timeInput = (which) => {
      const input = el("input", { type: "text", placeholder: "0:00.0", ariaLabel: `Clip ${which} time` });
      input.addEventListener("change", () => {
        const seconds = parseTime(input.value);
        if (input.value.trim() && seconds === null) setStatus("Use a time like 1:23 or 1:02:03.5", "error");
        else { state[which] = seconds; setStatus(""); }
        render();
      });
      return input;
    };
    ui = {
      start: timeInput("start"),
      end: timeInput("end"),
      length: el("span", { className: "ytclip-length" }),
      status: el("div", { className: "ytclip-status", role: "status" }),
      preview: button("Preview", "Play the selected section", preview),
      save: button("Save clip", "Save to Downloads  ( \\ )", save),
    };
    ui.save.classList.add("ytclip-save");
    ui.panel = el("div", { id: "ytclip-panel", hidden: true },
      el("div", { className: "ytclip-row" },
        button("Set start", "Use the current time  ( [ )", () => mark("start")), ui.start,
        button("Set end", "Use the current time  ( ] )", () => mark("end")), ui.end,
        ui.length, ui.preview, ui.save,
        button("✕", "Close", () => toggle(false))),
      ui.status);
    // Keep clicks and typing in the panel from also controlling the YouTube player.
    for (const type of ["click", "dblclick", "mousedown", "mouseup", "pointerdown", "pointerup", "keydown", "keyup", "keypress"]) {
      ui.panel.addEventListener(type, (event) => event.stopPropagation());
    }
    ui.toggle = el("button", {
      id: "ytclip-toggle", type: "button", className: "ytp-button", title: "Clip this video", textContent: "✂",
      onclick: () => toggle(),
    });
  }

  // YouTube swaps pages without reloading and may rebuild the player, so this is safe to call repeatedly.
  function attach() {
    if (!ui) build();
    const id = currentVideoId();
    if (id !== state.videoId) {
      Object.assign(state, { videoId: id, start: null, end: null, preview: false });
      setStatus("");
      render();
    }
    if (!id) return toggle(false);
    const root = player();
    if (root && ui.panel.parentElement !== root) root.append(ui.panel);
    const controls = root?.querySelector(".ytp-right-controls");
    if (controls && !controls.contains(ui.toggle)) controls.prepend(ui.toggle);
  }

  function toggle(show = ui.panel.hidden) {
    ui.panel.hidden = !show;
  }

  function setStatus(text, kind = "") {
    ui.status.textContent = text;
    ui.status.dataset.kind = kind;
  }

  function problem() {
    if (state.start === null || state.end === null) return "Set a start and an end first.";
    if (state.end <= state.start) return "The end must be after the start.";
    return null;
  }

  function render() {
    for (const which of ["start", "end"]) {
      ui[which].value = state[which] === null ? "" : formatTime(state[which]);
    }
    const ready = !problem();
    ui.length.textContent = ready ? formatTime(state.end - state.start) : "";
    ui.save.disabled = ui.preview.disabled = !ready;
  }

  function mark(which) {
    toggle(true);
    // While an ad plays, the video element reports the ad's time.
    if (player().classList.contains("ad-showing")) return setStatus("Wait for the ad to finish.", "error");
    state[which] = Math.round(video().currentTime * 10) / 10;
    state.preview = false;
    const bothSet = state.start !== null && state.end !== null;
    setStatus(bothSet && problem() ? problem() : "", "error");
    render();
  }

  function preview() {
    video().currentTime = state.start;
    video().play();
    state.preview = true;
  }

  function save() {
    toggle(true);
    if (problem()) return setStatus(problem(), "error");
    const { videoId, start, end } = state;
    const label = `${formatTime(start)}–${formatTime(end)}`;
    // Clips keep saving after navigation; only show their status on the video they came from.
    const show = (text, kind) => { if (state.videoId === videoId) setStatus(text, kind); };
    let port;
    try {
      port = chrome.runtime.connect();
    } catch {
      return setStatus("The extension was updated. Reload this page.", "error");
    }
    let finished = false;
    show(`Saving ${label}…`);
    port.onMessage.addListener((msg) => {
      if (msg.type === "progress") return show(`Saving ${label}… ${msg.percent}%`);
      finished = true;
      if (msg.type === "done") show(`Saved to Downloads: ${msg.filename}`, "done");
      else show(msg.message, "error");
      port.disconnect();
    });
    port.onDisconnect.addListener(() => {
      if (!finished) show("Lost contact with the extension. Check Downloads, then try again.", "error");
    });
    port.postMessage({ videoId, start, end });
  }

  document.addEventListener("keydown", (event) => {
    if (!currentVideoId() || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey || event.repeat) return;
    if (event.target.closest?.("input, textarea, [contenteditable]:not([contenteditable='false'])")) return;
    const action = {
      BracketLeft: () => mark("start"),
      BracketRight: () => mark("end"),
      Backslash: save,
    }[event.code];
    if (!action || !video()) return;
    event.preventDefault();
    event.stopPropagation();
    action();
  }, true);

  document.addEventListener("timeupdate", (event) => {
    if (state.preview && event.target === video() && event.target.currentTime >= state.end) {
      state.preview = false;
      event.target.pause();
    }
  }, true);

  chrome.runtime.onMessage.addListener((msg) => {
    if (msg.type === "toggle" && currentVideoId()) { attach(); toggle(); }
  });

  document.addEventListener("yt-navigate-finish", attach);
  setInterval(attach, 1000); // the player can appear after navigation has finished
  attach();
})();
