/**
 * AudioWorklet processors for zero-glitch 16kHz mic capture and 24kHz speaker playback.
 * Running inside Chrome's audio thread ensures native WebRTC AEC3, NS, and AGC2 alignment.
 */

class MicCaptureProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.targetRate = 16000;
    this.chunkSamples = 320; // 20ms @ 16kHz
    this.outBuf = new Int16Array(this.chunkSamples);
    this.outIdx = 0;
    this.pos = 0;
    this.prevSample = 0;
    this.peakHold = 0;
    this.muted = false;
    this.port.onmessage = (ev) => {
      if (ev.data && ev.data.type === "mute") {
        this.muted = Boolean(ev.data.muted);
      }
    };
  }

  process(inputs) {
    const input = inputs[0];
    if (!input || !input[0] || input[0].length === 0) {
      return true;
    }
    const ch = input[0];
    const step = sampleRate / this.targetRate;

    while (this.pos <= ch.length - 1) {
      const idx = Math.floor(this.pos);
      const frac = this.pos - idx;
      const a = idx === 0 ? this.prevSample : ch[idx - 1];
      const b = ch[idx];
      const val = this.muted ? 0 : a + (b - a) * frac;
      const clipped = Math.max(-1, Math.min(1, val));
      const s16 = clipped < 0 ? Math.round(clipped * 32768) : Math.round(clipped * 32767);
      this.outBuf[this.outIdx++] = s16;
      const absVal = Math.abs(s16);
      if (absVal > this.peakHold) {
        this.peakHold = absVal;
      }

      if (this.outIdx >= this.chunkSamples) {
        const copy = this.outBuf.slice();
        this.port.postMessage({ pcm: copy.buffer, peak: this.peakHold }, [copy.buffer]);
        this.outIdx = 0;
        this.peakHold = 0;
      }
      this.pos += step;
    }

    this.pos -= ch.length;
    this.prevSample = ch[ch.length - 1];
    return true;
  }
}

class SpeakerPlayerProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.srcRate = 24000;
    this.capacity = Math.max(48000, Math.ceil(sampleRate * 30));
    this.ring = new Float32Array(this.capacity);
    this.readIdx = 0;
    this.writeIdx = 0;
    this.count = 0;
    this.prevIn = 0;
    this.inPos = 0;

    this.port.onmessage = (ev) => {
      const msg = ev.data;
      if (!msg) return;
      if (msg.type === "clear") {
        this.readIdx = 0;
        this.writeIdx = 0;
        this.count = 0;
        this.prevIn = 0;
        this.inPos = 0;
        return;
      }
      if (msg.type === "pcm" && msg.buffer) {
        this.enqueue24k(new Int16Array(msg.buffer));
      }
    };
  }

  enqueue24k(samples) {
    if (!samples || samples.length === 0) return;
    const step = this.srcRate / sampleRate;
    while (this.inPos <= samples.length - 1) {
      const idx = Math.floor(this.inPos);
      const frac = this.inPos - idx;
      const a = idx === 0 ? this.prevIn : samples[idx - 1] / 32768.0;
      const b = samples[idx] / 32768.0;
      const outSample = a + (b - a) * frac;

      if (this.count >= this.capacity) {
        this.readIdx = (this.readIdx + 1) % this.capacity;
        this.count--;
      }
      this.ring[this.writeIdx] = outSample;
      this.writeIdx = (this.writeIdx + 1) % this.capacity;
      this.count++;
      this.inPos += step;
    }
    this.inPos -= samples.length;
    this.prevIn = samples[samples.length - 1] / 32768.0;
  }

  process(_inputs, outputs) {
    const output = outputs[0];
    if (!output || !output[0]) return true;
    const ch = output[0];
    for (let i = 0; i < ch.length; i++) {
      if (this.count > 0) {
        ch[i] = this.ring[this.readIdx];
        this.readIdx = (this.readIdx + 1) % this.capacity;
        this.count--;
      } else {
        ch[i] = 0;
      }
    }
    return true;
  }
}

registerProcessor("mic-capture-processor", MicCaptureProcessor);
registerProcessor("speaker-player-processor", SpeakerPlayerProcessor);
