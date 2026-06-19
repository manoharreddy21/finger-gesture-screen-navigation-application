const video = document.querySelector("#camera");
const canvas = document.querySelector("#landmarks");
const context = canvas.getContext("2d");
const startButton = document.querySelector("#startCamera");
const cameraPanel = document.querySelector(".camera-panel");
const cameraStatus = document.querySelector("#cameraStatus");
const gestureStatus = document.querySelector("#gestureStatus");
const cursor = document.querySelector("#gestureCursor");
const message = document.querySelector("#message");

let camera;
let hands;
let pinchActive = false;
let firstTapAt = 0;
let messageTimer;
let cursorX = window.innerWidth / 2;
let cursorY = window.innerHeight / 2;

function showMessage(text) {
  message.textContent = text;
  message.classList.add("visible");
  clearTimeout(messageTimer);
  messageTimer = setTimeout(() => message.classList.remove("visible"), 1800);
}

function distance(a, b) {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

function activateAt(x, y) {
  const target = document.elementFromPoint(x, y)?.closest("a, button");
  if (!target || target === startButton) {
    showMessage("Move the cursor over a link, then double pinch");
    return;
  }
  showMessage("Opening link");
  target.click();
}

function updateTargetHighlight(x, y) {
  document.querySelectorAll(".gesture-hover").forEach((element) => element.classList.remove("gesture-hover"));
  document.elementFromPoint(x, y)?.closest("a, button")?.classList.add("gesture-hover");
}

function onResults(results) {
  canvas.width = video.videoWidth || 640;
  canvas.height = video.videoHeight || 400;
  context.save();
  context.clearRect(0, 0, canvas.width, canvas.height);
  context.drawImage(results.image, 0, 0, canvas.width, canvas.height);

  const landmarks = results.multiHandLandmarks?.[0];
  if (!landmarks) {
    gestureStatus.textContent = "Show one hand to the camera";
    cursor.classList.remove("visible", "pinching");
    pinchActive = false;
    context.restore();
    return;
  }

  drawConnectors(context, landmarks, HAND_CONNECTIONS, { color: "#38bdf8", lineWidth: 3 });
  drawLandmarks(context, landmarks, { color: "#ffffff", fillColor: "#2563eb", lineWidth: 1, radius: 3 });
  context.restore();

  const indexTip = landmarks[8];
  const thumbTip = landmarks[4];
  const targetX = (1 - indexTip.x) * window.innerWidth;
  const targetY = indexTip.y * window.innerHeight;
  cursorX += (targetX - cursorX) * 0.38;
  cursorY += (targetY - cursorY) * 0.38;
  cursor.style.left = `${cursorX}px`;
  cursor.style.top = `${cursorY}px`;
  cursor.classList.add("visible");
  updateTargetHighlight(cursorX, cursorY);

  const pinching = distance(indexTip, thumbTip) < 0.055;
  cursor.classList.toggle("pinching", pinching);
  gestureStatus.textContent = pinching ? "Pinch detected" : "Tracking index finger";

  if (pinching && !pinchActive) {
    const now = performance.now();
    if (now - firstTapAt < 460) {
      firstTapAt = 0;
      activateAt(cursorX, cursorY);
    } else {
      firstTapAt = now;
      showMessage("Tap once more");
    }
  }
  pinchActive = pinching;
}

async function startCamera() {
  startButton.disabled = true;
  startButton.textContent = "Starting…";
  cameraPanel.classList.add("visible");
  cameraStatus.textContent = "Starting";

  try {
    hands = new Hands({
      locateFile: (file) => `https://cdn.jsdelivr.net/npm/@mediapipe/hands/${file}`,
    });
    hands.setOptions({
      maxNumHands: 1,
      modelComplexity: 1,
      minDetectionConfidence: 0.65,
      minTrackingConfidence: 0.65,
      selfieMode: true,
    });
    hands.onResults(onResults);

    camera = new Camera(video, {
      onFrame: async () => hands.send({ image: video }),
      width: 640,
      height: 400,
    });
    await camera.start();
    cameraStatus.textContent = "Live";
    document.querySelector(".status-dot").style.background = "#22c55e";
    startButton.textContent = "Camera running";
    gestureStatus.textContent = "Show one hand to the camera";
  } catch (error) {
    console.error(error);
    cameraStatus.textContent = "Blocked";
    gestureStatus.textContent = "Camera permission was denied or unavailable";
    startButton.disabled = false;
    startButton.textContent = "Try camera again";
    showMessage("Please allow camera access");
  }
}

startButton.addEventListener("click", startCamera);
