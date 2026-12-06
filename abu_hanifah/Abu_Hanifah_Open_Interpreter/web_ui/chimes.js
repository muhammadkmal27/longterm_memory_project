/* Gentle WebAudio chimes & XSS-safe transcript DOM renderer for Chrome WebRTC UI. */

window.playAbuHanifahChime = (audioCtx, kind) => {
  if (!audioCtx || audioCtx.state !== "running") return;
  try {
    const now = audioCtx.currentTime;
    const freqs = kind === "wake" ? [784, 1046.5] : [659.25, 440];
    freqs.forEach((freq, idx) => {
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, now + idx * 0.085);
      gain.gain.setValueAtTime(0.001, now + idx * 0.085);
      gain.gain.exponentialRampToValueAtTime(0.08, now + idx * 0.085 + 0.015);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + idx * 0.085 + 0.14);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start(now + idx * 0.085);
      osc.stop(now + idx * 0.085 + 0.15);
    });
  } catch {
    // Ignore benign WebAudio autoplay restrictions
  }
};

window.createTranscriptRenderer = (transcriptBox) => {
  let activeRole = null;
  let activeTextEl = null;

  return {
    resetTurn() {
      activeRole = null;
      activeTextEl = null;
    },
    appendNote(text) {
      activeRole = null;
      activeTextEl = null;
      const div = document.createElement("div");
      div.className = "msg system";
      div.textContent = text;
      transcriptBox.appendChild(div);
      transcriptBox.scrollTop = transcriptBox.scrollHeight;
    },
    appendChunk(role, label, chunk) {
      if (activeRole !== role || !activeTextEl) {
        const box = document.createElement("div");
        box.className = `msg ${role}`;
        const roleEl = document.createElement("span");
        roleEl.className = "msg-role";
        roleEl.textContent = label;
        const textEl = document.createElement("span");
        textEl.textContent = chunk;
        box.appendChild(roleEl);
        box.appendChild(textEl);
        transcriptBox.appendChild(box);
        activeRole = role;
        activeTextEl = textEl;
      } else {
        activeTextEl.textContent += chunk;
      }
      transcriptBox.scrollTop = transcriptBox.scrollHeight;
    },
  };
};
