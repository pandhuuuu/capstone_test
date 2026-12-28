/* Pusdalops-PB BNPB: Sidebar Drawer, Pie/Bar Charts, Cascading Kemendagri & Live Preview */

function getCsrfToken() {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : "";
}

function showToast(message, isError = false) {
  const box = document.getElementById("opsToast");
  if (!box) return;
  box.textContent = message;
  box.style.borderLeftColor = isError ? "#EF4444" : "#EA580C";
  box.hidden = false;
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => {
    box.hidden = true;
  }, 4500);
}

/* Live WIB Clock & Countdown to 07:00 WIB Cut-Off */
function startWibClock() {
  const clockEl = document.getElementById("liveWibClock");
  const cutoffEl = document.getElementById("cutoffCountdown");
  if (!clockEl && !cutoffEl) return;

  function tick() {
    const now = new Date();
    const wibFmt = new Intl.DateTimeFormat("id-ID", {
      timeZone: "Asia/Jakarta",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hour12: false,
    });
    if (clockEl) {
      clockEl.textContent = `${wibFmt.format(now).replaceAll(".", ":")} WIB`;
    }

    if (cutoffEl) {
      const parts = new Intl.DateTimeFormat("en-GB", {
        timeZone: "Asia/Jakarta",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: false,
      }).formatToParts(now);
      const h = parseInt(parts.find((p) => p.type === "hour")?.value || "0", 10);
      const m = parseInt(parts.find((p) => p.type === "minute")?.value || "0", 10);
      const s = parseInt(parts.find((p) => p.type === "second")?.value || "0", 10);

      let diff = 7 * 3600 - (h * 3600 + m * 60 + s);
      if (diff <= 0) diff += 24 * 3600;

      const remH = String(Math.floor(diff / 3600)).padStart(2, "0");
      const remM = String(Math.floor((diff % 3600) / 60)).padStart(2, "0");
      const remS = String(diff % 60).padStart(2, "0");
      cutoffEl.textContent = `${remH}j ${remM}m ${remS}d menuju cut-off 07:00 WIB`;
    }
  }

  tick();
  setInterval(tick, 1000);
}

/* Responsive Left Command Sidebar Drawer (<= 1024px) */
function initSidebarDrawer() {
  const sidebar = document.getElementById("commandSidebar");
  const openBtn = document.getElementById("sidebarOpenBtn");
  const closeBtn = document.getElementById("sidebarCloseBtn");
  const backdrop = document.getElementById("sidebarBackdrop");
  if (!sidebar || !openBtn) return;

  const setOpen = (open) => {
    sidebar.classList.toggle("is-open", open);
    openBtn.setAttribute("aria-expanded", String(open));
    if (backdrop) backdrop.hidden = !open;
    if (open && closeBtn) closeBtn.focus();
  };

  openBtn.addEventListener("click", () => setOpen(!sidebar.classList.contains("is-open")));
  closeBtn?.addEventListener("click", () => setOpen(false));
  backdrop?.addEventListener("click", () => setOpen(false));
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && sidebar.classList.contains("is-open")) {
      setOpen(false);
      openBtn.focus();
    }
  });
}

/* Native <dialog> fallback for light-dismiss where closedby="any" is unsupported */
function initDialogLightDismiss() {
  if ("closedBy" in HTMLDialogElement.prototype) return;
  const outside = (e, dialog) => {
    const r = dialog.getBoundingClientRect();
    return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
  };
  document.querySelectorAll('dialog[closedby="any"]').forEach((dialog) => {
    let pressedOutside = false;
    dialog.addEventListener("pointerdown", (e) => {
      pressedOutside = outside(e, dialog);
    });
    dialog.addEventListener("pointerup", (e) => {
      if (pressedOutside && outside(e, dialog)) dialog.close();
    });
  });
}

function openOpsDialog(id) {
  const dlg = document.getElementById(id);
  if (dlg && typeof dlg.showModal === "function") {
    dlg.showModal();
    const first = dlg.querySelector("select, input:not([type='hidden']), textarea, button:not(.dialog-close)");
    if (first) first.focus();
  }
}

function closeOpsDialog(id) {
  const dlg = document.getElementById(id);
  if (dlg && dlg.open) {
    dlg.close();
  }
}

/* Cascading Kemendagri Dropdowns (hanya aktif bila elemen anak berbentuk <select>) */
function filterChildSelect(parentVal, childSelect, preserveCurrent = false) {
  if (!childSelect || childSelect.tagName !== "SELECT") return;
  const currentVal = childSelect.value;
  let currentStillVisible = false;
  Array.from(childSelect.options).forEach((opt) => {
    if (!opt.value) {
      opt.hidden = false;
      return;
    }
    const match = !parentVal || opt.dataset.parent === parentVal;
    opt.hidden = !match;
    opt.disabled = !match;
    if (match && opt.value === currentVal) currentStillVisible = true;
  });
  if (!preserveCurrent || !currentStillVisible) {
    if (!currentStillVisible) childSelect.value = "";
  }
}

function initKemendagriCascade(provId, kabId, kecId) {
  const prov = document.getElementById(provId);
  const kab = document.getElementById(kabId);
  const kec = document.getElementById(kecId);
  if (!prov || !kab || !kec || kab.tagName !== "SELECT" || kec.tagName !== "SELECT") return;

  prov.addEventListener("change", () => {
    filterChildSelect(prov.value, kab, false);
    filterChildSelect(kab.value, kec, false);
  });
  kab.addEventListener("change", () => {
    filterChildSelect(kab.value, kec, false);
  });
}

/* Sync Now (Live BMKG + Google News Scraping) */
async function triggerSyncNow(btnEl) {
  if (!btnEl) return;
  const orig = btnEl.textContent;
  btnEl.disabled = true;
  btnEl.textContent = "Menarik data...";
  try {
    const resp = await fetch("/api/sync/", {
      method: "POST",
      headers: {
        "X-CSRFToken": getCsrfToken(),
        "X-Requested-With": "XMLHttpRequest",
      },
    });
    const data = await resp.json();
    if (!resp.ok || data.status === "error") {
      showToast(data.message || "Gagal sinkronisasi data.", true);
    } else {
      showToast(data.message || "Sinkronisasi selesai.");
      setTimeout(() => window.location.reload(), 1100);
    }
  } catch (err) {
    showToast("Terjadi gangguan koneksi saat menarik data.", true);
  } finally {
    btnEl.disabled = false;
    btnEl.textContent = orig;
  }
}

