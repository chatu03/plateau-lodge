/* =====================================================================
   PETAUKE PLATEAU — Shared behaviour (every page)
   Mobile nav toggle, broken-image fallback, footer year, footer loader.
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

  /* ===== Footer year (for inline footers) ===== */
  document.querySelectorAll('.js-year').forEach(el => {
    el.textContent = new Date().getFullYear();
  });

  /* ===== Load external footer.html ===== */
  fetch('footer.html')
    .then(response => {
      if (!response.ok) throw new Error('Footer not found');
      return response.text();
    })
    .then(html => {
      document.body.insertAdjacentHTML('beforeend', html);
      showContact();
      // Update year in the dynamically loaded footer
      document.querySelectorAll('.js-year').forEach(el => {
        el.textContent = new Date().getFullYear();
      });
    })
    .catch(error => {
      console.warn('Footer failed to load:', error);
      // Fallback: show minimal footer
      document.body.insertAdjacentHTML('beforeend', `
        <footer class="footer">
          <div class="container">
            <p class="footer-copy">&copy; ${new Date().getFullYear()} Petauke Plateau Guesthouse. All rights reserved.</p>
          </div>
        </footer>
      `);
    });

});