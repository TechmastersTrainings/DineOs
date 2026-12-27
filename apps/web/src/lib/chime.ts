"use client";

function playTone(frequencies: number[], durationSec = 0.14, gapSec = 0.06, gainLevel = 0.12) {
  try {
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    let start = ctx.currentTime;
    for (const freq of frequencies) {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, start);
      gain.gain.setValueAtTime(gainLevel, start);
      gain.gain.exponentialRampToValueAtTime(0.001, start + durationSec);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(start);
      osc.stop(start + durationSec);
      start += durationSec + gapSec;
    }
    setTimeout(() => {
      void ctx.close().catch(() => {});
    }, Math.ceil((start - ctx.currentTime + 0.25) * 1000));
  } catch {
    // Ignore audio errors if browser blocks autoplay before user interaction
  }
}

/** Crisp two-note chime when a new order arrives at Kitchen (KDS). */
export function playKitchenOrderChime() {
  playTone([660, 880], 0.14, 0.05, 0.12);
}

/** Distinct three-note rising chime when Kitchen marks an assigned Waiter order READY. */
export function playWaiterReadyChime() {
  playTone([587.33, 783.99, 1046.5], 0.15, 0.06, 0.14);
}