/* Quick Status Dropdown */
async function handleQuickStatus(selectEl, eventId) {
  const newStatus = selectEl.value;
  const formData = new FormData();
  formData.append("status", newStatus);
  try {
    const resp = await fetch(`/event/${encodeURIComponent(eventId)}/status-quick/`, {
      method: "POST",
      headers: {
        "X-CSRFToken": getCsrfToken(),
        "X-Requested-With": "XMLHttpRequest",
      },
      body: formData,
    });
    const data = await resp.json();
    if (!resp.ok || data.status !== "success") {
      showToast(data.message || "Gagal memperbarui status.", true);
      window.location.reload();
      return;
    }
    if (data.synced_to_logbook) {
      showToast(`Status diperbarui ke ${newStatus} & otomatis masuk ke Logbook.`);
    } else if (data.removed_from_logbook) {
      showToast(`Status diperbarui ke ${newStatus} & dikeluarkan dari Logbook.`);
    } else {
      showToast(`Status diperbarui ke ${newStatus}.`);
    }
    setTimeout(() => window.location.reload(), 650);
  } catch (err) {
    showToast("Koneksi gagal saat mengubah status.", true);
  }
}

/* Open Verification & Correction Modal (<dialog>) */
async function openVerificationModal(eventId) {
  const dlg = document.getElementById("verificationDialog");
  const form = document.getElementById("verificationForm");
  if (!dlg || !form) return;

  try {
    const resp = await fetch(`/api/event/${encodeURIComponent(eventId)}/`, {
      headers: { "X-Requested-With": "XMLHttpRequest" },
    });
    const data = await resp.json();
    if (!resp.ok) {
      showToast(data.message || "Gagal memuat detail kejadian.", true);
      return;
    }

    form.dataset.eventId = data.id;
    form.dataset.isLocked = data.is_locked ? "1" : "0";
    document.getElementById("verifTitleCode").textContent = `${data.kode_kejadian} (${data.jenis_bencana})`;
    document.getElementById("verifLeadHeadline").textContent = data.lead_article.judul || "-";
    document.getElementById("verifLeadSource").textContent = data.lead_article.nama_portal || "-";

    const summaryEl = document.getElementById("verifLeadSummary");
    if (summaryEl) {
      const snippet = (data.lead_article && data.lead_article.isi_ringkas) || "";
      summaryEl.textContent = snippet;
      summaryEl.hidden = !snippet;
    }

    const kodeIn = form.querySelector('[name="kode_kejadian"]');
    if (kodeIn) kodeIn.value = data.kode_kejadian || "";
    form.querySelector('[name="kategori_id"]').value = data.kategori_id || "";

    const provSel = form.querySelector('[name="provinsi_id"]');
    const kabInput = form.querySelector('[name="kab_kota_text"]');
    const kecInput = form.querySelector('[name="kecamatan_text"]');
    if (provSel) provSel.value = data.wilayah.provinsi_id || "";
    if (kabInput) kabInput.value = data.wilayah.kab_kota_nama || "";
    if (kecInput) kecInput.value = data.wilayah.kecamatan_nama || "";

    const locHint = document.getElementById("verifLocationHint");
    if (locHint) {
      const note = data.wilayah.auto_filled_note || "";
      locHint.textContent = note;
      locHint.hidden = !note;
    }

    form.querySelector('[name="waktu_kejadian_text"]').value = data.waktu_kejadian_text || "";

    const k = data.dampak_korban || {};
    const kStatusSel = form.querySelector('[name="korban_status"]');
    if (kStatusSel) kStatusSel.value = k.status_pelaporan || "DALAM_PENDATAAN";
    const kSebCb = form.querySelector('[name="korban_sebagian_pendataan"]');
    if (kSebCb) kSebCb.checked = Boolean(k.sebagian_dalam_pendataan);
    form.querySelector('[name="korban_meninggal"]').value = k.meninggal ?? 0;
    form.querySelector('[name="korban_luka_berat"]').value = k.luka_berat ?? 0;
    form.querySelector('[name="korban_luka_ringan"]').value = k.luka_ringan ?? 0;
    form.querySelector('[name="korban_hilang"]').value = k.hilang ?? 0;
    form.querySelector('[name="korban_mengungsi"]').value = k.mengungsi ?? 0;
    form.querySelector('[name="lokasi_pengungsi"]').value = k.lokasi_pengungsi || "";

    const r = data.dampak_kerusakan || {};
    const rStatusSel = form.querySelector('[name="kerusakan_status"]');
    if (rStatusSel) rStatusSel.value = r.status_pelaporan || "DALAM_PENDATAAN";
    const rSebCb = form.querySelector('[name="kerusakan_sebagian_pendataan"]');
    if (rSebCb) rSebCb.checked = Boolean(r.sebagian_dalam_pendataan);
    form.querySelector('[name="rumah_rb"]').value = r.rumah_rb ?? 0;
    form.querySelector('[name="rumah_rs"]').value = r.rumah_rs ?? 0;
    form.querySelector('[name="rumah_rr"]').value = r.rumah_rr ?? 0;
    form.querySelector('[name="rumah_terendam"]').value = r.rumah_terendam ?? 0;
    form.querySelector('[name="fasum"]').value = r.fasum ?? 0;
    form.querySelector('[name="luas_ha"]').value = r.luas_ha ?? 0;
    form.querySelector('[name="sarpras_keterangan"]').value = r.sarpras_keterangan || "";

    form.querySelector('[name="upaya"]').value = data.upaya || "";
    form.querySelector('[name="kondisi_mutakhir"]').value = data.kondisi_mutakhir || "";

    form.querySelector('[name="status_verifikasi"]').value = data.status_verifikasi || "PENDING";
    form.querySelector('[name="is_isu_bantuan"]').checked = Boolean(data.is_isu_bantuan);
    form.querySelector('[name="kontak_bpbd"]').value = "";
    form.querySelector('[name="catatan_konfirmasi"]').value = "";

    const saveBtn = document.getElementById("verifSaveBtn");
    if (saveBtn) {
      saveBtn.disabled = Boolean(data.is_locked);
      saveBtn.textContent = data.is_locked ? "Siklus Terkunci (Read-Only)" : "Simpan Verifikasi & Koreksi";
    }

    dlg.showModal();
    const firstInput = form.querySelector("select, input:not([type='hidden']), textarea");
    if (firstInput) firstInput.focus();
  } catch (err) {
    showToast("Gagal memuat data verifikasi.", true);
  }
}

