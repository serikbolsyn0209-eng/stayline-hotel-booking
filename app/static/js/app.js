function tjs(key, params = {}) {
  const dict = window.I18N || {};
  let text = dict[key] || key;
  for (const [k, v] of Object.entries(params)) {
    text = text.replaceAll(`{${k}}`, String(v));
  }
  return text;
}

function showToast(message, isError = false) {
  let container = document.getElementById("toast-container");
  if (!container) {
    container = document.createElement("div");
    container.id = "toast-container";
    container.className = "toast-container";
    document.body.appendChild(container);
  }
  const toast = document.createElement("div");
  toast.className = "toast" + (isError ? " error" : "");
  toast.textContent = message;
  container.appendChild(toast);
  setTimeout(() => toast.remove(), 4000);
}

function formatMoney(num) {
  return Math.round(Number(num || 0)).toLocaleString("ru-RU") + " ₸";
}

function extractApiError(data) {
  if (!data) return tjs("err_generic");
  if (Array.isArray(data.errors) && data.errors.length > 0) {
    return data.errors.map(e => `${e.field}: ${e.message}`).join("; ");
  }
  if (typeof data.detail === "string") return data.detail;
  return tjs("err_check_input");
}

function closeModal(modalId) {
  const el = document.getElementById(modalId);
  if (el) el.style.display = "none";
}

function initLangTabs() {
  document.querySelectorAll(".lang-tabs-wrap").forEach(wrap => {
    const btns = wrap.querySelectorAll(".lang-tab-btn");
    const panes = wrap.querySelectorAll(".lang-tab-pane");
    btns.forEach(btn => {
      btn.addEventListener("click", () => {
        const target = btn.dataset.langTab;
        btns.forEach(b => b.classList.toggle("active", b.dataset.langTab === target));
        panes.forEach(p => p.classList.toggle("active", p.dataset.langPane === target));
      });
    });
  });
}

function setStarPickerValue(targetId, value) {
  const num = Math.max(1, Math.min(5, parseInt(value, 10) || 5));
  const hidden = document.getElementById(targetId);
  if (hidden) hidden.value = String(num);

  const label = document.getElementById(`${targetId}_label`);
  if (label) label.textContent = `${num} / 5`;

  const picker = document.querySelector(`.star-picker[data-target="${targetId}"]`);
  if (picker) {
    picker.querySelectorAll(".star-pick-btn").forEach(btn => {
      const v = parseInt(btn.dataset.val, 10);
      btn.classList.toggle("active", v <= num);
    });
  }
}

function initStarPickers() {
  document.querySelectorAll(".star-picker").forEach(picker => {
    const targetId = picker.dataset.target;
    picker.querySelectorAll(".star-pick-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        setStarPickerValue(targetId, btn.dataset.val);
      });
    });
  });
}

function initRatingInfoToggle() {
  const btn = document.getElementById("rating-info-toggle");
  const body = document.getElementById("rating-info-body");
  if (!btn || !body) return;
  btn.addEventListener("click", () => {
    const expanded = btn.getAttribute("aria-expanded") === "true";
    btn.setAttribute("aria-expanded", String(!expanded));
    body.style.display = expanded ? "none" : "block";
  });
}

async function logoutUser() {
  await fetch("/api/auth/logout", { method: "POST" });
  window.location.href = "/";
}

async function toggleFavorite(roomId, btnEl, updateText = false) {
  const res = await fetch(`/api/favorites/toggle/${roomId}`, { method: "POST" });
  if (res.status === 401) {
    window.location.href = "/login?next=" + encodeURIComponent(window.location.pathname);
    return;
  }
  const data = await res.json();
  if (!res.ok) {
    showToast(extractApiError(data), true);
    return;
  }
  if (btnEl) {
    btnEl.classList.toggle("is-fav", data.is_favorite);
    if (updateText) {
      btnEl.textContent = data.is_favorite ? tjs("in_favorites") : tjs("add_to_favorites");
    }
  }
  showToast(data.message);
}

