const id = new URLSearchParams(location.search).get("id");
const fieldsNode = document.querySelector("#fields");
const scan = document.querySelector("#scan");
const viewport = document.querySelector("#scan-viewport");
const outline = document.querySelector("#outline");
const message = document.querySelector("#message");
let item;
let page = 0;
let zoom = 1;
let dirty = false;
let activeInput;
let busy = false;
const panel = document.querySelector(".form-panel");
const selectType = document.querySelector("#doc-type");

async function request(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    let detail = "Không thực hiện được thao tác. Kiểm tra dữ liệu rồi thử lại.";
    try { detail = (await response.json()).detail || detail; } catch {}
    throw new Error(detail);
  }
  return response.status === 204 ? null : response.json();
}

function showMessage(text, success = false) {
  message.textContent = text;
  message.classList.toggle("success", success);
}

function showPage() {
  const count = Math.max(1, item.page_count || 1);
  page = Math.max(0, Math.min(page, count - 1));
  document.querySelector("#prev-page").disabled = page === 0;
  document.querySelector("#next-page").disabled = page + 1 === count;
  scan.src = `/api/documents/${encodeURIComponent(id)}/pages/${page}`;
  document.querySelector("#page-label").textContent = `${page + 1} / ${count}`;
  outline.hidden = true;
  scan.onload = () => activeInput && highlight(activeInput, false);
}

function formatDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value || "")) return value || "";
  return `${value.slice(8, 10)}/${value.slice(5, 7)}/${value.slice(0, 4)}`;
}

function isDate(field) {
  return ["date_of_birth", "issue_date", "registration_date", "valid_until"].includes(field.name);
}

function grow(input) {
  input.style.height = "auto";
  input.style.height = `${input.scrollHeight}px`;
}

function makeForm() {
  fieldsNode.replaceChildren();
  for (const field of item.fields) {
    const row = document.createElement("div");
    row.className = "field-row";
    const label = document.createElement("label");
    label.htmlFor = `field-${field.name}`;
    label.textContent = field.label;
    const long = /summary|recipient|address|issuer|issuing|trích yếu|nơi|cơ quan|ban hành/i.test(`${field.name} ${field.label}`);
    const input = document.createElement(long ? "textarea" : "input");
    input.id = `field-${field.name}`;
    input.className = "field-input";
    input.spellcheck = false;
    input.value = isDate(field) ? formatDate(field.value) : field.value || "";
    input.dataset.name = field.name;
    input.dataset.lines = JSON.stringify(field.line_indexes || []);
    input.dataset.confidence = String(field.confidence || 0);
    input.dataset.raw = field.raw || "";
    const note = document.createElement("span");
    note.className = "field-note";
    const updateCheck = () => {
      const needsCheck = item.status === "Chờ kiểm tra" && (!input.value.trim() || field.confidence < 0.8);
      input.classList.toggle("needs-check", needsCheck);
      const differs = field.raw !== null && field.raw !== undefined && input.value !== (isDate(field) ? formatDate(field.raw) : field.raw);
      note.hidden = !needsCheck && !differs;
      note.textContent = [differs ? `Máy đọc: ${isDate(field) ? formatDate(field.raw) : field.raw}` : "", needsCheck ? "Cần kiểm tra" : ""].filter(Boolean).join(" · ");
    };
    input.addEventListener("input", () => { dirty = true; updateCheck(); if (long) grow(input); });
    input.addEventListener("focus", () => { activeInput = input; highlight(input, true); });
    input.addEventListener("keydown", event => {
      if (event.key !== "Enter" || event.isComposing) return;
      if (event.shiftKey && long) return;
      event.preventDefault();
      if (event.ctrlKey) {
        event.stopPropagation();
        save();
      }
      else {
        const inputs = [...fieldsNode.querySelectorAll("input,textarea")];
        inputs[inputs.indexOf(input) + 1]?.focus();
      }
    });
    updateCheck();
    row.append(label, input, note);
    fieldsNode.append(row);
    if (long) grow(input);
  }
}