/* Template cepat Blok 4 BPBD & Sinkronisasi Status Dampak */
function fillStandardBpbdNotes() {
  const upaya = document.getElementById("v_upaya");
  const kondisi = document.getElementById("v_kondisi");
  if (upaya && !upaya.value.trim()) {
    upaya.value = "BPBD setempat melakukan kaji cepat, koordinasi dengan instansi terkait, dan pemantauan di lokasi kejadian.";
  }
  if (kondisi && !kondisi.value.trim()) {
    kondisi.value = "Situasi kondusif dalam pemantauan Pusdalops BPBD setempat.";
  }
  showToast("Template operasional standar BPBD diisikan.");
}

function initImpactStatusControls() {
  const form = document.getElementById("verificationForm");
  if (!form) return;

  const bindGroup = (groupName, statusSelId, sebagianId) => {
    const sel = document.getElementById(statusSelId);
    const seb = document.getElementById(sebagianId);
    const inputs = form.querySelectorAll(`[data-impact-group="${groupName}"]`);
    if (!sel || !inputs.length) return;

    inputs.forEach((inp) => {
      inp.addEventListener("input", () => {
        const val = parseFloat(inp.value || "0");
        if (val > 0 && sel.value !== "TERDATA") {
          sel.value = "TERDATA";
        }
      });
    });

    sel.addEventListener("change", () => {
      if (sel.value === "NIHIL" || sel.value === "DALAM_PENDATAAN") {
        inputs.forEach((inp) => {
          inp.value = "0";
        });
        if (seb) seb.checked = false;
      }
    });
  };

  bindGroup("korban", "v_korban_status", "v_korban_sebagian");
  bindGroup("kerusakan", "v_kerusakan_status", "v_kerusakan_sebagian");
}

/* Muat Petugas Piket Berdasarkan Shift 8 Jam (Pagi / Sore / Malam / Semua 24 Jam) */
function loadShiftOfficers(textareaId, shiftKey) {
  const node = document.getElementById("shiftOfficersJson");
  const ta = document.getElementById(textareaId);
  if (!node || !ta) return;
  try {
    const map = JSON.parse(node.textContent);
    const list = Array.isArray(map[shiftKey]) ? map[shiftKey] : [];
    if (!list.length) {
      showToast(`Belum ada petugas terdaftar pada shift ${shiftKey}.`, true);
      return;
    }
    ta.value = list.join("\n");
    ta.dispatchEvent(new Event("input", { bubbles: true }));
    showToast(`Memuat ${list.length} petugas (${shiftKey === "ALL" ? "Gabungan 24 Jam" : "Shift " + shiftKey}).`);
  } catch {
    showToast("Gagal membaca daftar petugas shift.", true);
  }
}

/* AJAX Form Submit for Modals */
function bindAjaxDialogForm(formId, urlBuilder) {
  const form = document.getElementById(formId);
  if (!form) return;
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const submitBtn = form.querySelector('button[type="submit"]');
    const orig = submitBtn ? submitBtn.textContent : "";
    if (submitBtn) {
      submitBtn.disabled = true;
      submitBtn.textContent = "Menyimpan...";
    }
    try {
      const targetUrl = typeof urlBuilder === "function" ? urlBuilder(form) : urlBuilder;
      const resp = await fetch(targetUrl, {
        method: "POST",
        headers: {
          "X-CSRFToken": getCsrfToken(),
          "X-Requested-With": "XMLHttpRequest",
        },
        body: new FormData(form),
      });
      const data = await resp.json();
      if (!resp.ok || data.status !== "success") {
        showToast(data.message || "Gagal menyimpan perubahan.", true);
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = orig;
        }
        return;
      }
      showToast(data.message || "Data berhasil disimpan.");
      const dlg = form.closest("dialog");
      if (dlg && dlg.open) dlg.close();
      setTimeout(() => window.location.reload(), 650);
    } catch (err) {
      showToast("Terjadi kesalahan jaringan saat menyimpan.", true);
      if (submitBtn) {
        submitBtn.disabled = false;
        submitBtn.textContent = orig;
      }
    }
  });
}

/* Copy WhatsApp Report Summary */
async function copyWhatsAppSummary(cycleCode = "", draftId = "") {
  const params = new URLSearchParams();
  if (cycleCode) params.set("cycle", cycleCode);
  if (draftId) params.set("draft", draftId);
  try {
    const resp = await fetch(`/laporan/export/wa/?${params.toString()}`, {
      headers: { "X-Requested-With": "XMLHttpRequest" },
    });
    const data = await resp.json();
    if (!resp.ok || data.status !== "success") {
      showToast(data.message || "Gagal menyusun format WhatsApp.", true);
      return;
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(data.text);
      showToast("Ringkasan Lapsit format WhatsApp berhasil disalin.");
    } else {
      window.prompt("Salin teks laporan WhatsApp di bawah:", data.text);
    }
  } catch (err) {
    showToast("Gagal menyalin ringkasan WhatsApp.", true);
  }
}

/* Live Editable A4 Document Preview & Export on /laporan/ */
/* Bagian Tambahan Laporan (C, D, E, ...) */
let __reportExtraSections = [];

