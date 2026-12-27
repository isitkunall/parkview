// Reads the QR code of an entrance sign, from the live camera or from a picture. Pictures stay on
// this device. Only the address of a car park is sent, and the server says if it is one of ours.
const EVERY_MS = 160;
const QUIET_MS = 4000; // the same wrong code is not reported again and again
const SIZES = [900, 1600, 500]; // a big photo is tried at more than one size
const box = document.querySelector("[data-scan]");
const video = box.querySelector("video");
const button = document.querySelector("[data-camera]");
const light = document.querySelector("[data-light]");
const text = document.querySelector("[data-camera-text]");
const problem = document.querySelector("[data-problem]");
const paper = document.createElement("canvas");
const pen = paper.getContext("2d", { willReadFrequently: true });
let stream = null;
let busy = false;
let last = { text: "", at: 0 };

function say(words) {
  problem.textContent = words;
  problem.hidden = !words;
}

function look(source, width, height, most) {
  const k = Math.min(1, most / Math.max(width, height));
  paper.width = Math.round(width * k);
  paper.height = Math.round(height * k);
  pen.drawImage(source, 0, 0, paper.width, paper.height);
  const { data } = pen.getImageData(0, 0, paper.width, paper.height);
  const found = window.jsQR(data, paper.width, paper.height, { inversionAttempts: "attemptBoth" });
  return found?.data || null;
}

// A pass is private, so its code is never sent from here.
function address(found) {
  if (/^[0-9A-Z]{4}-?[0-9A-Z]{4}$/i.test(found.trim())) throw new Error("pass");
  const link = URL.canParse(found) ? new URL(found) : null;
  if (link?.pathname.startsWith("/pass/")) throw new Error("pass");
  if (!/^https?:$/.test(link?.protocol) || !/^\/f\/[^/]+\/?$/.test(link.pathname)) {
    throw new Error("other");
  }
  return link.origin + link.pathname;
}

async function open(found) {
  let code;
  try {
    code = address(found);
  } catch (e) {
    say(
      e.message === "pass"
        ? "This is a parking pass. Scan the code on the entrance sign."
        : "This is not a BaySense entrance code. Scan the code on the entrance sign.",
    );
    return;
  }
  try {
    const reply = await fetch(`/api/scan?code=${encodeURIComponent(code)}`, { cache: "no-store" });
    const answer = await reply.json();
    if (!reply.ok) {
      say(`${answer.error.message} Scan the code on the entrance sign.`);
      return;
    }
    say("");
    box.classList.add("found");
    text.textContent = `Opening ${answer.name}.`;
    stop(text.textContent);
    location.assign(answer.open);
  } catch {
    say("The website does not answer. Check the Wi-Fi and try again.");
  }
}

function stop(words) {
  stream?.getTracks().forEach((t) => t.stop());
  stream = null;
  video.hidden = true;
  light.hidden = true;
  box.classList.remove("looking");
  button.querySelector("span").textContent = "Start camera";
  text.textContent = words || "The camera is off.";
}

async function read() {
  if (!stream) return;
  if (!busy && video.readyState >= 2) {
    const found = look(video, video.videoWidth, video.videoHeight, SIZES[0]);
    if (found && !(found === last.text && Date.now() - last.at < QUIET_MS)) {
      last = { text: found, at: Date.now() };
      busy = true;
      await open(found);
      busy = false;
    }
  }
  if (stream) setTimeout(read, EVERY_MS);
}

const WHY = {
  NotAllowedError: "The camera is blocked. Allow it in the browser settings, or choose a picture.",
  NotFoundError: "No camera was found. Choose a picture or type the code.",
  NotReadableError: "Another app uses the camera. Close it, or choose a picture.",
};

button.addEventListener("click", async () => {
  if (stream) {
    stop();
    return;
  }
  say("");
  text.textContent = "Starting the camera.";
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 } },
      audio: false,
    });
    video.srcObject = stream;
    video.hidden = false;
    await video.play();
    const [track] = stream.getVideoTracks();
    light.hidden = !track.getCapabilities?.().torch;
    light.setAttribute("aria-pressed", "false");
    light.querySelector("span").textContent = "Light on";
    box.classList.add("looking");
    button.querySelector("span").textContent = "Stop camera";
    text.textContent = "Looking for a QR code.";
    read();
  } catch (e) {
    stop();
    say(WHY[e.name] || "The camera did not start. Choose a picture or type the code.");
  }
});

light.addEventListener("click", async () => {
  const on = light.getAttribute("aria-pressed") !== "true";
  try {
    await stream.getVideoTracks()[0].applyConstraints({ advanced: [{ torch: on }] });
    light.setAttribute("aria-pressed", String(on));
    light.querySelector("span").textContent = on ? "Light off" : "Light on";
  } catch {
    light.hidden = true;
  }
});

document.querySelector("[data-picture]").addEventListener("change", async ({ target }) => {
  const [file] = target.files;
  target.value = "";
  if (!file) return;
  say("");
  try {
    const picture = await createImageBitmap(file);
    let found = null;
    for (const size of SIZES) found ||= look(picture, picture.width, picture.height, size);
    picture.close();
    if (found) await open(found);
    else say("No QR code was found in this picture. Go closer and keep the whole code in view.");
  } catch {
    say("This file is not a picture that we can read. Choose a JPEG or PNG.");
  }
});

// Browsers allow a live camera only on this laptop itself or over HTTPS.
if (!navigator.mediaDevices?.getUserMedia) {
  document.querySelector("[data-no-camera]").hidden = false;
  button.disabled = true;
}
addEventListener("pagehide", () => stream && stop());