// Dynamic room booking price calculator
function initRoomCalculator() {
  const form = document.getElementById("booking-add-form");
  if (!form) return;

  const nightly = parseFloat(form.dataset.price || "0");
  const checkInEl = document.getElementById("check_in");
  const checkOutEl = document.getElementById("check_out");
  const bfastEl = document.getElementById("include_breakfast");
  const transferEl = document.getElementById("include_transfer");
  const lateEl = document.getElementById("include_late_checkout");

  function recalc() {
    const d1 = new Date(checkInEl.value);
    const d2 = new Date(checkOutEl.value);
    const diff = Math.round((d2 - d1) / (1000 * 60 * 60 * 24));
    const nights = diff > 0 ? diff : 0;

    let extras = 0;
    if (bfastEl && bfastEl.checked) extras += 6500 * nights;
    if (transferEl && transferEl.checked) extras += 12000;
    if (lateEl && lateEl.checked) extras += 8500;

    const base = nights * nightly;
    const total = base + extras;

    const nightsOut = document.getElementById("calc-nights");
    const baseOut = document.getElementById("calc-base");
    const extrasOut = document.getElementById("calc-extras");
    const totalOut = document.getElementById("calc-total");

    if (nightsOut) nightsOut.textContent = nights > 0 ? `${nights} ${tjs("nights_short")}` : tjs("invalid_dates");
    if (baseOut) baseOut.textContent = formatMoney(base);
    if (extrasOut) extrasOut.textContent = formatMoney(extras);
    if (totalOut) totalOut.textContent = formatMoney(total);
  }

  [checkInEl, checkOutEl, bfastEl, transferEl, lateEl].forEach(el => {
    if (el) el.addEventListener("change", recalc);
  });
  recalc();

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("booking-form-error");
    if (errBox) errBox.style.display = "none";

    const payload = {
      room_id: parseInt(form.dataset.roomId, 10),
      check_in: checkInEl.value,
      check_out: checkOutEl.value,
      guests_count: parseInt(document.getElementById("guests_count").value, 10),
      include_breakfast: bfastEl ? bfastEl.checked : false,
      include_transfer: transferEl ? transferEl.checked : false,
      include_late_checkout: lateEl ? lateEl.checked : false,
    };

    const res = await fetch("/api/cart/items", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });

    if (res.status === 401) {
      window.location.href = "/login?next=" + encodeURIComponent(window.location.pathname);
      return;
    }

    const data = await res.json();
    if (!res.ok) {
      const msg = extractApiError(data);
      if (errBox) {
        errBox.textContent = msg;
        errBox.style.display = "block";
      }
      showToast(msg, true);
      return;
    }
    showToast(tjs("added_to_cart"));
    setTimeout(() => { window.location.href = "/cart"; }, 700);
  });
}

// Review creation, editing & deletion
function initReviewForm() {
  const form = document.getElementById("review-form");
  if (!form) return;
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const roomId = form.dataset.roomId;
    const payload = {
      rating: parseInt(document.getElementById("review_rating").value, 10),
      cleanliness_rating: parseInt(document.getElementById("review_cleanliness").value, 10),
      comfort_rating: parseInt(document.getElementById("review_comfort").value, 10),
      service_rating: parseInt(document.getElementById("review_service").value, 10),
      location_rating: parseInt(document.getElementById("review_location").value, 10),
      comment: document.getElementById("review_comment").value,
    };
    const res = await fetch(`/api/reviews/room/${roomId}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(extractApiError(data), true);
      return;
    }
    showToast(tjs("review_published"));
    window.location.reload();
  });
}

function openEditReviewModal(btnEl) {
  document.getElementById("edit_review_id").value = btnEl.dataset.reviewId;
  setStarPickerValue("edit_review_rating", btnEl.dataset.rating);
  document.getElementById("edit_review_cleanliness").value = btnEl.dataset.cleanliness;
  document.getElementById("edit_review_comfort").value = btnEl.dataset.comfort;
  document.getElementById("edit_review_service").value = btnEl.dataset.service;
  document.getElementById("edit_review_location").value = btnEl.dataset.location;
  document.getElementById("edit_review_comment").value = btnEl.dataset.comment;
  document.getElementById("edit-review-modal").style.display = "flex";
}

function initEditReviewForm() {
  const form = document.getElementById("edit-review-form");
  if (!form) return;
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const reviewId = document.getElementById("edit_review_id").value;
    const payload = {
      rating: parseInt(document.getElementById("edit_review_rating").value, 10),
      cleanliness_rating: parseInt(document.getElementById("edit_review_cleanliness").value, 10),
      comfort_rating: parseInt(document.getElementById("edit_review_comfort").value, 10),
      service_rating: parseInt(document.getElementById("edit_review_service").value, 10),
      location_rating: parseInt(document.getElementById("edit_review_location").value, 10),
      comment: document.getElementById("edit_review_comment").value,
    };
    const res = await fetch(`/api/reviews/${reviewId}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(extractApiError(data), true);
      return;
    }
    showToast(tjs("review_updated"));
    window.location.reload();
  });
}