function renderReportExtraSections() {
  const container = document.getElementById("extraSectionsContainer");
  if (!container) return;
  container.innerHTML = "";
  __reportExtraSections.forEach((sec, idx) => {
    const wrap = document.createElement("div");
    wrap.className = "a4-extra-section";

    const headRow = document.createElement("div");
    headRow.className = "a4-extra-section-head";

    const h4 = document.createElement("h4");
    h4.className = "doc-sec-heading";
    h4.style.margin = "0";
    h4.style.flex = "1";

    const kodeSpan = document.createElement("span");
    kodeSpan.className = "a4-editable";
    kodeSpan.contentEditable = "true";
    kodeSpan.textContent = sec.kode_bagian || "";
    kodeSpan.addEventListener("input", () => {
      __reportExtraSections[idx].kode_bagian = (kodeSpan.innerText || "").trim();
      serializeLiveReportEdits();
    });

    const titleSpan = document.createElement("span");
    titleSpan.className = "a4-editable";
    titleSpan.contentEditable = "true";
    titleSpan.textContent = sec.judul || "Bagian Tambahan";
    titleSpan.addEventListener("input", () => {
      __reportExtraSections[idx].judul = (titleSpan.innerText || "").trim();
      serializeLiveReportEdits();
    });

    h4.appendChild(kodeSpan);
    if (sec.kode_bagian) h4.appendChild(document.createTextNode(". "));
    h4.appendChild(titleSpan);

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "btn btn-xs btn-danger a4-no-print";
    delBtn.textContent = "Hapus";
    delBtn.addEventListener("click", () => removeReportExtraSection(idx));

    headRow.appendChild(h4);
    headRow.appendChild(delBtn);

    const bodyDiv = document.createElement("div");
    bodyDiv.className = "a4-editable a4-editable-block";
    bodyDiv.contentEditable = "true";
    bodyDiv.style.whiteSpace = "pre-line";
    bodyDiv.style.marginTop = "0.25rem";
    bodyDiv.style.fontFamily = "Arial, sans-serif";
    bodyDiv.style.fontSize = "0.84rem";
    bodyDiv.textContent = sec.isi || "";
    bodyDiv.addEventListener("input", () => {
      __reportExtraSections[idx].isi = (bodyDiv.innerText || "").replace(/\r\n/g, "\n").trim();
      serializeLiveReportEdits();
    });

    wrap.appendChild(headRow);
    wrap.appendChild(bodyDiv);
    container.appendChild(wrap);
  });
  serializeLiveReportEdits();
}

function addReportExtraSection(kode, judul, isi) {
  let finalKode = (kode || "").trim();
  if (!finalKode) {
    const used = new Set(__reportExtraSections.map((s) => (s.kode_bagian || "").toUpperCase()));
    const letters = ["C", "D", "E", "F", "G"];
    finalKode = letters.find((l) => !used.has(l)) || `C${__reportExtraSections.length + 1}`;
  }
  __reportExtraSections.push({
    kode_bagian: finalKode,
    judul: judul || "Bagian Tambahan",
    isi: isi || "",
  });
  renderReportExtraSections();
  showToast(`Bagian ${finalKode}. ${judul || "Tambahan"} ditambahkan ke naskah A4.`);
}

function removeReportExtraSection(idx) {
  if (idx < 0 || idx >= __reportExtraSections.length) return;
  __reportExtraSections.splice(idx, 1);
  renderReportExtraSections();
}

function serializeLiveReportEdits() {
  const hiddenInput = document.getElementById("isiLaporanCustomInput");
  const sheet = document.getElementById("a4LiveSheet");
  if (!hiddenInput || !sheet) return null;

  const eventsMap = {};
  const updatedFieldsMap = {};
  sheet.querySelectorAll(".a4-event-item[data-event-id]").forEach((item) => {
    const evId = item.dataset.eventId;
    if (!evId) return;
    const fields = {};
    const blueList = [];
    item.querySelectorAll("[data-ev-field]").forEach((el) => {
      const key = el.dataset.evField;
      if (key) {
        fields[key] = (el.innerText || "").replace(/\r\n/g, "\n").trim();
        if (el.classList.contains("is-updated-blue")) {
          blueList.push(key);
        }
      }
    });
    eventsMap[evId] = fields;
    if (blueList.length) {
      updatedFieldsMap[evId] = blueList;
    }
  });

  const catatanEl = document.getElementById("previewCatatanPenutup");
  const tanggalEl = document.getElementById("previewTanggalLaporan");
  const kopBlock = document.getElementById("previewKopBlock");
  const kopInstansiEl = document.getElementById("previewKopInstansi");
  const kopAlamatEl = document.getElementById("previewKopAlamat");
  const kopKontakEl = document.getElementById("previewKopKontak");
  const kopEmailEl = document.getElementById("previewKopEmailWeb");
  const piketCells = sheet.querySelectorAll("#petugasPiketTableBody [data-piket-row]");
  const piketLines = [];
  piketCells.forEach((cell) => {
    const val = (cell.innerText || "").replace(/\r\n/g, " ").trim();
    if (val) piketLines.push(val);
  });

  const payload = {
    kop: {
      instansi: kopInstansiEl ? (kopInstansiEl.innerText || "").replace(/\r\n/g, " ").trim() : "",
      alamat: kopAlamatEl ? (kopAlamatEl.innerText || "").replace(/\r\n/g, " ").trim() : "",
      kontak: kopKontakEl ? (kopKontakEl.innerText || "").replace(/\r\n/g, " ").trim() : "",
      email_web: kopEmailEl ? (kopEmailEl.innerText || "").replace(/\r\n/g, " ").trim() : "",
      logo_url: kopBlock ? (kopBlock.dataset.logoUrl || "").trim() : "",
    },
    tanggal_laporan: tanggalEl ? (tanggalEl.innerText || "").replace(/\r\n/g, " ").trim() : "",
    petugas_piket: piketLines.join("\n"),
    events: eventsMap,
    updated_fields: updatedFieldsMap,
    bagian_tambahan: __reportExtraSections,
    catatan_penutup: catatanEl ? (catatanEl.innerText || "").replace(/\r\n/g, "\n").trim() : "",
  };
  hiddenInput.value = JSON.stringify(payload);
  return payload;
}

async function uploadReportKopLogo(file) {
  if (!file || !file.type.startsWith("image/")) {
    showToast("Pilih berkas gambar logo (PNG/JPG/WebP).", true);
    return;
  }
  const kopBlock = document.getElementById("previewKopBlock");
  const logoImg = document.getElementById("previewKopLogo");
  const resetBtn = document.getElementById("reportKopResetLogoBtn");
  const fd = new FormData();
  fd.append("kop_logo", file, file.name || "logo_kop.png");
  showToast("Mengunggah logo kop surat...");
  try {
    const resp = await fetch("/laporan/upload-kop-logo/", {
      method: "POST",
      headers: {
        "X-CSRFToken": getCsrfToken(),
        "X-Requested-With": "XMLHttpRequest",
      },
      body: fd,
    });
    const data = await resp.json();
    if (!resp.ok || data.status !== "success") {
      showToast(data.message || "Gagal mengunggah logo kop surat.", true);
      return;
    }
    if (kopBlock) kopBlock.dataset.logoUrl = data.logo_url || "";
    if (logoImg && data.logo_url) logoImg.src = `${data.logo_url}?w=240&fit=max&auto=format`;
    if (resetBtn) resetBtn.hidden = !data.logo_url;
    serializeLiveReportEdits();
    showToast(data.message || "Logo kop surat berhasil diperbarui.");
  } catch {
    showToast("Gagal terhubung saat mengunggah logo.", true);
  }
}

