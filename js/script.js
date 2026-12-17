/* =====================================================================
   PETAUKE PLATEAU — Shared behaviour (every page)
   Mobile nav toggle, broken-image fallback.
   ===================================================================== */

document.addEventListener('DOMContentLoaded', () => {

  /* ===== Mobile nav toggle ===== */
  const toggle = document.querySelector('.nav-toggle');
  const links = document.querySelector('.nav-links');
  if (toggle && links) {
    function closeMenu() {
      links.classList.remove("open");
      toggle.setAttribute("aria-expanded", "false");
    }
    links.addEventListener("click", closeMenu);
    document.addEventListener("keydown", e => {
      if (e.key === "Escape" && links.classList.contains("open")) {
        closeMenu();
        toggle.focus();
      }
    });
    toggle.addEventListener('click', () => {
      links.classList.toggle('open');
      const expanded = links.classList.contains('open');
      toggle.setAttribute('aria-expanded', expanded);
    });
  }

  /* ===== Image placeholder fallback ===== */
  document.querySelectorAll('.img-box img').forEach(img => {
    img.addEventListener('error', () => { img.style.display = 'none'; }, { once: true });
  });

});