async function deleteReviewItem(reviewId) {
  if (!confirm(tjs("confirm_delete_review"))) return;
  const res = await fetch(`/api/reviews/${reviewId}`, { method: "DELETE" });
  if (res.ok) {
    showToast(tjs("review_deleted"));
    window.location.reload();
  } else {
    showToast(tjs("err_delete_review"), true);
  }
}

// Cart & Promo & Checkout
async function removeCartItem(itemId) {
  const res = await fetch(`/api/cart/items/${itemId}`, { method: "DELETE" });
  if (res.ok) {
    window.location.reload();
  } else {
    showToast(tjs("err_delete_item"), true);
  }
}

async function applyPromoCode() {
  const input = document.getElementById("promo_code_input");
  const subtotalEl = document.getElementById("cart-subtotal-val");
  if (!input || !subtotalEl) return;

  const code = input.value.trim();
  const subtotal = parseFloat(subtotalEl.dataset.subtotal || "0");
  if (!code) return;

  const res = await fetch("/api/promos/validate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code, subtotal }),
  });
  const data = await res.json();
  const msgEl = document.getElementById("promo-message");
  const discRow = document.getElementById("cart-discount-row");
  const discVal = document.getElementById("cart-discount-val");
  const totalVal = document.getElementById("cart-final-total");

  if (msgEl) {
    msgEl.textContent = data.message;
    msgEl.style.color = data.valid ? "var(--success)" : "var(--danger)";
  }
  if (data.valid) {
    if (discRow) discRow.style.display = "flex";
    if (discVal) discVal.textContent = "−" + formatMoney(data.discount_amount);
    if (totalVal) totalVal.textContent = formatMoney(data.final_total);
    document.getElementById("checkout_promo_hidden").value = data.code;
  } else {
    if (discRow) discRow.style.display = "none";
    if (totalVal) totalVal.textContent = formatMoney(subtotal);
    document.getElementById("checkout_promo_hidden").value = "";
  }
}

function initCheckoutForm() {
  const form = document.getElementById("checkout-form");
  if (!form) return;
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("checkout-error");
    if (errBox) errBox.style.display = "none";

    const payload = {
      guest_name: document.getElementById("guest_name").value,
      guest_email: document.getElementById("guest_email").value,
      guest_phone: document.getElementById("guest_phone").value,
      special_requests: document.getElementById("special_requests").value || null,
      promo_code: document.getElementById("checkout_promo_hidden").value || null,
    };

    const res = await fetch("/api/bookings/checkout", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      const msg = extractApiError(data);
      if (errBox) {
        errBox.textContent = msg;
        errBox.style.display = "block";
      }
      showToast(msg, true);
      return;
    }
    showToast(tjs("booking_confirmed", { code: data.booking_code }));
    setTimeout(() => { window.location.href = `/bookings/${data.id}/voucher`; }, 800);
  });
}