async function resetReportKopLogo() {
  const kopBlock = document.getElementById("previewKopBlock");
  const logoImg = document.getElementById("previewKopLogo");
  const resetBtn = document.getElementById("reportKopResetLogoBtn");
  const fd = new FormData();
  fd.append("reset_logo", "1");
  try {
    const resp = await fetch("/laporan/upload-kop-logo/", {
      method: "POST",
      headers: {
        "X-CSRFToken": getCsrfToken(),
        "X-Requested-With": "XMLHttpRequest",
      },
      body: fd,
    });
    const data = await resp.json();
    if (!resp.ok || data.status !== "success") {
      showToast(data.message || "Gagal mereset logo.", true);
      return;
    }
    if (kopBlock) kopBlock.dataset.logoUrl = "";
    if (logoImg && kopBlock?.dataset.defaultLogo) logoImg.src = kopBlock.dataset.defaultLogo;
    if (resetBtn) resetBtn.hidden = true;
    serializeLiveReportEdits();
    showToast("Logo kop dikembalikan ke logo bawaan BNPB.");
  } catch {
    showToast("Gagal terhubung saat mereset logo.", true);
  }
}

function submitFormCopyToAction(formEl, targetAction) {
  const tempForm = document.createElement("form");
  tempForm.method = "POST";
  tempForm.action = targetAction;
  tempForm.style.display = "none";

  const fd = new FormData(formEl);
  for (const [k, v] of fd.entries()) {
    const inp = document.createElement("input");
    inp.type = "hidden";
    inp.name = k;
    inp.value = String(v);
    tempForm.appendChild(inp);
  }
  document.body.appendChild(tempForm);
  tempForm.submit();
  setTimeout(() => tempForm.remove(), 1200);
}

async function exportLiveReport(format) {
  const form = document.getElementById("reportDraftForm");
  if (!form) {
    showToast("Formulir laporan tidak ditemukan.", true);
    return;
  }

  // Pastikan isi edit langsung di A4 tersinkronisasi ke form
  const prevNomor = document.getElementById("previewNomor");
  const prevJudul = document.getElementById("previewJudul");
  const prevNarasi = document.getElementById("previewNarasi");
  const nomorIn = document.getElementById("nomorLap");
  const judulIn = document.getElementById("judulLap");
  const narasiIn = document.getElementById("narasiLap");
  if (prevNomor && nomorIn) nomorIn.value = (prevNomor.innerText || "").trim() || nomorIn.value;
  if (prevJudul && judulIn) judulIn.value = (prevJudul.innerText || "").trim() || judulIn.value;
  if (prevNarasi && narasiIn) narasiIn.value = (prevNarasi.innerText || "").trim();
  serializeLiveReportEdits();

  if (format === "wa") {
    try {
      const resp = await fetch("/laporan/export/wa/", {
        method: "POST",
        headers: {
          "X-CSRFToken": getCsrfToken(),
          "X-Requested-With": "XMLHttpRequest",
        },
        body: new FormData(form),
      });
      const data = await resp.json();
      if (!resp.ok || data.status !== "success") {
        showToast(data.message || "Gagal menyusun format WhatsApp.", true);
        return;
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(data.text);
        showToast("Ringkasan Lapsit (termasuk edit langsung) berhasil disalin ke clipboard.");
      } else {
        window.prompt("Salin teks laporan WhatsApp di bawah:", data.text);
      }
    } catch {
      showToast("Gagal menyalin ringkasan WhatsApp.", true);
    }
    return;
  }

  if (format === "pdf") {
    submitFormCopyToAction(form, "/laporan/export/pdf/");
    showToast("Menyiapkan unduhan PDF sesuai isi live edit...");
  } else if (format === "docx") {
    submitFormCopyToAction(form, "/laporan/export/docx/");
    showToast("Menyiapkan unduhan Word (.docx) sesuai isi live edit...");
  }
}

