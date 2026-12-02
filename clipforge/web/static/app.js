const $ = (id) => document.getElementById(id);
const form = $("make-form");
const go = $("go");
const progress = $("progress");
const barFill = $("bar-fill");
const progressMsg = $("progress-msg");
const progressPct = $("progress-pct");
const errorBox = $("error");
const results = $("results");
const history = $("history");
const historyList = $("history-list");

let pollTimer = null;

function showError(message) {
  errorBox.textContent = message;
  errorBox.classList.remove("hidden");
}

function clearError() {
  errorBox.textContent = "";
  errorBox.classList.add("hidden");
}

function setProgress(value, message) {
  const pct = Math.round(value * 100);
  barFill.style.width = pct + "%";
  progressPct.textContent = pct + "%";
  progressMsg.textContent = message || "Working";
}

function clipCard(jobId, clip, vertical) {
  const card = document.createElement("article");
  card.className = "clip" + (vertical ? "" : " horizontal");

  const video = document.createElement("video");
  video.controls = true;
  video.preload = "metadata";
  video.playsInline = true;
  if (clip.poster) video.poster = `/api/jobs/${jobId}/files/${clip.poster}`;
  video.src = `/api/jobs/${jobId}/files/${clip.file}`;
  card.appendChild(video);

  const body = document.createElement("div");
  body.className = "clip-body";

  const head = document.createElement("div");
  head.className = "clip-head";
  const title = document.createElement("strong");
  title.textContent = `Clip ${String(clip.index).padStart(2, "0")}`;
  const chip = document.createElement("span");
  chip.className = "chip";
  chip.textContent = `${Math.round(clip.duration)}s · ${clip.score.toFixed(2)}`;
  head.append(title, chip);

  const meta = document.createElement("div");
  meta.className = "clip-meta";
  meta.textContent = `${clip.start.toFixed(1)}s → ${clip.end.toFixed(1)}s · ${clip.reason}`;

  const text = document.createElement("p");
  text.className = "clip-text";
  text.textContent = clip.text;

  const actions = document.createElement("div");
  actions.className = "actions";

  const download = document.createElement("a");
  download.href = `/api/jobs/${jobId}/files/${clip.file}`;
  download.download = `clip-${String(clip.index).padStart(2, "0")}.mp4`;
  download.textContent = "Download";

  const copy = document.createElement("button");
  copy.type = "button";
  copy.textContent = "Copy transcript";
  copy.addEventListener("click", async () => {
    await navigator.clipboard.writeText(clip.text);
    copy.textContent = "Copied";
    setTimeout(() => (copy.textContent = "Copy transcript"), 1400);
  });

  const more = document.createElement("button");
  more.type = "button";
  more.textContent = "More";
  more.addEventListener("click", () => {
    text.classList.toggle("open");
    more.textContent = text.classList.contains("open") ? "Less" : "More";
  });

  actions.append(download, copy, more);
  body.append(head, meta, text, actions);
  card.append(body);
  return card;
}

function renderClips(job) {
  results.replaceChildren();
  (job.clips || []).forEach((clip) => results.append(clipCard(job.id, clip, !!job.vertical)));
}

async function poll(jobId) {
  const response = await fetch(`/api/jobs/${jobId}`);
  const job = await response.json();
  if (!response.ok) throw new Error(job.detail || "job not found");

  setProgress(job.progress ?? 0, job.message || "");

  if (job.status === "done") {
    clearInterval(pollTimer);
    pollTimer = null;
    go.disabled = false;
    setProgress(1, job.title ? `Done · ${job.title}` : "Done");
    job.clips.forEach((c) => (c.score = Number(c.score) || 0));
    renderClips(job);
    loadHistory();
    return;
  }

  if (job.status === "error") {
    clearInterval(pollTimer);
    pollTimer = null;
    go.disabled = false;
    progress.classList.add("hidden");
    showError(job.error || "Something failed.");
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearError();
  results.replaceChildren();

  const payload = {
    source: $("source").value.trim(),
    count: Number($("count").value) || 5,
    min_seconds: Number($("min_seconds").value) || 15,
    max_seconds: Number($("max_seconds").value) || 60,
    vertical: $("vertical").checked,
    captions: $("captions").checked,
    crop_mode: $("crop_mode").checked ? "blur" : "crop",
    model: $("model").value,
    language: $("language").value || null,
  };
  if (payload.target_seconds === undefined) {
    payload.target_seconds = Math.min(payload.max_seconds, Math.max(payload.min_seconds, (payload.min_seconds + payload.max_seconds) / 2));
  }

  if (!payload.source) {
    showError("Paste a link or a file path first.");
    return;
  }

  go.disabled = true;
  progress.classList.remove("hidden");
  setProgress(0, "Queueing");

  try {
    const response = await fetch("/api/jobs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail ? JSON.stringify(data.detail) : "could not start the job");

    if (pollTimer) clearInterval(pollTimer);
    pollTimer = setInterval(() => poll(data.id).catch((err) => {
      clearInterval(pollTimer);
      pollTimer = null;
      go.disabled = false;
      showError(err.message);
    }), 1500);
  } catch (err) {
    go.disabled = false;
    progress.classList.add("hidden");
    showError(err.message);
  }
});

async function loadJob(jobId) {
  const response = await fetch(`/api/jobs/${jobId}`);
  const job = await response.json();
  if (!response.ok || job.status !== "done") return;
  job.clips.forEach((c) => (c.score = Number(c.score) || 0));
  renderClips(job);
  setProgress(1, job.title || "Done");
  progress.classList.remove("hidden");
  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function loadHistory() {
  const response = await fetch("/api/jobs");
  if (!response.ok) return;
  const jobs = await response.json();
  const done = jobs.filter((job) => job.status === "done" && (job.clips || []).length);
  if (!done.length) {
    history.classList.add("hidden");
    return;
  }
  history.classList.remove("hidden");
  historyList.replaceChildren();
  done.slice(0, 12).forEach((job) => {
    const item = document.createElement("div");
    item.className = "history-item";
    const label = document.createElement("span");
    label.textContent = job.title || job.source;
    const count = document.createElement("span");
    count.textContent = `${job.clips.length} clips · ${job.created}`;
    item.append(label, count);
    item.addEventListener("click", () => loadJob(job.id));
    historyList.append(item);
  });
}

loadHistory();