async function cancelBooking(bookingId) {
  if (!confirm(tjs("confirm_cancel_booking"))) return;
  const res = await fetch(`/api/bookings/${bookingId}/cancel`, { method: "POST" });
  const data = await res.json();
  if (!res.ok) {
    showToast(extractApiError(data), true);
    return;
  }
  showToast(tjs("booking_cancelled"));
  window.location.reload();
}

// Auth forms
function initAuthForms() {
  const loginForm = document.getElementById("login-form");
  if (loginForm) {
    loginForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = document.getElementById("auth-error");
      errBox.style.display = "none";
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: document.getElementById("email").value,
          password: document.getElementById("password").value,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        errBox.textContent = extractApiError(data);
        errBox.style.display = "block";
        return;
      }
      window.location.href = loginForm.dataset.next || "/";
    });
  }

  const regForm = document.getElementById("register-form");
  if (regForm) {
    regForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = document.getElementById("auth-error");
      errBox.style.display = "none";
      const res = await fetch("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          full_name: document.getElementById("full_name").value,
          email: document.getElementById("email").value,
          phone: document.getElementById("phone").value || null,
          password: document.getElementById("password").value,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        errBox.textContent = extractApiError(data);
        errBox.style.display = "block";
        return;
      }
      window.location.href = "/account";
    });
  }
}

// Helper to collect optional KZ/EN translation fields from admin forms
function collectRoomTranslations(prefix) {
  const result = {};
  for (const lang of ["kz", "en"]) {
    const title = (document.getElementById(`${prefix}_title_${lang}`)?.value || "").trim();
    const bed = (document.getElementById(`${prefix}_bed_${lang}`)?.value || "").trim();
    const view = (document.getElementById(`${prefix}_view_${lang}`)?.value || "").trim();
    const desc = (document.getElementById(`${prefix}_desc_${lang}`)?.value || "").trim();
    const block = {};
    if (title) block.title = title;
    if (bed) block.bed_type = bed;
    if (view) block.view_type = view;
    if (desc) block.description = desc;
    if (Object.keys(block).length > 0) result[lang] = block;
  }
  return result;
}