function initLiveReportPreview() {
  const form = document.getElementById("reportDraftForm");
  const sheet = document.getElementById("a4LiveSheet");
  const nomorIn = document.getElementById("nomorLap");
  const judulIn = document.getElementById("judulLap");
  const narasiIn = document.getElementById("narasiLap");
  const prevNomor = document.getElementById("previewNomor");
  const prevJudul = document.getElementById("previewJudul");
  const prevNarasi = document.getElementById("previewNarasi");
  const prevTanggal = document.getElementById("previewTanggalLaporan");
  const prevTanggalPiket = document.getElementById("previewTanggalPiket");
  const piketTextarea = document.getElementById("petugasPiketReport");
  const piketTableBody = document.getElementById("petugasPiketTableBody");
  const prevEmpty = document.getElementById("previewEmptyNote");
  const selectedCounter = document.getElementById("selectedEventCounter");
  const badge = document.getElementById("liveEditStatusBadge");

  if (!nomorIn && !judulIn && !narasiIn && !sheet) return;

  const markDirty = () => {
    if (badge) {
      badge.textContent = "Perubahan belum disimpan";
      badge.classList.add("is-dirty");
    }
  };

  // Sync tanggal laporan ke judul H. Petugas Piket
  prevTanggal?.addEventListener("input", () => {
    if (prevTanggalPiket) prevTanggalPiket.textContent = (prevTanggal.innerText || "").trim();
    serializeLiveReportEdits();
    markDirty();
  });

  // Bidirectional sync Petugas Shift textarea <-> dinamis A4 table (min 5 baris, berkembang otomatis)
  const renderPiketTableRows = (names) => {
    if (!piketTableBody) return;
    const count = Math.max(5, names.length);
    piketTableBody.innerHTML = "";
    for (let idx = 0; idx < count; idx += 1) {
      const tr = document.createElement("tr");
      const tdNo = document.createElement("td");
      tdNo.className = "piket-no";
      tdNo.textContent = String(idx + 1);
      const tdName = document.createElement("td");
      tdName.className = "piket-name a4-editable";
      tdName.contentEditable = "true";
      tdName.dataset.piketRow = String(idx + 1);
      tdName.spellcheck = false;
      tdName.textContent = names[idx] || "";
      tr.appendChild(tdNo);
      tr.appendChild(tdName);
      piketTableBody.appendChild(tr);
    }
  };

  piketTextarea?.addEventListener("input", () => {
    if (!piketTableBody) return;
    const names = piketTextarea.value.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
    renderPiketTableRows(names);
    serializeLiveReportEdits();
    markDirty();
  });

  // Muat bagian tambahan (C, D, E, ...) tersimpan
  const extraNode = document.getElementById("bagianTambahanJson");
  if (extraNode) {
    try {
      const parsed = JSON.parse(extraNode.textContent);
      __reportExtraSections = Array.isArray(parsed) ? parsed : [];
    } catch {
      __reportExtraSections = [];
    }
    renderReportExtraSections();
  }

  piketTableBody?.addEventListener("input", () => {
    if (!piketTextarea) return;
    const vals = [];
    piketTableBody.querySelectorAll("[data-piket-row]").forEach((cell) => {
      const t = (cell.innerText || "").trim();
      if (t) vals.push(t);
    });
    piketTextarea.value = vals.join("\n");
    serializeLiveReportEdits();
    markDirty();
  });

  // Form -> A4 sync
  nomorIn?.addEventListener("input", () => {
    if (prevNomor) prevNomor.textContent = nomorIn.value || "-";
    markDirty();
  });
  judulIn?.addEventListener("input", () => {
    if (prevJudul) prevJudul.textContent = judulIn.value || "Laporan Harian Situasi Bencana";
    markDirty();
  });
  narasiIn?.addEventListener("input", () => {
    if (prevNarasi) prevNarasi.textContent = narasiIn.value || "";
    markDirty();
  });

  // A4 -> Form bidirectional sync
  prevNomor?.addEventListener("input", () => {
    if (nomorIn) nomorIn.value = (prevNomor.innerText || "").trim();
    markDirty();
  });
  prevJudul?.addEventListener("input", () => {
    if (judulIn) judulIn.value = (prevJudul.innerText || "").trim();
    markDirty();
  });
  prevNarasi?.addEventListener("input", () => {
    if (narasiIn) narasiIn.value = (prevNarasi.innerText || "").replace(/\r\n/g, "\n").trim();
    markDirty();
  });

  // Pulihkan penanda warna biru dari draft tersimpan
  const updNode = document.getElementById("updatedFieldsJson");
  if (updNode && sheet) {
    try {
      const savedBlue = JSON.parse(updNode.textContent);
      if (savedBlue && typeof savedBlue === "object") {
        Object.entries(savedBlue).forEach(([evId, keys]) => {
          const item = sheet.querySelector(`.a4-event-item[data-event-id="${CSS.escape(evId)}"]`);
          if (!item || !Array.isArray(keys)) return;
          keys.forEach((k) => {
            const el = item.querySelector(`[data-ev-field="${CSS.escape(k)}"]`);
            if (el) el.classList.add("is-updated-blue");
          });
        });
      }
    } catch {
      /* ignore malformed JSON */
    }
  }

  sheet?.addEventListener("input", () => {
    serializeLiveReportEdits();
    markDirty();
  });

  form?.addEventListener("submit", () => {
    if (prevNomor && nomorIn) nomorIn.value = (prevNomor.innerText || "").trim() || nomorIn.value;
    if (prevJudul && judulIn) judulIn.value = (prevJudul.innerText || "").trim() || judulIn.value;
    if (prevNarasi && narasiIn) narasiIn.value = (prevNarasi.innerText || "").trim();
    serializeLiveReportEdits();
  });

  const checkboxes = document.querySelectorAll('input[name="kejadian_ids"]');
  if (checkboxes.length) {
    const syncEvents = () => {
      let visibleCount = 0;
      checkboxes.forEach((cb) => {
        const block = document.querySelector(`.a4-event-item[data-event-id="${CSS.escape(cb.value)}"]`);
        if (block) {
          block.hidden = !cb.checked;
          if (cb.checked) {
            visibleCount += 1;
            const numEl = block.querySelector(".a4-event-num");
            if (numEl) numEl.textContent = String(visibleCount);
          }
        }
      });
      if (selectedCounter) selectedCounter.textContent = `${visibleCount} dipilih`;
      if (prevEmpty) prevEmpty.hidden = visibleCount > 0;
    };
    checkboxes.forEach((cb) => cb.addEventListener("change", syncEvents));
    syncEvents();
  }

  const kopLogoInput = document.getElementById("reportKopLogoInput");
  if (kopLogoInput) {
    kopLogoInput.addEventListener("change", () => {
      const f = kopLogoInput.files && kopLogoInput.files[0];
      if (f) uploadReportKopLogo(f);
      kopLogoInput.value = "";
    });
  }

  serializeLiveReportEdits();
}

function selectAllLogbookEvents() {
  const checkboxes = document.querySelectorAll('input[name="kejadian_ids"]');
  let count = 0;
  checkboxes.forEach((cb) => {
    const isFromLb = cb.dataset.fromLogbook === "1";
    cb.checked = isFromLb;
    if (isFromLb) count += 1;
    cb.dispatchEvent(new Event("change"));
  });
  showToast(`${count} kejadian dari Logbook dimuat ke naskah laporan.`);
}

/* =========================================================
   LOGBOOK EDITOR (/logbook/)
   ========================================================= */
let __logbookEntries = [];
let __logbookTemplates = {};

function syncLogbookEntriesInput() {
  const hiddenInput = document.getElementById("logbookEntriesJsonInput");
  const counterEl = document.getElementById("logbookRowCount");
  if (hiddenInput) {
    hiddenInput.value = JSON.stringify(__logbookEntries);
  }
  if (counterEl) {
    counterEl.textContent = String(__logbookEntries.length);
  }
}

