const $ = (id) => document.getElementById(id);

async function loadHeritages() {
  const res = await fetch("/api/heritages");
  const list = await res.json();
  const sel = $("heritage");
  sel.innerHTML = "";
  for (const h of list) {
    const opt = document.createElement("option");
    opt.value = h.id;
    opt.textContent = h.era ? `${h.name} (${h.era})` : h.name;
    sel.appendChild(opt);
  }
}

function setBusy(busy, msg) {
  $("askBtn").disabled = busy;
  $("guideBtn").disabled = busy;
  const s = $("status");
  if (busy || msg) {
    s.classList.remove("hidden");
    s.textContent = msg || "처리 중…";
  } else {
    s.classList.add("hidden");
  }
}

function badgeClass(type) {
  if (type === "heritage_meta") return "meta";
  if (type === "wikipedia") return "wiki";
  return "";
}

function renderResult(data) {
  $("answer").classList.remove("hidden");
  $("answerBody").textContent = data.answer || "";

  const ev = $("evidence");
  const list = $("evidenceList");
  list.innerHTML = "";
  if (data.no_citation || !data.evidence || data.evidence.length === 0) {
    ev.classList.remove("hidden");
    $("evCount").textContent = "";
    const li = document.createElement("li");
    li.textContent = "이 답변에는 인용된 근거가 없습니다.";
    list.appendChild(li);
    return;
  }
  ev.classList.remove("hidden");
  $("evCount").textContent = `${data.evidence.length}건`;
  for (const e of data.evidence) {
    const li = document.createElement("li");
    const link = e.source_url
      ? ` · <a href="${e.source_url}" target="_blank" rel="noreferrer">원문</a>`
      : "";
    li.innerHTML = `<strong>[근거 ${e.n}]</strong> ${e.title}` +
      `<span class="badge ${badgeClass(e.source_type)}">${e.source_label}</span>${link}`;
    list.appendChild(li);
  }
}

async function ask() {
  const heritage_id = $("heritage").value;
  const question = $("question").value.trim();
  if (!question) return;
  setBusy(true, "문서 수집·답변 생성 중…");
  try {
    const res = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ heritage_id, question }),
    });
    if (!res.ok) throw new Error((await res.json()).detail || "오류");
    const data = await res.json();
    if (data.collected_titles && data.collected_titles.length)
      setBusy(false, "수집한 문서: " + data.collected_titles.join(", "));
    else setBusy(false, "");
    renderResult(data);
  } catch (e) {
    setBusy(false, "오류: " + e.message);
  }
}

async function guide() {
  const heritage_id = $("heritage").value;
  setBusy(true, "관람 포인트 정리 중…");
  try {
    const res = await fetch(`/api/guide/${heritage_id}`);
    if (!res.ok) throw new Error((await res.json()).detail || "오류");
    setBusy(false, "");
    renderResult(await res.json());
  } catch (e) {
    setBusy(false, "오류: " + e.message);
  }
}

$("askBtn").addEventListener("click", ask);
$("guideBtn").addEventListener("click", guide);
$("question").addEventListener("keydown", (e) => { if (e.key === "Enter") ask(); });
loadHeritages();
