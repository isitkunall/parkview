// Reads a pass with the laptop camera. Each picture goes to this laptop's own server and is
// thrown away there. Typing the code always works too.
const EVERY_MS = 700;
const QUIET_MS = 5000; // the same pass is not read twice in a row
const box = document.querySelector("[data-scan]");
const button = document.querySelector("[data-camera]");
const text = document.querySelector("[data-camera-text]");
const result = document.querySelector("[data-result]");
const confirm = document.querySelector("[data-confirm]");
const video = document.querySelector("[data-scan] video");
let stream = null;
let last = { code: null, at: 0 };

function line(tag, words, css) {
  const item = document.createElement(tag);
  item.textContent = words;
  if (css) item.className = css;
  return item;
}

function show(r) {
  result.className = `result r-${r.state}`;
  const parts = [line("h2", r.title)];
  if (r.bay) {
    const bay = line("p", `${r.bay} `, "result-bay");
    bay.append(line("span", `Zone ${r.zone}, until ${r.until}`));
    parts.push(bay);
  }
  if (r.checked_at && r.state === "already_checked") {
    parts.push(line("p", `First checked at ${r.checked_at}.`));
  }
  parts.push(line("p", r.todo));
  result.replaceChildren(...parts);
  confirm.hidden = !r.can_confirm;
  confirm.elements.code.value = r.code || "";
}

function stop(message) {
  stream?.getTracks().forEach((t) => t.stop());
  stream = null;
  video.hidden = true;
  button.textContent = "Start camera";
  text.textContent = message || "The camera is off.";
}

async function takePicture() {
  const paper = document.createElement("canvas");
  const k = Math.min(1, 960 / video.videoWidth);
  paper.width = video.videoWidth * k;
  paper.height = video.videoHeight * k;
  paper.getContext("2d").drawImage(video, 0, 0, paper.width, paper.height);
  return new Promise((done) => paper.toBlob(done, "image/jpeg", 0.85));
}

async function read() {
  if (!stream) return;
  try {
    const reply = await fetch(box.dataset.api, {
      method: "POST",
      headers: { "Content-Type": "image/jpeg", "X-CSRF-Token": box.dataset.token },
      body: await takePicture(),
    });
    if (!stream) return; // stopped while this picture was being read
    if (reply.status === 401 || reply.status === 403) {
      stop("Log in again, then start the camera.");
      return;
    }
    if (reply.ok) {
      const r = await reply.json();
      if (!stream) return;
      const again = r.code && r.code === last.code && Date.now() - last.at < QUIET_MS;
      if (r.code) last = { code: r.code, at: Date.now() };
      if (r.state !== "no_code" && !again) show(r);
      text.textContent = r.state === "no_code" ? "Looking for a QR code." : `Read ${r.code || "a code"}.`;
    } else {
      text.textContent = "Waiting a moment.";
    }
  } catch {
    if (!stream) return;
    text.textContent = "The website does not answer. Trying again.";
  }
  if (stream) setTimeout(read, EVERY_MS);
}

button?.addEventListener("click", async () => {
  if (stream) {
    stop();
    return;
  }
  text.textContent = "Starting the camera.";
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: "environment", width: { ideal: 1280 } },
      audio: false,
    });
    video.srcObject = stream;
    video.hidden = false;
    await video.play();
    button.textContent = "Stop camera";
    text.textContent = "Looking for a QR code.";
    setTimeout(read, 300);
  } catch {
    stop("No camera can be used here. Type the code or choose a picture.");
  }
});
addEventListener("pagehide", () => stream && stop());
