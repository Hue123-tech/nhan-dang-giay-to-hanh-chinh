const rows = document.querySelector("#rows");
const empty = document.querySelector("#empty");
const message = document.querySelector("#message");
const fileInput = document.querySelector("#file-input");
const typeNames = { administrative: "Văn bản hành chính", citizen_id: "Căn cước công dân", birth_certificate: "Giấy khai sinh", driver_license: "Giấy phép lái xe", unknown: "Chưa xác định" };

function dateText(value) {
  const date = new Date(value);
  return Number.isNaN(date.valueOf()) ? value : date.toLocaleString("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

let version = 0;
let pending = false;

async function load() {
  const current = ++version;

  const params = new URLSearchParams({ search: document.querySelector("#search").value, doc_type: document.querySelector("#type-filter").value, status: document.querySelector("#status-filter").value });
  try {
    const response = await fetch(`/api/documents?${params}`);
    const items = await response.json();
    if (current !== version) return;
    if (!response.ok) throw new Error();
    const focusId = rows.contains(document.activeElement) ? document.activeElement.id : "";
    pending = items.some(item => item.status === "Đang nhận dạng");
    document.querySelector("#waiting").hidden = !pending;
    rows.replaceChildren();
    empty.hidden = items.length !== 0;
    for (const item of items) {
      const tr = document.createElement("tr");
      const values = [dateText(item.uploaded_at), item.original_name, typeNames[item.doc_type] || item.doc_type, item.number || "", item.summary || "", item.status];
      values.forEach((value, index) => {
        const td = document.createElement("td");
        if (index === 4) {
          const link = document.createElement("a");
          link.id = "open-" + item.id;
          link.href = `/review?id=${encodeURIComponent(item.id)}`;
          link.textContent = value || "Mở giấy tờ";
          td.append(link);
        } else td.textContent = value;
        tr.append(td);
      });
      if (item.status === "Lỗi nhận dạng") tr.lastChild.title = item.error || "Không nhận dạng được tệp. Kiểm tra ảnh rõ, đúng chiều rồi tải lại.";
      const action = document.createElement("td");
      const remove = document.createElement("button");
      remove.id = "delete-" + item.id;
      remove.setAttribute("aria-label", "Xóa " + item.original_name);
      remove.textContent = "Xóa";
      remove.className = "danger";
      remove.addEventListener("click", async () => {
        if (!confirm("Xóa giấy tờ này?")) return;
        try {
          const response = await fetch(`/api/documents/${encodeURIComponent(item.id)}`, { method: "DELETE" });
          if (!response.ok) throw new Error();
        } catch {
          message.textContent = "Không xóa được giấy tờ. Tải lại danh sách rồi thử lại.";
        }
        await load();
      });
      action.append(remove);
      tr.append(action);
      rows.append(tr);
    }
    const replacement = document.getElementById(focusId);
    if (replacement) replacement.focus({ preventScroll: true });
  } catch { message.textContent = "Không tải được danh sách. Kiểm tra kết nối rồi thử lại."; }
}

async function upload(files) {
  const selected = [...files];
  if (!selected.length) return;
  const failures = [];
  for (const file of selected) {
    const body = new FormData();
    body.append("file", file);
    try {
      const response = await fetch("/api/documents", { method: "POST", body });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || "Không tải được tệp. Chọn tệp khác.");
    } catch (error) { failures.push(`${file.name}: ${error.message}`); }
  }
  message.textContent = failures.join(" | ");
  fileInput.value = "";
  await load();
}

document.querySelector("#upload-button").addEventListener("click", () => fileInput.click());
document.querySelector("#empty-upload").addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", () => upload(fileInput.files));
document.querySelector("#export-button").addEventListener("click", () => {
  const params = new URLSearchParams({ search: document.querySelector("#search").value, doc_type: document.querySelector("#type-filter").value, status: document.querySelector("#status-filter").value });
  location.href = `/api/export.csv?${params}`;
});
document.querySelector("#search").addEventListener("input", () => { clearTimeout(window.searchTimer); window.searchTimer = setTimeout(load, 180); });
document.querySelector("#type-filter").addEventListener("change", load);
document.querySelector("#status-filter").addEventListener("change", load);
document.addEventListener("dragover", event => event.preventDefault());
document.addEventListener("drop", event => { event.preventDefault(); upload(event.dataTransfer.files); });
load();
setInterval(async () => {
  if (pending) await load();
}, 2500);
