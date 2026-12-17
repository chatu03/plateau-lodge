/* =====================================================================
   ROOMS — Render room cards from rooms-data.js
   Supports filtering the grid by name, size or guest capacity via the
   navbar search box (?q= param on load, live input while on this page).
   ===================================================================== */

document.addEventListener('DOMContentLoaded', function() {
  const grid = document.getElementById('roomGrid');
  const searchForm = document.getElementById('roomSearchForm');
  const searchInput = document.getElementById('roomSearchInput');

  // Check if rooms data exists
  if (typeof rooms === 'undefined') {
    grid.innerHTML = `<p style="text-align:center;color:var(--text-muted);">⚠️ Room data not found. Please check rooms-data.js</p>`;
    return;
  }

  function matchesQuery(room, rawQuery) {
    const q = rawQuery.trim().toLowerCase();
    if (!q) return true;

    if (/^\d+$/.test(q)) {
      const num = parseInt(q, 10);
      // Single-digit numbers ("4") read as a guest count — rooms that
      // fit at least that many people. Multi-digit numbers ("120") read
      // as an m² room size, since capacities here never reach two digits.
      if (q.length === 1) return room.capacity >= num;
      return room.size.toLowerCase().includes(q) || room.capacity >= num;
    }

    const haystack = `${room.name} ${room.size} ${room.capacity} guests ${room.amenities.join(" ")}`.toLowerCase();
    return haystack.includes(q);
  }

  function renderRooms(query) {
    const nights = (Date.parse(stayParams.get('checkOut')) - Date.parse(stayParams.get('checkIn'))) / 86400000;
    const matches = rooms.filter(room => room.capacity >= Number(stayParams.get("guests")) && matchesQuery(room, query || ''));

    if (matches.length === 0) {
      grid.innerHTML = `<p style="text-align:center;color:var(--text-muted);grid-column:1/-1;">No rooms match your search. Try a different name, size or guest count.</p>`;
      return;
    }

    grid.innerHTML = matches.map(room => `
  <div class="room-card">
  <div class="img-box" style="position:relative;height:240px;background:#f0f0f0;overflow:hidden;">
    <img loading="lazy" src="${room.image}" alt="Illustration of ${room.name}" style="width:100%;height:100%;object-fit:cover;display:block;position:absolute;top:0;left:0;">
    <div class="room-price-tag">
      ZMK${room.price} <span>/ night</span>
    </div>
  </div>
  <div class="room-body">
    <h3 class="room-name">${room.name}</h3>
    <div class="room-meta">
      <span><i class="fa-solid fa-user"></i> ${room.capacity} guests</span>
      <span><i class="fa-solid fa-expand"></i> ${room.size}</span>
    </div>
    ${nights ? `<p>Estimated stay total · ZMK ${(room.price * nights).toLocaleString()}</p>` : ''}
    <p class="room-desc">${room.description}</p>
    <div class="amenity-tags">
      ${room.amenities.map(a => `<span class="amenity-tag">${a}</span>`).join('')}
    </div>
    <div class="room-footer">
      <a href="booking.html?room=${room.id}&${stayParams}" class="btn btn-primary btn-block">Book This Room</a>
    </div>
  </div>
  </div>
`).join('');

    // Handle broken images
    document.querySelectorAll('.img-box img').forEach(img => {
      img.addEventListener('error', function() {
        this.style.display = 'none';
      });
    });
  }

  // Pick up a search term carried over from another page (?q=...)
  const initialQuery = new URLSearchParams(window.location.search).get('q') || '';
  if (searchInput) searchInput.value = initialQuery;
  renderRooms(initialQuery);

  if (searchInput) {
    document.querySelector('.stay').addEventListener('input', () => {
      grid.replaceChildren();
      document.querySelector('#staySummary').textContent = 'Select Check Availability to update results.';
      searchInput.disabled = true;
    });
  }

  // Live-filter as the user types, no page reload needed
  if (searchInput) {
    searchInput.addEventListener('input', () => renderRooms(searchInput.value));
  }
  if (searchForm) {
    searchForm.addEventListener('submit', e => {
      e.preventDefault();
      renderRooms(searchInput.value);
    });
  }
});