function renderLogbookRows() {
  const tbody = document.getElementById("logbookTableBody");
  if (!tbody) return;
  tbody.innerHTML = "";

  if (!__logbookEntries.length) {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td colspan="7" style="text-align:center; padding:1.25rem; color:var(--ink-muted);">Belum ada baris catatan pada logbook. Klik "+ Tambah Baris Manual" atau sisipkan kejadian dari siklus di atas.</td>`;
    tbody.appendChild(tr);
    syncLogbookEntriesInput();
    return;
  }

  const fieldDefs = [
    { key: "waktu_jenis", placeholder: "Tanggal/Jam WIB\nJenis Kejadian...", centered: true },
    { key: "lokasi", placeholder: "Prov. ...\nKab./Kota ...\nKec. / Ds. ...", centered: true },
    { key: "dampak", placeholder: "Korban Jiwa:\n• ...\n\nKerugian Materiil:\n• ...", centered: false },
    { key: "keterangan", placeholder: "Kronologi:\n...\n\nUpaya:\n• ...", centered: false },
    { key: "sumber_informasi", placeholder: "Pusdalops BPBD\nvia WA / Tlp.\n\nDiinput oleh:\n...", centered: true },
  ];

  __logbookEntries.forEach((entry, idx) => {
    const tr = document.createElement("tr");

    const tdNo = document.createElement("td");
    tdNo.className = "lb-no-cell";
    tdNo.textContent = `${idx + 1}.`;
    tr.appendChild(tdNo);

    fieldDefs.forEach((f) => {
      const td = document.createElement("td");
      const ta = document.createElement("textarea");
      ta.className = f.centered ? "logbook-cell-input is-centered" : "logbook-cell-input";
      ta.placeholder = f.placeholder;
      ta.value = entry[f.key] || "";
      ta.addEventListener("input", () => {
        __logbookEntries[idx][f.key] = ta.value;
        syncLogbookEntriesInput();
      });
      td.appendChild(ta);
      tr.appendChild(td);
    });

    const tdAct = document.createElement("td");
    tdAct.style.textAlign = "center";
    tdAct.style.paddingTop = "0.5rem";
    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "btn btn-sm btn-danger";
    delBtn.title = "Hapus baris ini";
    delBtn.textContent = "Hapus";
    delBtn.addEventListener("click", () => removeLogbookRow(idx));
    tdAct.appendChild(delBtn);
    tr.appendChild(tdAct);

    tbody.appendChild(tr);
  });

  syncLogbookEntriesInput();
}

function addEventToLogbook(eventId) {
  const tpl = __logbookTemplates[eventId];
  if (!tpl) {
    showToast("Template kejadian tidak ditemukan.", true);
    return;
  }
  __logbookEntries.push({
    kejadian_id: tpl.kejadian_id || eventId,
    kode_kejadian: tpl.kode_kejadian || "",
    waktu_jenis: tpl.waktu_jenis || "",
    lokasi: tpl.lokasi || "",
    dampak: tpl.dampak || "",
    keterangan: tpl.keterangan || "",
    sumber_informasi: tpl.sumber_informasi || "",
  });
  renderLogbookRows();
  showToast("Kejadian berhasil disisipkan ke tabel logbook.");
}

function addManualLogbookRow() {
  __logbookEntries.push({
    kejadian_id: "",
    kode_kejadian: "",
    waktu_jenis: "",
    lokasi: "",
    dampak: "",
    keterangan: "",
    sumber_informasi: "",
  });
  renderLogbookRows();
  const tbody = document.getElementById("logbookTableBody");
  const lastRow = tbody?.lastElementChild;
  const firstTa = lastRow?.querySelector("textarea");
  if (firstTa) firstTa.focus();
}

function removeLogbookRow(idx) {
  if (idx < 0 || idx >= __logbookEntries.length) return;
  __logbookEntries.splice(idx, 1);
  renderLogbookRows();
}

function exportLiveLogbook(format) {
  const form = document.getElementById("logbookForm");
  if (!form) {
    showToast("Formulir logbook tidak ditemukan.", true);
    return;
  }
  syncLogbookEntriesInput();
  if (format === "pdf") {
    submitFormCopyToAction(form, "/logbook/export/pdf/");
    showToast("Menyiapkan unduhan Logbook PDF...");
  } else if (format === "docx") {
    submitFormCopyToAction(form, "/logbook/export/docx/");
    showToast("Menyiapkan unduhan Logbook Word (.docx)...");
  }
}

function initLogbookEditor() {
  const tbody = document.getElementById("logbookTableBody");
  if (!tbody) return;

  const initNode = document.getElementById("logbookInitialEntriesJson");
  const tplNode = document.getElementById("logbookEventTemplatesJson");
  try {
    __logbookEntries = initNode ? JSON.parse(initNode.textContent) : [];
    if (!Array.isArray(__logbookEntries)) __logbookEntries = [];
  } catch {
    __logbookEntries = [];
  }
  try {
    __logbookTemplates = tplNode ? JSON.parse(tplNode.textContent) : {};
    if (!__logbookTemplates || typeof __logbookTemplates !== "object") __logbookTemplates = {};
  } catch {
    __logbookTemplates = {};
  }

  const form = document.getElementById("logbookForm");
  form?.addEventListener("submit", () => {
    syncLogbookEntriesInput();
  });

  // Live sync metadata header & 10-row Petugas Piket Pusdalops table
  const lbJudulIn = document.getElementById("lbJudul");
  const lbHariIn = document.getElementById("lbHari");
  const lbTanggalIn = document.getElementById("lbTanggal");
  const lbPetugasIn = document.getElementById("lbPetugas");
  const lbSheetJudul = document.getElementById("lbSheetJudul");
  const lbSheetHari = document.getElementById("lbSheetHari");
  const lbSheetTanggal = document.getElementById("lbSheetTanggal");
  const lbPiketBody = document.getElementById("lbPiketPreviewBody");

  lbJudulIn?.addEventListener("input", () => {
    if (lbSheetJudul) lbSheetJudul.textContent = lbJudulIn.value || "CATATAN HARIAN / LOG BOOK BENCANA PUSDALOPS BNPB";
  });
  lbHariIn?.addEventListener("input", () => {
    if (lbSheetHari) lbSheetHari.textContent = lbHariIn.value || "-";
  });
  lbTanggalIn?.addEventListener("input", () => {
    if (lbSheetTanggal) lbSheetTanggal.textContent = lbTanggalIn.value || "-";
  });
  lbPetugasIn?.addEventListener("input", () => {
    if (!lbPiketBody) return;
    const names = lbPetugasIn.value.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
    const count = Math.max(5, names.length);
    lbPiketBody.innerHTML = "";
    for (let idx = 0; idx < count; idx += 1) {
      const tr = document.createElement("tr");
      const tdNo = document.createElement("td");
      tdNo.className = "piket-no";
      tdNo.textContent = String(idx + 1);
      const tdName = document.createElement("td");
      tdName.className = "piket-name";
      tdName.textContent = names[idx] || "";
      tr.appendChild(tdNo);
      tr.appendChild(tdName);
      lbPiketBody.appendChild(tr);
    }
  });

  renderLogbookRows();
}

/* Render Dashboard Categorization & Operational Charts */
function initCategorizationCharts() {
  const dataNode = document.getElementById("chartDataJson");
  if (!dataNode || typeof Chart === "undefined") return;

  let chartData;
  try {
    chartData = JSON.parse(dataNode.textContent);
  } catch {
    return;
  }

  Chart.defaults.font.family = "'Plus Jakarta Sans', system-ui, sans-serif";
  Chart.defaults.color = "#334155";

  // 1. Diagram Pie / Doughnut: Komposisi Kategori Bencana (%)
  const pieCanvas = document.getElementById("chartCategoryPie");
  if (pieCanvas && Array.isArray(chartData.pie_categories)) {
    const pieRows = chartData.pie_categories;
    new Chart(pieCanvas, {
      type: "doughnut",
      data: {
        labels: pieRows.map((r) => `${r.label} (${r.pct}%)`),
        datasets: [
          {
            data: pieRows.map((r) => r.total),
            backgroundColor: pieRows.map((r) => r.color),
            borderColor: "#FFFFFF",
            borderWidth: 2,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "52%",
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (ctx) => ` ${ctx.label}: ${ctx.raw} kejadian`,
            },
          },
        },
      },
    });
  }

  // 2. Stacked Horizontal Bar: Status Verifikasi per Kategori Bencana
  const catCanvas = document.getElementById("chartByCategory");
  if (catCanvas && Array.isArray(chartData.by_category)) {
    const rows = chartData.by_category;
    new Chart(catCanvas, {
      type: "bar",
      data: {
        labels: rows.map((r) => r.label),
        datasets: [
          {
            label: "Terverifikasi",
            data: rows.map((r) => r.terverifikasi),
            backgroundColor: "#065F46",
            borderRadius: 2,
          },
          {
            label: "Pending",
            data: rows.map((r) => r.pending),
            backgroundColor: "#D97706",
            borderRadius: 2,
          },
          {
            label: "Hoaks",
            data: rows.map((r) => r.hoaks),
            backgroundColor: "#B91C1C",
            borderRadius: 2,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            position: "bottom",
            labels: { boxWidth: 11, padding: 12, font: { size: 11 } },
          },
        },
        scales: {
          x: {
            stacked: true,
            beginAtZero: true,
            ticks: { precision: 0 },
            grid: { color: "#E2E8F0" },
          },
          y: {
            stacked: true,
            grid: { display: false },
          },
        },
      },
    });
  }

  // 3. Horizontal Bar: Sebaran Wilayah / Provinsi Terdampak
  const provCanvas = document.getElementById("chartByProvince");
  if (provCanvas && Array.isArray(chartData.by_province)) {
    const provs = chartData.by_province;
    new Chart(provCanvas, {
      type: "bar",
      data: {
        labels: provs.map((p) => p.label),
        datasets: [
          {
            label: "Kejadian",
            data: provs.map((p) => p.count),
            backgroundColor: "#0B192C",
            borderRadius: 2,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
        },
        scales: {
          x: {
            beginAtZero: true,
            ticks: { precision: 0 },
            grid: { color: "#E2E8F0" },
          },
          y: {
            grid: { display: false },
            ticks: { font: { size: 10.5 } },
          },
        },
      },
    });
  }

  // 4. Vertical Bar: Distribusi Kejadian per Shift Piket
  const shiftCanvas = document.getElementById("chartByShift");
  if (shiftCanvas && Array.isArray(chartData.by_shift)) {
    const shifts = chartData.by_shift;
    new Chart(shiftCanvas, {
      type: "bar",
      data: {
        labels: shifts.map((s) => s.label),
        datasets: [
          {
            label: "Kejadian",
            data: shifts.map((s) => s.count),
            backgroundColor: ["#0369A1", "#EA580C", "#0B192C"],
            borderRadius: 4,
            maxBarThickness: 56,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
        },
        scales: {
          y: {
            beginAtZero: true,
            ticks: { precision: 0 },
            grid: { color: "#E2E8F0" },
          },
          x: {
            grid: { display: false },
          },
        },
      },
    });
  }

  // 5. Doughnut: Proporsi Rumpun Bencana
  const rumpunCanvas = document.getElementById("chartByRumpun");
  if (rumpunCanvas && Array.isArray(chartData.by_rumpun)) {
    const rumpuns = chartData.by_rumpun;
    new Chart(rumpunCanvas, {
      type: "doughnut",
      data: {
        labels: rumpuns.map((r) => `${r.label} (${r.count})`),
        datasets: [
          {
            data: rumpuns.map((r) => r.count),
            backgroundColor: rumpuns.map((r) => r.color || "#0B192C"),
            borderColor: "#FFFFFF",
            borderWidth: 2,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "52%",
        plugins: {
          legend: {
            position: "bottom",
            labels: { boxWidth: 12, padding: 12, font: { size: 11 } },
          },
        },
      },
    });
  }

  // 6. Horizontal Bar: Sumber Berita & Pemantauan Teratas
  const sourceCanvas = document.getElementById("chartBySource");
  if (sourceCanvas && chartData.sources && Array.isArray(chartData.sources.top_portals)) {
    const portals = chartData.sources.top_portals;
    new Chart(sourceCanvas, {
      type: "bar",
      data: {
        labels: portals.map((p) => p.label),
        datasets: [
          {
            label: "Artikel / Laporan",
            data: portals.map((p) => p.count),
            backgroundColor: "#C2410C",
            borderRadius: 2,
          },
        ],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
        },
        scales: {
          x: {
            beginAtZero: true,
            ticks: { precision: 0 },
            grid: { color: "#E2E8F0" },
          },
          y: {
            grid: { display: false },
            ticks: { font: { size: 10.5 } },
          },
        },
      },
    });
  }
}

document.addEventListener("DOMContentLoaded", () => {
  startWibClock();
  initSidebarDrawer();
  initDialogLightDismiss();
  initCategorizationCharts();
  initKemendagriCascade("v_prov", "v_kab", "v_kec");
  initKemendagriCascade("m_prov", "m_kab", "m_kec");
  initImpactStatusControls();
  initLiveReportPreview();
  initLogbookEditor();

  bindAjaxDialogForm("verificationForm", (form) => `/event/${encodeURIComponent(form.dataset.eventId)}/update/`);
  bindAjaxDialogForm("manualEntryForm", "/event/create/");
  bindAjaxDialogForm("mergeEventsForm", "/event/merge/");
});
