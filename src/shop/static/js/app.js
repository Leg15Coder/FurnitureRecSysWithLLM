const toast = document.getElementById("toast");
let toastTimer = null;

function showToast(message) {
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 2600);
}

async function api(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    ...options,
  });
  if (!res.ok) {
    let detail = "Произошла ошибка";
    try {
      const data = await res.json();
      detail = data.detail || data.message || detail;
    } catch (e) {}
    throw new Error(detail);
  }
  return res.json();
}

async function refreshCartBadge() {
  try {
    const data = await api("/api/cart");
    const badge = document.querySelector(".cart-badge");
    if (badge) badge.textContent = data.total_quantity || 0;
  } catch (e) {}
}

document.addEventListener("click", async (e) => {
  const addBtn = e.target.closest("[data-add]");
  if (addBtn) {
    if (addBtn.disabled) return;
    const itemId = addBtn.dataset.add;
    const qty = addBtn.dataset.qty || 1;
    try {
      await api("/api/cart/items", { method: "POST", body: JSON.stringify({ item_id: itemId, quantity: +qty }) });
      showToast("Товар добавлен в корзину");
      await refreshCartBadge();
    } catch (err) {
      showToast(err.message);
    }
  }
});

document.addEventListener("click", async (e) => {
  const removeBtn = e.target.closest("[data-remove]");
  if (removeBtn) {
    e.preventDefault();
    const itemId = removeBtn.dataset.remove;
    try {
      await api("/api/cart/items/" + itemId, { method: "DELETE" });
      const line = document.querySelector(`[data-cart-line="${itemId}"]`);
      if (line) line.remove();
      location.reload();
    } catch (err) {
      showToast(err.message);
    }
  }
});

document.addEventListener("click", async (e) => {
  const qtyBtn = e.target.closest("[data-qty]");
  if (qtyBtn) {
    const itemId = qtyBtn.dataset.qty;
    const input = document.querySelector(`[data-qty-input="${itemId}"]`);
    if (!input) return;
    let qty = parseInt(input.value || "1", 10);
    qty = qtyBtn.dataset.dir === "up" ? qty + 1 : qty - 1;
    qty = Math.max(0, qty);
    input.value = qty;
    try {
      await api("/api/cart/items/" + itemId, {
        method: "PATCH",
        body: JSON.stringify({ quantity: qty }),
      });
      if (qty === 0) {
        const line = document.querySelector(`[data-cart-line="${itemId}"]`);
        if (line) line.remove();
      }
      location.reload();
    } catch (err) {
      showToast(err.message);
    }
  }
});

// Автосабмит фильтров каталога
document.addEventListener("DOMContentLoaded", () => {
  const filterForm = document.getElementById("filter-form");
  if (filterForm) {
    const autoSubmit = () => filterForm.submit();
    filterForm.querySelectorAll("input, select").forEach((el) => {
      el.addEventListener("change", autoSubmit);
    });
    const clearBtn = document.getElementById("filter-clear");
    if (clearBtn) {
      clearBtn.addEventListener("click", (e) => {
        e.preventDefault();
        window.location.href = "/catalog";
      });
    }
  }
});

// Лёгкий слайдер промо на главной
document.addEventListener("DOMContentLoaded", () => {
  const slides = document.querySelectorAll(".hero");
  if (slides.length > 1) {
    let index = 0;
    const show = (i) => {
      slides.forEach((s, idx) => {
        s.style.display = idx === i ? "flex" : "none";
      });
    };
    slides.forEach((s, idx) => { if (idx !== 0) s.style.display = "none"; });
    setInterval(() => {
      index = (index + 1) % slides.length;
      show(index);
    }, 6000);
  }
});