function highlight(input, switchPage) {
  if (!item) return;
  const indexes = JSON.parse(input.dataset.lines);
  const lines = indexes.map(index => item.lines[index]).filter(line => line && line.page === page);
  if (!lines.length) {
    const first = indexes.map(index => item.lines[index]).find(Boolean);
    if (first && switchPage) { page = first.page; showPage(); }
    outline.hidden = true;
    return;
  }
  if (!scan.complete || !scan.naturalWidth) return;
  const rect = scan.getBoundingClientRect();
  const base = viewport.getBoundingClientRect();
  const sx = rect.width / scan.naturalWidth;
  const sy = rect.height / scan.naturalHeight;
  const bounds = lines.reduce((box, line) => ({
    x0: Math.min(box.x0, line.bbox.x0), y0: Math.min(box.y0, line.bbox.y0),
    x1: Math.max(box.x1, line.bbox.x1), y1: Math.max(box.y1, line.bbox.y1)
  }), { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity });
  const left = rect.left - base.left + viewport.scrollLeft + bounds.x0 * sx;
  const top = rect.top - base.top + viewport.scrollTop + bounds.y0 * sy;
  outline.style.left = `${left}px`;
  outline.style.top = `${top}px`;
  outline.style.width = `${(bounds.x1 - bounds.x0) * sx}px`;
  outline.style.height = `${(bounds.y1 - bounds.y0) * sy}px`;
  outline.hidden = false;
  const right = left + outline.offsetWidth;
  if (left < viewport.scrollLeft) viewport.scrollLeft = left;
  else if (right > viewport.scrollLeft + viewport.clientWidth) viewport.scrollLeft = right - viewport.clientWidth;
  if (top < viewport.scrollTop) viewport.scrollTop = top;
  else if (top + outline.offsetHeight > viewport.scrollTop + viewport.clientHeight) viewport.scrollTop = top + outline.offsetHeight - viewport.clientHeight;
}

function render(data) {
  item = data;
  activeInput = null;
  const pending = item.status === "Đang nhận dạng";
  document.querySelector("#heading").textContent = item.original_name;
  document.querySelector("#status").textContent = pending
    ? "Đang nhận dạng, thường mất dưới một phút mỗi trang."
    : item.error || item.status;
  selectType.value = item.doc_type;
  selectType.disabled = pending || Boolean(item.error);
  for (const button of document.querySelectorAll("#save, #save-next")) {
    button.disabled = !item.fields.length;
  }
  document.querySelector(".scan-tools").hidden = !item.page_count;
  if (item.page_count) showPage();
  makeForm();
}

const url = `/api/documents/${encodeURIComponent(id)}`;

async function refresh() {
  try {
    render(await request(url));
    if (item.status === "Đang nhận dạng") setTimeout(refresh, 2500);
  } catch (error) {
    showMessage(error.message);
  }
}

async function write(action) {
  if (busy || !item) return;
  busy = true;
  panel.inert = true;
  try {
    await action();
  } catch (error) {
    showMessage(error.message);
  } finally {
    busy = false;
    panel.inert = false;
  }
}

function put(path, data) {
  return request(url + path, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data)
  });
}

function save(next = false) {
  if (!item?.fields.length) return;
  return write(async () => {
    const fields = {};
    for (const input of fieldsNode.querySelectorAll(".field-input")) {
      fields[input.dataset.name] = input.value;
    }
    render(await put("/fields", { fields }));
    dirty = false;
    showMessage("Đã lưu.", true);
    if (next) {
      const entries = await request("/api/documents?status=" + encodeURIComponent("Chờ kiểm tra"));
      const entry = entries.at(-1);
      location.href = entry ? `/review?id=${entry.id}` : "/";
    }
  });
}

document.querySelector("#save").onclick = () => save();
document.querySelector("#save-next").onclick = () => save(true);
document.querySelector("#export").onclick = () => {
  if (!dirty || confirm("Xuất bản đã lưu, không gồm các thay đổi trên màn hình?")) {
    location.href = url + "/export";
  }
};
document.querySelector("#delete").onclick = () => write(async () => {
  if (!confirm("Xóa giấy tờ này?")) return;
  await request(url, { method: "DELETE" });
  dirty = false;
  location.href = "/";
});
selectType.onchange = () => write(async () => {
  const doc_type = selectType.value;
  selectType.value = item.doc_type;
  if (!confirm("Đổi loại sẽ thay thế các trường hiện tại. Tiếp tục?")) return;
  render(await put("/type", { doc_type }));
  dirty = false;
  message.textContent = "";
});
document.querySelector("#zoom-in").addEventListener("click", () => { zoom = Math.min(2.5, zoom + .15); scan.style.width = `${zoom * 100}%`; activeInput && highlight(activeInput, false); });
document.querySelector("#zoom-out").addEventListener("click", () => { zoom = Math.max(.4, zoom - .15); scan.style.width = `${zoom * 100}%`; activeInput && highlight(activeInput, false); });
document.querySelector("#fit").addEventListener("click", () => { zoom = 1; scan.style.width = "100%"; activeInput && highlight(activeInput, false); });
document.querySelector("#prev-page").addEventListener("click", () => { page--; showPage(); });
document.querySelector("#next-page").addEventListener("click", () => { page++; showPage(); });
window.addEventListener("resize", () => activeInput && highlight(activeInput, false));
window.addEventListener("beforeunload", event => { if (dirty) { event.preventDefault(); event.returnValue = ""; } });
document.addEventListener("keydown", event => { if (!event.isComposing && event.ctrlKey && event.key === "Enter") { event.preventDefault(); save(); } });
if (!id) message.textContent = "Không có giấy tờ được chọn. Quay lại danh sách để mở giấy tờ.";
else refresh();
