/* Minimal camera shim shared by the citizen (light analysis) and farmer
   (crop diagnosis) dashboards. getUserMedia/canvas pixel reads are
   browser-only APIs with no Python equivalent, so this file only captures
   and samples pixels — every classification decision happens server-side
   in the Flask endpoint it posts to. */

function samplePixels(video, canvas, stride = 40) {
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  const ctx = canvas.getContext('2d');
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
  const data = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
  const pixels = [];
  for (let i = 0; i < data.length; i += stride) {
    pixels.push([data[i], data[i + 1], data[i + 2]]);
  }
  return pixels;
}

function initCameraFeature({ analyzeUrl, onFallback, onResult, frameCount = 1, onProgress = null, buildPayload = null }) {
  const video = document.getElementById('video');
  const canvas = document.getElementById('canvas');
  const startCam = document.getElementById('startCam');
  const captureBtn = document.getElementById('captureBtn');
  const camFallbackNote = document.getElementById('camFallbackNote');

  let currentStream = null;

  startCam.addEventListener('click', async () => {
    try {
      currentStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
      video.srcObject = currentStream;
      video.hidden = false;
      await video.play();
      startCam.disabled = true;
      captureBtn.disabled = false;
    } catch (err) {
      if (camFallbackNote) camFallbackNote.hidden = false;
      startCam.disabled = true;
      captureBtn.disabled = true;
      if (onFallback) onFallback();
    }
  });

  captureBtn.addEventListener('click', async () => {
    if (!video.videoWidth) return;
    captureBtn.disabled = true;
    const frames = [];
    for (let i = 0; i < frameCount; i++) {
      if (onProgress) onProgress(i + 1, frameCount);
      frames.push(samplePixels(video, canvas));
      if (frameCount > 1) await new Promise(r => setTimeout(r, 220));
    }

    if (currentStream) { currentStream.getTracks().forEach(t => t.stop()); }
    video.hidden = true;

    const payload = buildPayload ? buildPayload(frames) : { pixels: frames[0] };
    const res = await fetch(analyzeUrl, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    onResult(data);
  });
}
