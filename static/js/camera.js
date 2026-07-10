/* Camera/upload shim for the farmer dashboard's plant check. getUserMedia
   and canvas pixel reads are browser-only APIs with no Python equivalent,
   so this file only captures a photo and sends it — the diagnosis itself
   runs server-side in the Flask endpoint it posts to. */

/* Downscales to keep the upload small/fast. */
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

function initFileUpload({ inputId, analyzeUrl, onResult, onStart = null, extra = null }) {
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
        body: JSON.stringify({ image: dataUrl, ...(extra ? extra() : {}) }),
      });
      const data = await res.json();
      onResult(data);
    } finally {
      /* Reset so selecting the same file again still fires 'change'. */
      input.value = '';
    }
  });
}

/* Starts the camera and auto-captures/analyzes shortly after the stream
   is ready — no separate "capture" click needed. */
function initCameraFeature({ analyzeUrl, onFallback, onResult, onProgress = null, autoCaptureDelayMs = 1200, extra = null }) {
  const video = document.getElementById('video');
  const canvas = document.getElementById('canvas');
  const startCam = document.getElementById('startCam');
  const camFallbackNote = document.getElementById('camFallbackNote');

  let currentStream = null;

  async function doCapture() {
    if (!video.videoWidth) return;

    try {
      if (onProgress) onProgress();
      const payload = { image: captureImage(video, canvas), ...(extra ? extra() : {}) };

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
    }
  }

  startCam.addEventListener('click', async () => {
    startCam.disabled = true;
    try {
      currentStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } });
      video.srcObject = currentStream;
      video.hidden = false;
      await video.play();
      setTimeout(doCapture, autoCaptureDelayMs);
    } catch (err) {
      startCam.disabled = false;
      if (camFallbackNote) camFallbackNote.hidden = false;
      if (onFallback) onFallback();
    }
  });
}