// Admin Panel actions
async function adminUpdateStatus(bookingId, statusValue) {
  const res = await fetch(`/api/admin/bookings/${bookingId}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status: statusValue }),
  });
  const data = await res.json();
  if (!res.ok) {
    showToast(extractApiError(data), true);
    return;
  }
  showToast(tjs("status_updated", { code: data.booking_code }));
  window.location.reload();
}

async function openEditRoomModal(roomId) {
  const res = await fetch(`/api/rooms/${roomId}`);
  const data = await res.json();
  if (!res.ok) {
    showToast(extractApiError(data), true);
    return;
  }
  document.getElementById("er_id").value = data.id;
  document.getElementById("er_title").value = data.title;
  document.getElementById("er_number").value = data.room_number;
  document.getElementById("er_category").value = data.category_id;
  document.getElementById("er_price").value = data.price_per_night;
  document.getElementById("er_capacity").value = data.capacity;
  document.getElementById("er_area").value = data.area_sqm;
  document.getElementById("er_floor").value = data.floor;
  document.getElementById("er_bed").value = data.bed_type;
  document.getElementById("er_view").value = data.view_type;
  document.getElementById("er_amenities").value = data.amenities;
  document.getElementById("er_desc").value = data.description;
  document.getElementById("er_available").checked = Boolean(data.is_available);
  const gf = document.getElementById("er_gallery_files");
  if (gf) gf.value = "";
  renderAdminGalleryGrid(data);

  const tr = data.translations || {};
  for (const lang of ["kz", "en"]) {
    const block = tr[lang] || {};
    document.getElementById(`er_title_${lang}`).value = block.title || "";
    document.getElementById(`er_bed_${lang}`).value = block.bed_type || "";
    document.getElementById(`er_view_${lang}`).value = block.view_type || "";
    document.getElementById(`er_desc_${lang}`).value = block.description || "";
  }
  document.getElementById("edit-room-modal").style.display = "flex";
}

async function adminDeleteRoom(roomId) {
  if (!confirm(tjs("confirm_delete_room"))) return;
  const res = await fetch(`/api/rooms/${roomId}`, { method: "DELETE" });
  if (res.ok) {
    showToast(tjs("room_deleted"));
    window.location.reload();
  } else {
    showToast(tjs("err_delete_room"), true);
  }
}

async function adminDeleteReview(reviewId) {
  if (!confirm(tjs("confirm_admin_delete_review"))) return;
  const res = await fetch(`/api/reviews/${reviewId}`, { method: "DELETE" });
  if (res.ok) {
    showToast(tjs("review_deleted"));
    window.location.reload();
  } else {
    showToast(tjs("err_delete_review"), true);
  }
}


async function openEditPromoModal(promoId) {
  const res = await fetch(`/api/promos/${promoId}`);
  const data = await res.json();
  if (!res.ok) {
    showToast(extractApiError(data), true);
    return;
  }
  document.getElementById("ep_id").value = data.id;
  document.getElementById("ep_code").value = data.code;
  document.getElementById("ep_percent").value = data.discount_percent;
  document.getElementById("ep_min").value = data.min_order_amount;
  document.getElementById("ep_valid").value = data.valid_until;
  document.getElementById("ep_max").value = data.max_uses;
  document.getElementById("ep_desc").value = data.description || "";
  document.getElementById("ep_active").checked = Boolean(data.is_active);

  const tr = data.translations || {};
  document.getElementById("ep_desc_kz").value = tr.kz?.description || "";
  document.getElementById("ep_desc_en").value = tr.en?.description || "";
  document.getElementById("edit-promo-modal").style.display = "flex";
}

async function adminDeletePromo(promoId) {
  if (!confirm(tjs("confirm_delete_promo"))) return;
  const res = await fetch(`/api/promos/${promoId}`, { method: "DELETE" });
  if (res.ok) {
    showToast(tjs("promo_deleted"));
    window.location.reload();
  } else {
    showToast(tjs("err_delete_promo"), true);
  }
}

async function adminTogglePromo(promoId) {
  const res = await fetch(`/api/promos/${promoId}/toggle`, { method: "POST" });
  if (res.ok) {
    window.location.reload();
  }
}

function initAdminForms() {
  const roomForm = document.getElementById("admin-room-form");
  if (roomForm) {
    roomForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        title: document.getElementById("r_title").value,
        room_number: document.getElementById("r_number").value,
        category_id: parseInt(document.getElementById("r_category").value, 10),
        price_per_night: parseFloat(document.getElementById("r_price").value),
        capacity: parseInt(document.getElementById("r_capacity").value, 10),
        area_sqm: parseFloat(document.getElementById("r_area").value),
        floor: parseInt(document.getElementById("r_floor").value, 10),
        bed_type: document.getElementById("r_bed").value,
        view_type: document.getElementById("r_view").value,
        amenities: document.getElementById("r_amenities").value,
        description: document.getElementById("r_desc").value,
        translations: collectRoomTranslations("r"),
      };
      const res = await fetch("/api/rooms", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        showToast(extractApiError(data), true);
        return;
      }

      const fileInput = document.getElementById("r_image");
      if (fileInput && fileInput.files.length > 0) {
        const fd = new FormData();
        fd.append("file", fileInput.files[0]);
        await fetch(`/api/rooms/${data.id}/upload-image`, { method: "POST", body: fd });
      }
      const galInput = document.getElementById("r_gallery");
      if (galInput && galInput.files.length > 0) {
        const gfd = new FormData();
        for (const f of galInput.files) gfd.append("files", f);
        await fetch(`/api/rooms/${data.id}/gallery`, { method: "POST", body: gfd });
      }
      showToast(tjs("room_created"));
      window.location.reload();
    });
  }

  const editRoomForm = document.getElementById("admin-edit-room-form");
  if (editRoomForm) {
    editRoomForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const roomId = document.getElementById("er_id").value;
      const payload = {
        title: document.getElementById("er_title").value,
        room_number: document.getElementById("er_number").value,
        category_id: parseInt(document.getElementById("er_category").value, 10),
        price_per_night: parseFloat(document.getElementById("er_price").value),
        capacity: parseInt(document.getElementById("er_capacity").value, 10),
        area_sqm: parseFloat(document.getElementById("er_area").value),
        floor: parseInt(document.getElementById("er_floor").value, 10),
        bed_type: document.getElementById("er_bed").value,
        view_type: document.getElementById("er_view").value,
        amenities: document.getElementById("er_amenities").value,
        description: document.getElementById("er_desc").value,
        is_available: document.getElementById("er_available").checked,
        translations: collectRoomTranslations("er"),
      };
      const res = await fetch(`/api/rooms/${roomId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        showToast(extractApiError(data), true);
        return;
      }

      const galInput = document.getElementById("er_gallery_files");
      if (galInput && galInput.files.length > 0) {
        const gfd = new FormData();
        for (const f of galInput.files) gfd.append("files", f);
        const upRes = await fetch(`/api/rooms/${roomId}/gallery`, { method: "POST", body: gfd });
        if (!upRes.ok) {
          const upData = await upRes.json();
          showToast(extractApiError(upData), true);
          return;
        }
      }
      showToast(tjs("room_updated"));
      window.location.reload();
    });
  }

  const catForm = document.getElementById("admin-cat-form");
  if (catForm) {
    catForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const tr = {};
      const kzName = (document.getElementById("c_name_kz")?.value || "").trim();
      const enName = (document.getElementById("c_name_en")?.value || "").trim();
      if (kzName) tr.kz = { name: kzName };
      if (enName) tr.en = { name: enName };

      const res = await fetch("/api/categories", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: document.getElementById("c_name").value,
          slug: document.getElementById("c_slug").value,
          description: document.getElementById("c_desc").value || null,
          translations: tr,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        showToast(extractApiError(data), true);
        return;
      }
      showToast(tjs("category_created"));
      window.location.reload();
    });
  }

  const promoForm = document.getElementById("admin-promo-form");
  if (promoForm) {
    promoForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const tr = {};
      const kzDesc = (document.getElementById("p_desc_kz")?.value || "").trim();
      const enDesc = (document.getElementById("p_desc_en")?.value || "").trim();
      if (kzDesc) tr.kz = { description: kzDesc };
      if (enDesc) tr.en = { description: enDesc };

      const res = await fetch("/api/promos", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          code: document.getElementById("p_code").value,
          description: document.getElementById("p_desc").value || null,
          translations: tr,
          discount_percent: parseFloat(document.getElementById("p_percent").value),
          min_order_amount: parseFloat(document.getElementById("p_min").value || "0"),
          valid_until: document.getElementById("p_valid").value,
          max_uses: parseInt(document.getElementById("p_max").value || "100", 10),
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        showToast(extractApiError(data), true);
        return;
      }
      showToast(tjs("promo_created"));
      window.location.reload();
    });
  }

  const editPromoForm = document.getElementById("admin-edit-promo-form");
  if (editPromoForm) {
    editPromoForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const promoId = document.getElementById("ep_id").value;
      const tr = {};
      const kzDesc = (document.getElementById("ep_desc_kz")?.value || "").trim();
      const enDesc = (document.getElementById("ep_desc_en")?.value || "").trim();
      if (kzDesc) tr.kz = { description: kzDesc };
      if (enDesc) tr.en = { description: enDesc };

      const payload = {
        code: document.getElementById("ep_code").value,
        description: document.getElementById("ep_desc").value || null,
        translations: tr,
        discount_percent: parseFloat(document.getElementById("ep_percent").value),
        min_order_amount: parseFloat(document.getElementById("ep_min").value || "0"),
        valid_until: document.getElementById("ep_valid").value,
        max_uses: parseInt(document.getElementById("ep_max").value || "100", 10),
        is_active: document.getElementById("ep_active").checked,
      };
      const res = await fetch(`/api/promos/${promoId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        showToast(extractApiError(data), true);
        return;
      }
      showToast(tjs("promo_updated"));
      window.location.reload();
    });
  }
}

function initModalClosers() {
  document.querySelectorAll(".modal-backdrop").forEach(backdrop => {
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) backdrop.style.display = "none";
    });
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      document.querySelectorAll(".modal-backdrop").forEach(m => { m.style.display = "none"; });
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initRoomGallery();
  initLangTabs();
  initStarPickers();
  initRatingInfoToggle();
  initRoomCalculator();
  initReviewForm();
  initEditReviewForm();
  initCheckoutForm();
  initAuthForms();
  initAdminForms();
  initModalClosers();
});


// ==========================================
// Room Detail Gallery & Fullscreen Lightbox
// ==========================================
let _roomGalleryImages = [];
let _roomGalleryIndex = 0;

function initRoomGallery() {
  const wrap = document.querySelector(".room-gallery");
  if (!wrap) return;
  try {
    _roomGalleryImages = JSON.parse(wrap.dataset.galleryImages || "[]");
  } catch {
    _roomGalleryImages = [];
  }
  _roomGalleryIndex = 0;

  const lb = document.getElementById("gallery-lightbox");
  if (lb) {
    lb.addEventListener("click", (e) => {
      if (e.target === lb) closeGalleryLightbox();
    });
  }
  document.addEventListener("keydown", (e) => {
    const lbEl = document.getElementById("gallery-lightbox");
    if (!lbEl || lbEl.style.display === "none") return;
    if (e.key === "Escape") closeGalleryLightbox();
    if (e.key === "ArrowLeft") shiftRoomGallery(-1);
    if (e.key === "ArrowRight") shiftRoomGallery(1);
  });
}

function selectRoomGalleryImage(idx) {
  if (!_roomGalleryImages.length) return;
  _roomGalleryIndex = (idx + _roomGalleryImages.length) % _roomGalleryImages.length;
  const src = _roomGalleryImages[_roomGalleryIndex];

  const mainImg = document.getElementById("gallery-main-img");
  if (mainImg) {
    mainImg.style.opacity = "0.35";
    setTimeout(() => {
      mainImg.src = src;
      mainImg.style.opacity = "1";
    }, 90);
  }
  const counter = document.getElementById("gallery-counter");
  if (counter) counter.textContent = `${_roomGalleryIndex + 1} / ${_roomGalleryImages.length}`;

  document.querySelectorAll("#gallery-thumbs .gallery-thumb").forEach((btn, i) => {
    btn.classList.toggle("active", i === _roomGalleryIndex);
  });

  const lbImg = document.getElementById("lightbox-img");
  const lbCap = document.getElementById("lightbox-caption");
  if (lbImg) lbImg.src = src;
  if (lbCap) lbCap.textContent = `${_roomGalleryIndex + 1} / ${_roomGalleryImages.length}`;
}

function shiftRoomGallery(delta) {
  selectRoomGalleryImage(_roomGalleryIndex + delta);
}

function openGalleryLightbox() {
  if (!_roomGalleryImages.length) return;
  const lb = document.getElementById("gallery-lightbox");
  if (!lb) return;
  const lbImg = document.getElementById("lightbox-img");
  const lbCap = document.getElementById("lightbox-caption");
  if (lbImg) lbImg.src = _roomGalleryImages[_roomGalleryIndex];
  if (lbCap) lbCap.textContent = `${_roomGalleryIndex + 1} / ${_roomGalleryImages.length}`;
  lb.style.display = "flex";
}

function closeGalleryLightbox() {
  const lb = document.getElementById("gallery-lightbox");
  if (lb) lb.style.display = "none";
}

// Mini-carousel on Catalog & Home Room Cards
function shiftCardSlide(event, btnEl, delta) {
  event.preventDefault();
  event.stopPropagation();
  const wrap = btnEl.closest(".room-card-img-wrap");
  if (!wrap) return;
  let imgs = [];
  try {
    imgs = JSON.parse(wrap.dataset.cardImages || "[]");
  } catch {
    return;
  }
  if (imgs.length <= 1) return;
  const cur = parseInt(wrap.dataset.cardIndex || "0", 10);
  const next = (cur + delta + imgs.length) % imgs.length;
  wrap.dataset.cardIndex = String(next);
  const imgEl = wrap.querySelector(".card-slide-img");
  if (imgEl) imgEl.src = imgs[next];
  wrap.querySelectorAll(".card-dot").forEach((dot, i) => {
    dot.classList.toggle("active", i === next);
  });
}

// ==========================================
// Admin Photo Gallery Manager
// ==========================================
function renderAdminGalleryGrid(roomData) {
  const grid = document.getElementById("er_gallery_grid");
  if (!grid) return;
  const roomId = roomData.id;
  const mainUrl = roomData.image_url;
  const images = Array.isArray(roomData.all_images) && roomData.all_images.length > 0
    ? roomData.all_images
    : [mainUrl];

  grid.innerHTML = "";
  images.forEach(url => {
    const isMain = url === mainUrl;
    const card = document.createElement("div");
    card.className = "admin-photo-item" + (isMain ? " is-main" : "");

    const thumb = document.createElement("div");
    thumb.className = "admin-photo-thumb";
    const img = document.createElement("img");
    img.src = url;
    img.alt = "";
    thumb.appendChild(img);

    if (isMain) {
      const badge = document.createElement("span");
      badge.className = "admin-photo-badge";
      badge.textContent = tjs("main_photo_badge");
      thumb.appendChild(badge);
    }

    const actions = document.createElement("div");
    actions.className = "admin-photo-actions";

    if (!isMain) {
      const setBtn = document.createElement("button");
      setBtn.type = "button";
      setBtn.className = "btn btn-outline btn-xs";
      setBtn.textContent = tjs("set_main_btn");
      setBtn.onclick = () => adminSetMainPhoto(roomId, url);
      actions.appendChild(setBtn);
    } else {
      const spacer = document.createElement("span");
      spacer.style.fontSize = "11px";
      spacer.style.color = "var(--accent-hover)";
      spacer.style.fontWeight = "600";
      spacer.textContent = "★ " + tjs("main_photo_badge");
      actions.appendChild(spacer);
    }

    if (images.length > 1) {
      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn btn-danger btn-xs";
      delBtn.textContent = "×";
      delBtn.title = tjs("delete_btn");
      delBtn.onclick = () => adminDeleteGalleryPhoto(roomId, url);
      actions.appendChild(delBtn);
    }

    card.appendChild(thumb);
    card.appendChild(actions);
    grid.appendChild(card);
  });
}

async function adminUploadGalleryPhotos() {
  const roomId = document.getElementById("er_id").value;
  const fileInput = document.getElementById("er_gallery_files");
  if (!fileInput || fileInput.files.length === 0) {
    showToast(tjs("select_files_first"), true);
    return;
  }
  const fd = new FormData();
  for (const f of fileInput.files) fd.append("files", f);

  const res = await fetch(`/api/rooms/${roomId}/gallery`, { method: "POST", body: fd });
  const data = await res.json();
  if (!res.ok) {
    showToast(extractApiError(data), true);
    return;
  }
  fileInput.value = "";
  renderAdminGalleryGrid(data);
  showToast(tjs("gallery_uploaded"));
}

async function adminSetMainPhoto(roomId, imageUrl) {
  const res = await fetch(`/api/rooms/${roomId}/gallery/set-main`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ image_url: imageUrl }),
  });
  const data = await res.json();
  if (!res.ok) {
    showToast(extractApiError(data), true);
    return;
  }
  renderAdminGalleryGrid(data);
  showToast(tjs("main_photo_updated"));
}

async function adminDeleteGalleryPhoto(roomId, imageUrl) {
  if (!confirm(tjs("confirm_delete_photo"))) return;
  const res = await fetch(`/api/rooms/${roomId}/gallery`, {
    method: "DELETE",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ image_url: imageUrl }),
  });
  const data = await res.json();
  if (!res.ok) {
    showToast(extractApiError(data), true);
    return;
  }
  renderAdminGalleryGrid(data);
  showToast(tjs("photo_deleted"));
}
