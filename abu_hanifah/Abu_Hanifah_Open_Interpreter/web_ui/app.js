/* Chrome WebRTC Hybrid Standby <-> Gemini Live client (XSS-safe textContent only). */

(() => {
  // Capture bootstrap flags before the token is scrubbed from the URL.
  const bootParams = new URLSearchParams(window.location.search);
  const bootAutostart = bootParams.get("autostart") === "1";

  if (window.location.search.includes("token=")) {
    window.history.replaceState({}, document.title, "/");
  }

  const startBtn = document.getElementById("startBtn");
  const toggleModeBtn = document.getElementById("toggleModeBtn");
  const muteBtn = document.getElementById("muteBtn");
  const interruptBtn = document.getElementById("interruptBtn");
  const stopBtn = document.getElementById("stopBtn");
  const sendBtn = document.getElementById("sendBtn");
  const textForm = document.getElementById("textForm");
  const textInput = document.getElementById("textInput");
  const statusBadge = document.getElementById("statusBadge");
  const standbyHint = document.getElementById("standbyHint");
  const micFill = document.getElementById("micFill");
  const micValue = document.getElementById("micValue");
  const ui = window.createTranscriptRenderer(document.getElementById("transcriptBox"));

  let ws = null;
  let audioCtx = null;
  let micStream = null;
  let micNode = null;
  let speakerNode = null;
  let isMuted = false;
  let currentMode = "standby";
  let wantLive = false;
  let reconnectAttempts = 0;
  let reconnectTimer = null;
  const RECONNECT_DELAYS = [2000, 5000, 10000];

  function setStatus(label, cls = "idle") {
    statusBadge.textContent = label;
    statusBadge.className = `badge ${cls}`;
  }

  function applyModeUI(mode) {
    currentMode = mode;
    if (mode === "live") {
      setStatus("LIVE Aktif", "live");
      toggleModeBtn.textContent = "Masuk Mod Tidur";
      interruptBtn.disabled = false;
      standbyHint.textContent = "Mod Live aktif — sebut 'Close Abu Hanifah' bila mahu berehat semula.";
    } else {
      setStatus("Standby — Sebut 'Abu Hanifah'", "standby");
      toggleModeBtn.textContent = "Bangunkan Terus";
      interruptBtn.disabled = true;
      standbyHint.textContent = "Mod Standby aktif — sebut 'Abu Hanifah' perlahan untuk memanggil.";
    }
  }

  function updateControls(running) {
    startBtn.disabled = running;
    toggleModeBtn.disabled = !running;
    muteBtn.disabled = !running;
    interruptBtn.disabled = !running || currentMode !== "live";
    stopBtn.disabled = !running;
    sendBtn.disabled = !running;
  }

  function stopAll(reason = "Sesi suara ditamatkan.", keepReconnect = false) {
    if (!keepReconnect) wantLive = false;
    if (reconnectTimer) {
      clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }
    currentMode = "standby";
    updateControls(false);
    isMuted = false;
    muteBtn.textContent = "Senyapkan Mic";
    toggleModeBtn.textContent = "Bangunkan Terus";
    micFill.style.width = "0%";
    micValue.textContent = "0";
    if (ws && ws.readyState === WebSocket.OPEN) ws.close();
    ws = null;
    if (micStream) {
      micStream.getTracks().forEach((t) => t.stop());
      micStream = null;
    }
    if (micNode) {
      micNode.disconnect();
      micNode = null;
    }
    if (speakerNode) {
      speakerNode.disconnect();
      speakerNode = null;
    }
    if (audioCtx) {
      audioCtx.close().catch(() => {});
      audioCtx = null;
    }
    setStatus("Sedia", "idle");
    if (reason) ui.appendNote(reason);
  }

  async function openWebRtcMic() {
    audioCtx = new AudioContext({ latencyHint: "interactive" });
    await audioCtx.resume();
    await audioCtx.audioWorklet.addModule("/static/pcm_worklet.js");
    try {
      micStream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
    } catch {
      micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    }
    const source = audioCtx.createMediaStreamSource(micStream);
    micNode = new AudioWorkletNode(audioCtx, "mic-capture-processor");
    speakerNode = new AudioWorkletNode(audioCtx, "speaker-player-processor");
    speakerNode.connect(audioCtx.destination);
    source.connect(micNode);
  }

  async function startLiveSession() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      ui.appendNote("Pelayar ini tidak menyokong akses mikrofon WebRTC.");
      return;
    }
    wantLive = true;
    if (reconnectTimer) {
      clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }
    setStatus("Menyambung...", "warn");
    updateControls(true);
    try {
      await openWebRtcMic();
      const wsProto = window.location.protocol === "https:" ? "wss:" : "ws:";
      ws = new WebSocket(`${wsProto}//${window.location.host}/ws?mode=hybrid`);
      ws.binaryType = "arraybuffer";

      micNode.port.onmessage = (ev) => {
        const { pcm, peak } = ev.data || {};
        if (typeof peak === "number") {
          micFill.style.width = `${Math.min(100, Math.round((peak / 6000) * 100))}%`;
          micValue.textContent = String(peak);
        }
        if (pcm && ws && ws.readyState === WebSocket.OPEN) ws.send(pcm);
      };

      ws.onmessage = (ev) => {
        if (typeof ev.data !== "string") {
          if (speakerNode) speakerNode.port.postMessage({ type: "pcm", buffer: ev.data }, [ev.data]);
          return;
        }
        let msg = null;
        try {
          msg = JSON.parse(ev.data);
        } catch {
          return;
        }
        if (msg.type === "transcript_in") ui.appendChunk("user", "Tuan (WebRTC)", msg.text || "");
        else if (msg.type === "transcript_out") ui.appendChunk("assistant", "Abu Hanifah", msg.text || "");
        else if (msg.type === "interrupted") {
          if (speakerNode) speakerNode.port.postMessage({ type: "clear" });
          ui.appendNote("[Dicelah — suara Abu Hanifah dihentikan serta-merta]");
        } else if (msg.type === "turn_complete") ui.resetTurn();
        else if (msg.type === "standby_heard") standbyHint.textContent = `Standby terdengar: "${msg.text || ""}"`;
        else if (msg.type === "wake_triggered") {
          window.playAbuHanifahChime?.(audioCtx, "wake");
          ui.appendNote(`[Dipanggil 'Abu Hanifah'${msg.trailing ? `: ${msg.trailing}` : ""} — Mod Live Aktif!]`);
        } else if (msg.type === "sleep_mode") {
          window.playAbuHanifahChime?.(audioCtx, "sleep");
          applyModeUI("standby");
          ui.appendNote(msg.text || "Masuk mod tidur — sebut 'Abu Hanifah' untuk memanggil.");
        } else if (msg.type === "tool") {
          ui.appendNote(`[Tool: ${msg.name} — ${msg.status === "done" ? "selesai" : "sedang dijalankan"}]`);
        } else if (msg.type === "status") {
          if (msg.state === "standby") applyModeUI("standby");
          else if (msg.state === "connected") applyModeUI("live");
          else setStatus("Menyambung semula...", "warn");
        } else if (msg.type === "error") ui.appendNote(`Ralat: ${msg.text || "Sambungan tergendala."}`);
      };

      ws.onopen = () => {
        reconnectAttempts = 0;
      };

      ws.onclose = () => {
        if (!wantLive) return;
        if (reconnectAttempts >= RECONNECT_DELAYS.length) {
          stopAll("Sambungan WebSocket terputus — tekan 'Hidupkan Mod Hibrid WebRTC' untuk cuba semula.");
          return;
        }
        const delay = RECONNECT_DELAYS[reconnectAttempts];
        reconnectAttempts += 1;
        stopAll("", true);
        setStatus(`Menyambung semula... (${reconnectAttempts}/${RECONNECT_DELAYS.length})`, "warn");
        ui.appendNote(`Sambungan terputus — cuba semula dalam ${Math.round(delay / 1000)}s.`);
        reconnectTimer = setTimeout(() => {
          reconnectTimer = null;
          if (wantLive) startLiveSession().catch(() => {});
        }, delay);
      };

      ws.onerror = () => setStatus("Ralat Sambungan", "warn");
    } catch (err) {
      stopAll(`Gagal memulakan audio WebRTC: ${err && err.message ? err.message : "Sila semak izin mic Chrome."}`);
    }
  }

  function triggerInterrupt() {
    if (speakerNode) speakerNode.port.postMessage({ type: "clear" });
    if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type: "interrupt" }));
    ui.appendNote("[Potong suara — teruskan bercakap]");
  }

  startBtn.addEventListener("click", () => {
    reconnectAttempts = 0;
    startLiveSession();
  });
  stopBtn.addEventListener("click", () => stopAll());
  interruptBtn.addEventListener("click", triggerInterrupt);
  toggleModeBtn.addEventListener("click", () => {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    if (currentMode === "standby") {
      ws.send(JSON.stringify({ type: "wake_now" }));
      ui.appendNote("[Membangunkan Abu Hanifah...]");
    } else {
      if (speakerNode) speakerNode.port.postMessage({ type: "clear" });
      ws.send(JSON.stringify({ type: "sleep_now" }));
    }
  });
  muteBtn.addEventListener("click", () => {
    isMuted = !isMuted;
    if (micNode) micNode.port.postMessage({ type: "mute", muted: isMuted });
    muteBtn.textContent = isMuted ? "Hidupkan Mic" : "Senyapkan Mic";
    if (isMuted) setStatus("Mic Disenyapkan", "warn");
    else applyModeUI(currentMode);
  });
  textForm.addEventListener("submit", (ev) => {
    ev.preventDefault();
    const txt = textInput.value.trim();
    if (!txt || !ws || ws.readyState !== WebSocket.OPEN) return;
    ui.appendChunk("user", "Tuan (Teks)", txt);
    ui.resetTurn();
    ws.send(JSON.stringify({ type: "text_turn", text: txt }));
    textInput.value = "";
  });
  window.addEventListener("keydown", (ev) => {
    if (ev.code === "Space" && document.activeElement !== textInput && ws && ws.readyState === WebSocket.OPEN && currentMode === "live") {
      ev.preventDefault();
      triggerInterrupt();
    }
  });
  if (bootAutostart) {
    setTimeout(() => { startLiveSession().catch(() => {}); }, 250);
  }
})();
