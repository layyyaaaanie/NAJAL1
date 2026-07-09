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

/* For real ML models (unlike the toy pixel-ratio heuristic) the backend
   needs the actual photo. Downscales to keep the upload small/fast. */
function captureImage(video, canvas, maxDim = 800) {
  const scale = Math.min(1, maxDim / Math.max(video.videoWidth, video.videoHeight));
  canvas.width = Math.round(video.videoWidth * scale);
  canvas.height = Math.round(video.videoHeight * scale);
  const ctx = canvas.getContext('2d');
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
  return canvas.toDataURL('image/jpeg', 0.85);
}

/* Reads a file the user picked from their device (gallery/files), instead
   of a live camera frame — same downscale-then-base64 pipeline as
   captureImage() so the backend sees an identical payload shape either way. */
function loadImageFile(file, canvas, maxDim = 800) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = () => {
      const scale = Math.min(1, maxDim / Math.max(img.width, img.height));
      canvas.width = Math.round(img.width * scale);
      canvas.height = Math.round(img.height * scale);
      const ctx = canvas.getContext('2d');
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(url);
      resolve(canvas.toDataURL('image/jpeg', 0.85));
    };
    img.onerror = (err) => { URL.revokeObjectURL(url); reject(err); };
    img.src = url;
  });
}

function initFileUpload({ inputId, analyzeUrl, onResult, onStart = null }) {
  const canvas = document.getElementById('canvas');
  const input = document.getElementById(inputId);
  if (!input) return;

  input.addEventListener('change', async () => {
    const file = input.files[0];
    if (!file) return;
    if (onStart) onStart();

    try {
      const dataUrl = await loadImageFile(file, canvas);
      const res = await fetch(analyzeUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ image: dataUrl }),
      });
      const data = await res.json();
      onResult(data);
    } finally {
      /* Reset so selecting the same file again still fires 'change'. */
      input.value = '';
    }
  });
}

function initCameraFeature({
  analyzeUrl, onFallback, onResult, frameCount = 1, onProgress = null,
  buildPayload = null, frameFormat = 'pixels', autoCapture = false, autoCaptureDelayMs = 1200,
}) {
  const video = document.getElementById('video');
  const canvas = document.getElementById('canvas');
  const startCam = document.getElementById('startCam');
  const captureBtn = autoCapture ? null : document.getElementById('captureBtn');
  const camFallbackNote = document.getElementById('camFallbackNote');

  let currentStream = null;

  async function doCapture() {
    if (!video.videoWidth) return;
    if (captureBtn) captureBtn.disabled = true;

    try {
      let payload;
      if (frameFormat === 'image') {
        if (onProgress) onProgress(1, 1);
        payload = { image: captureImage(video, canvas) };
      } else {
        const frames = [];
        for (let i = 0; i < frameCount; i++) {
          if (onProgress) onProgress(i + 1, frameCount);
          frames.push(samplePixels(video, canvas));
          if (frameCount > 1) await new Promise(r => setTimeout(r, 220));
        }
        payload = buildPayload ? buildPayload(frames) : { pixels: frames[0] };
      }

      if (currentStream) { currentStream.getTracks().forEach(t => t.stop()); }
      video.hidden = true;

      const res = await fetch(analyzeUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      onResult(data);
    } finally {
      /* Re-enable "start camera" so the user can capture again without
         reloading the page. */
      startCam.disabled = false;
      if (captureBtn) captureBtn.disabled = true;
    }
  }

  startCam.addEventListener('click', async () => {
    startCam.disabled = true;
    try {
      currentStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
      video.srcObject = currentStream;
      video.hidden = false;
      await video.play();

      if (autoCapture) {
        setTimeout(doCapture, autoCaptureDelayMs);
      } else {
        startCam.disabled = true;
        captureBtn.disabled = false;
      }
    } catch (err) {
      startCam.disabled = false;
      if (camFallbackNote) camFallbackNote.hidden = false;
      if (captureBtn) captureBtn.disabled = true;
      if (onFallback) onFallback();
    }
  });

  if (captureBtn) {
    captureBtn.addEventListener('click', doCapture);
  }
}
