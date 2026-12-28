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
    document.getElementById("verifTitleCode").textContent = `${data.kode_kejadian} (${data.jenis_bencana})`;
    document.getElementById("verifLeadHeadline").textContent = data.lead_article.judul || "-";
    document.getElementById("verifLeadSource").textContent = data.lead_article.nama_portal || "-";

    const summaryEl = document.getElementById("verifLeadSummary");
    if (summaryEl) {
      const snippet = (data.lead_article && data.lead_article.isi_ringkas) || "";
      summaryEl.textContent = snippet;
      summaryEl.hidden = !snippet;
    }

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
    form.querySelector('[name="korban_meninggal"]').value = k.meninggal ?? 0;
    form.querySelector('[name="korban_luka_berat"]').value = k.luka_berat ?? 0;
    form.querySelector('[name="korban_luka_ringan"]').value = k.luka_ringan ?? 0;
    form.querySelector('[name="korban_hilang"]').value = k.hilang ?? 0;
    form.querySelector('[name="korban_mengungsi"]').value = k.mengungsi ?? 0;
    form.querySelector('[name="lokasi_pengungsi"]').value = k.lokasi_pengungsi || "";

    const r = data.dampak_kerusakan || {};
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
let __blueUpdateMode = false;

function toggleBlueUpdateMode() {
  __blueUpdateMode = !__blueUpdateMode;
  const btn = document.getElementById("toggleBlueUpdateBtn");
  if (btn) {
    btn.textContent = __blueUpdateMode ? "Mode Update Biru: ON" : "Mode Update Biru: OFF";
    btn.classList.toggle("btn-info", __blueUpdateMode);
  }
  showToast(
    __blueUpdateMode
      ? "Mode Update Biru aktif: data yang Anda sunting di A4 akan ditandai warna biru."
      : "Mode Update Biru dimatikan."
  );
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
  const piketCells = sheet.querySelectorAll("#petugasPiketTableBody [data-piket-row]");
  const piketLines = [];
  piketCells.forEach((cell) => {
    const val = (cell.innerText || "").replace(/\r\n/g, " ").trim();
    if (val) piketLines.push(val);
  });

  const payload = {
    tanggal_laporan: tanggalEl ? (tanggalEl.innerText || "").replace(/\r\n/g, " ").trim() : "",
    petugas_piket: piketLines.join("\n"),
    events: eventsMap,
    updated_fields: updatedFieldsMap,
    catatan_penutup: catatanEl ? (catatanEl.innerText || "").replace(/\r\n/g, "\n").trim() : "",
  };
  hiddenInput.value = JSON.stringify(payload);
  return payload;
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

  // Bidirectional sync Petugas Shift textarea <-> 10-row A4 table
  piketTextarea?.addEventListener("input", () => {
    if (!piketTableBody) return;
    const names = piketTextarea.value.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
    const cells = piketTableBody.querySelectorAll("[data-piket-row]");
    cells.forEach((cell, idx) => {
      cell.textContent = names[idx] || "";
    });
    serializeLiveReportEdits();
    markDirty();
  });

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

  sheet?.addEventListener("input", (evt) => {
    const target = evt.target;
    if (__blueUpdateMode && target instanceof HTMLElement && target.dataset.evField) {
      target.classList.add("is-updated-blue");
    }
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
    const nameCells = lbPiketBody.querySelectorAll(".piket-name");
    nameCells.forEach((cell, idx) => {
      cell.textContent = names[idx] || "";
    });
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
  initLiveReportPreview();
  initLogbookEditor();

  bindAjaxDialogForm("verificationForm", (form) => `/event/${encodeURIComponent(form.dataset.eventId)}/update/`);
  bindAjaxDialogForm("manualEntryForm", "/event/create/");
  bindAjaxDialogForm("mergeEventsForm", "/event/merge/");
});
