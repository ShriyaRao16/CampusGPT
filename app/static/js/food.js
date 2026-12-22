(function () {
  // On a phone, tapping a number opens the dialer. On a computer there is no dialer, so we copy it.
  const isTouchDevice = window.matchMedia("(hover: none) and (pointer: coarse)").matches;

  function toast(message) {
    const el = document.createElement("div");
    el.className = "fd-toast";
    el.textContent = message;
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 2200);
  }

  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (err) {
      // Fallback for browsers that block the clipboard API
      const area = document.createElement("textarea");
      area.value = text;
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      let ok = false;
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      area.remove();
      return ok;
    }
  }

  async function copyAndTell(phone) {
    const ok = await copyText(phone);
    toast(ok ? `Number copied: ${phone}` : "Could not copy. Please copy the number manually.");
  }

  document.querySelectorAll(".fd-phone-num").forEach((link) => {
    link.addEventListener("click", (e) => {
      if (isTouchDevice) return;            // phones follow the tel: link and start a call
      e.preventDefault();
      copyAndTell(link.dataset.phone);
    });
  });

  document.querySelectorAll(".fd-copy").forEach((btn) => {
    btn.addEventListener("click", () => copyAndTell(btn.dataset.phone));
  });

  // Live search inside one stall's menu
  const filter = document.getElementById("menuFilter");
  if (filter) {
    const rows = document.querySelectorAll(".fd-menu-row");
    const sections = document.querySelectorAll(".fd-menu-section");
    const none = document.getElementById("menuNone");

    function applyFilter() {
      const words = filter.value.toLowerCase().split(/\s+/).filter(Boolean);
      let visible = 0;
      rows.forEach((row) => {
        const match = words.every((w) => row.dataset.name.includes(w));
        row.hidden = !match;
        if (match) visible += 1;
      });
      sections.forEach((sec) => { sec.hidden = !sec.querySelector(".fd-menu-row:not([hidden])"); });
      if (none) none.hidden = visible !== 0;
    }
    filter.addEventListener("input", applyFilter);
    applyFilter();                           // also applies a search carried over from the stall list
  }
})();