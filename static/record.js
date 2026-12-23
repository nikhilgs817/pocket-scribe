'use strict';
// Records this screen, the webcam or the microphone. Every two seconds a piece goes to the server, which adds it to a
// file, so a long meeting never sits in memory and closing the window keeps what was recorded.
window.Recorder = (() => {
  const R = { on: false, saving: false, kind: 'screen', stream: null, extra: [], rec: null, id: null, seq: 0, queue: [], pump: null, fails: 0, sent: 0, began: 0, drop: false, ctx: null, meter: null, lost: () => {} };
  const FIX = {
    NotAllowedError: 'The browser was not allowed to record. Click the icon in the address bar to allow it. In Windows, also look in Settings, Privacy & security, Camera and Microphone.',
    NotReadableError: 'Another app is using the camera or microphone. Close it and try again.',
    NotFoundError: 'No microphone or camera was found. Plug one in and try again.'
  };
  const post = async (url, body, type) => { const r = await fetch(url, { method: 'POST', body, headers: { 'Content-Type': type || 'application/json' } }); const j = await r.json().catch(() => ({})); if (!r.ok) throw Object.assign(new Error(j.detail || 'Pocket Scribe did not answer'), { status: r.status }); return j; };
  const end = () => { cancelAnimationFrame(R.raf); R.ctx?.close().catch(() => {}); for (const s of [R.stream, ...R.extra]) s?.getTracks().forEach(t => { t.onended = null; t.stop(); }); Object.assign(R, { stream: null, extra: [], ctx: null, meter: null }); };
  const mime = video => (video ? ['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm'] : ['audio/webm;codecs=opus', 'audio/webm']).find(t => MediaRecorder.isTypeSupported(t));

  async function open(kind, mic) {
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) throw new Error('This browser can\'t record. Open Pocket Scribe in Edge or Chrome on this PC.');
    const audio = { echoCancellation: kind !== 'screen', noiseSuppression: true, ...(mic ? { deviceId: { exact: mic } } : {}) }, N = navigator.mediaDevices;
    try {
      if (kind === 'screen') {
        const screen = await N.getDisplayMedia({ video: { frameRate: 10 }, audio: true });
        R.extra.push(screen);
        const voice = await N.getUserMedia({ audio }).catch(() => null);
        if (voice) R.extra.push(voice);
        R.ctx = new AudioContext();
        const mix = R.ctx.createMediaStreamDestination();
        for (const s of [screen, voice]) if (s?.getAudioTracks().length) R.ctx.createMediaStreamSource(s).connect(mix);
        if (!voice && !screen.getAudioTracks().length) throw new Error('There is no sound to record. Share the sound of the screen, or allow the microphone.');
        R.stream = new MediaStream([...screen.getVideoTracks(), ...mix.stream.getAudioTracks()]);
      } else {
        R.stream = await N.getUserMedia({ audio, video: kind === 'cam' ? { width: { ideal: 1280 }, height: { ideal: 720 } } : false });
        R.ctx = new AudioContext();
      }
    } catch (e) { end(); throw new Error(FIX[e.name] || e.message); }
    const an = R.meter = R.ctx.createAnalyser(); an.fftSize = 256; an.smoothingTimeConstant = .6;
    R.ctx.createMediaStreamSource(new MediaStream(R.stream.getAudioTracks())).connect(an);
    for (const s of [R.stream, ...R.extra]) s.getTracks().forEach(t => { t.onended = () => R.on && R.lost(); });
  }
  const send = () => R.pump ||= (async () => {
    while (R.queue.length && !R.drop) {
      try { R.sent = (await post(`/api/webcam/${R.id}/chunk?seq=${R.queue[0].seq}`, R.queue[0].blob, 'application/octet-stream')).bytes; R.queue.shift(); R.fails = 0; }
      catch (e) { if (e.status && e.status < 500) { R.queue = []; throw e; } R.fails++; await new Promise(r => setTimeout(r, Math.min(5000, 500 * R.fails))); }
    }
  })().finally(() => { R.pump = null; });
  async function start(kind, mic) {
    await open(kind, mic);
    const video = kind !== 'mic', type = mime(video);
    try {
      if (!type) throw new Error('This browser can\'t record. Open Pocket Scribe in Edge or Chrome.');
      const info = await post('/api/webcam/start', JSON.stringify({ kind: video ? 'video' : 'audio' }));
      Object.assign(R, { id: info.id, kind, seq: 0, queue: [], sent: 0, fails: 0, drop: false });
      R.rec = new MediaRecorder(R.stream, { mimeType: type, audioBitsPerSecond: 128000, ...(video ? { videoBitsPerSecond: kind === 'screen' ? 2500000 : 1500000 } : {}) });
    } catch (e) { end(); throw e; }
    R.rec.ondataavailable = e => { if (!e.data?.size || R.drop) return; R.queue.push({ seq: R.seq++, blob: e.data }); send().catch(() => R.on && R.lost()); };
    R.rec.onerror = () => R.on && R.lost();
    R.rec.start(2000); R.began = Date.now(); R.on = true;
  }
  const halt = () => new Promise(done => { if (!R.rec || R.rec.state === 'inactive') return done(); R.rec.addEventListener('stop', () => setTimeout(done, 0), { once: true }); R.rec.stop(); });
  async function stop() {
    R.on = false; R.saving = true;
    try { await halt(); end(); while (R.queue.length || R.pump) await send(); return await post(`/api/webcam/${R.id}/finish`, '{}'); }
    finally { end(); R.saving = false; R.rec = null; }
  }
  async function discard() { R.drop = true; R.on = false; await halt(); end(); await fetch('/api/webcam/' + R.id, { method: 'DELETE' }).catch(() => {}); R.rec = null; }
  // the loudness now, as n bars from 0 to 1
  const buf = new Uint8Array(128);
  const levels = n => { if (!R.meter) return Array(n).fill(0); R.meter.getByteFrequencyData(buf); return Array.from({ length: n }, (_, i) => buf[Math.floor(i / n * 80)] / 255); };
  addEventListener('beforeunload', e => { if (R.on || R.saving) { e.preventDefault(); e.returnValue = ''; } });
  return { state: R, start, stop, discard, levels };
})();
