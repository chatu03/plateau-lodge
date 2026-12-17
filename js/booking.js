/* =====================================================================
   PETAUKE PLATEAU — booking.html behaviour
   ===================================================================== */

/* ===== Helper: Get room by ID ===== */
function getRoomById(id) {
  if (typeof rooms === 'undefined') {
    console.error('ROOMS data not loaded!');
    return null;
  }
  return rooms.find(room => room.id === Number(id));
}

document.addEventListener('DOMContentLoaded', () => {
  const form = document.getElementById('bookingForm');
  if (!form) {
    console.error('Booking form not found!');
    return;
  }

  // Check if ROOMS data exists
  if (typeof rooms === 'undefined') {
    console.error('ROOMS data not loaded! Check rooms-data.js');
    const select = document.getElementById('roomSelect');
    if (select) {
      select.innerHTML = '<option value="">⚠️ Error loading rooms</option>';
    }
    return;
  }

  const roomSelect = document.getElementById('roomSelect');
  const checkIn = document.getElementById('checkIn');
  const checkOut = document.getElementById('checkOut');
  const guests = document.getElementById('guests');
  const fullName = document.getElementById('fullName');
  const email = document.getElementById('email');
  const requests = document.getElementById('requests');
  const toast = document.getElementById('toast');
  const toastMsg = document.getElementById('toastMsg');

  const summaryRoomImg = document.getElementById('summaryRoomImg');
  const summaryRoomName = document.getElementById('summaryRoomName');
  const summaryRoomPrice = document.getElementById('summaryRoomPrice');
  const summaryDates = document.getElementById('summaryDates');
  const summaryNights = document.getElementById('summaryNights');
  const summaryGuests = document.getElementById('summaryGuests');
  const summaryTotal = document.getElementById('summaryTotal');

  /* --- Populate room dropdown --- */
  if (roomSelect) {
    roomSelect.innerHTML = rooms.map(r =>
      `<option value="${r.id}">${r.name} — ZMK${r.price}/night</option>`
    ).join('');
    console.log('Rooms loaded:', rooms.length);
  }

  /* --- Pre-select room from ?room=<id> query param --- */
  const params = new URLSearchParams(window.location.search);
  const preselectId = params.get('room');
  if (preselectId && getRoomById(preselectId)) {
    roomSelect.value = preselectId;
    console.log('Pre-selected room:', preselectId);
  }

  /* --- Prevent picking a check-out date before check-in --- */
  
  checkIn.addEventListener('change', () => {
    if (checkOut.value && checkOut.value <= checkIn.value) {
      checkOut.value = '';
    }
    updateSummary();
  });

  /* --- Live summary sidebar --- */
  function nightsBetween(inDate, outDate) {
    if (!inDate || !outDate) return 0;
    const ms = new Date(outDate) - new Date(inDate);
    return ms > 0 ? Math.round(ms / (1000 * 60 * 60 * 24)) : 0;
  }

  function updateSummary() {
    const room = getRoomById(roomSelect.value) || rooms[0];
    if (!room) return;

    const nights = nightsBetween(checkIn.value, checkOut.value);

    if (summaryRoomImg) {
      summaryRoomImg.src = room.image;
      summaryRoomImg.alt = room.name;
    }
    if (summaryRoomName) summaryRoomName.textContent = room.name;
    if (summaryRoomPrice) summaryRoomPrice.textContent = `ZMK${room.price} / night`;

    if (summaryDates) {
      summaryDates.textContent = (checkIn.value && checkOut.value)
        ? `${formatDate(checkIn.value)} → ${formatDate(checkOut.value)}`
        : 'Select your dates';
    }

    if (summaryNights) summaryNights.textContent = nights > 0 ? nights : '—';
    if (summaryGuests) summaryGuests.textContent = guests.value || '—';

    const total = nights > 0 ? nights * room.price : 0;
    if (summaryTotal) summaryTotal.textContent = total > 0 ? `ZMK${total.toLocaleString()}` : 'ZMK0';
  }

  function formatDate(dateStr) {
    if (!dateStr) return '';
    const d = new Date(dateStr + 'T00:00:00');
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
  }

  [roomSelect, checkOut, guests].forEach(el => {
    if (el) el.addEventListener('change', updateSummary);
  });
  updateSummary();

  /* --- Validation helpers --- */
  function setError(inputEl, message) {
    const errorEl = document.getElementById(inputEl.id + 'Error');
    inputEl.classList.add('invalid');
    if (errorEl) {
      errorEl.textContent = message;
      errorEl.classList.add('show');
    }
  }

  function clearError(inputEl) {
    const errorEl = document.getElementById(inputEl.id + 'Error');
    inputEl.classList.remove('invalid');
    if (errorEl) {
      errorEl.classList.remove('show');
    }
  }

  function isValidEmail(value) {
    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
  }

  function showToast(message) {
    if (toastMsg) toastMsg.textContent = message;
    if (toast) {
      toast.classList.add('show');
      setTimeout(() => toast.classList.remove('show'), 3200);
    }
  }

  /* --- Submit handler --- */
  form.addEventListener('submit', (e) => {
    e.preventDefault();

    let valid = true;
    const requiredFields = [roomSelect, checkIn, checkOut, guests, fullName, email];

    requiredFields.forEach(clearError);

    if (!roomSelect.value) {
      setError(roomSelect, 'Please select a room.');
      valid = false;
    }
    if (!checkIn.value || checkIn.value < today) {
      setError(checkIn, 'Choose today or a future date.');
      valid = false;
    }
    if (!checkOut.value) {
      setError(checkOut, 'Check-out date is required.');
      valid = false;
    }
    if (checkIn.value && checkOut.value && checkOut.value <= checkIn.value) {
      setError(checkOut, 'Check-out must be after check-in.');
      valid = false;
    }
    if (!guests.value || Number(guests.value) < 1) {
      setError(guests, 'Enter at least 1 guest.');
      valid = false;
    }

    const room = getRoomById(roomSelect.value);
    if (room && guests.value && Number(guests.value) > room.capacity) {
      setError(guests, `This room sleeps up to ${room.capacity} guests.`);
      valid = false;
    }

    if (!fullName.value.trim()) {
      setError(fullName, 'Please enter your full name.');
      valid = false;
    }
    if (!email.value.trim()) {
      setError(email, 'Please enter your email address.');
      valid = false;
    } else if (!isValidEmail(email.value.trim())) {
      setError(email, 'Please enter a valid email address.');
      valid = false;
    }

    if (!valid) {
      showToast('Please fix the highlighted fields.');
      return;
    }

    /* --- Save booking to localStorage --- */
    const nights = nightsBetween(checkIn.value, checkOut.value);
    const booking = {
      roomId: room.id,
      roomName: room.name,
      pricePerNight: room.price,
      checkIn: checkIn.value,
      checkOut: checkOut.value,
      nights: nights,
      total: nights * room.price,
      guests: Number(guests.value),
      fullName: fullName.value.trim(),
      email: email.value.trim(),
      specialRequests: requests.value.trim(),
      bookedAt: new Date().toISOString()
    };

    localStorage.setItem('petaukePlateauBooking', JSON.stringify(booking));

    /* ============================================================
       SEND EMAIL VIA FORMSPREE
       YOUR FORM ID: xaqronle
       ============================================================ */
    const FORMSPREE_ID = 'xaqronle'; // ✅ Fixed: just the ID, not the full URL

    const submit = form.querySelector('[type=submit]');
    submit.disabled = true;
    fetch(`https://formspree.io/f/${FORMSPREE_ID}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        _subject: `📅 New Booking: ${booking.roomName} - ${booking.fullName}`,
        'Room': booking.roomName,
        'Check-in': booking.checkIn,
        'Check-out': booking.checkOut,
        'Nights': booking.nights,
        'Guests': booking.guests,
        'Guest Name': booking.fullName,
        'Email': booking.email,
        'Special Requests': booking.specialRequests || 'None',
        'Total': `ZMK${booking.total}`,
        'Booked At': booking.bookedAt
      }),
    })
    .then(response => {
      if (!response.ok) throw new Error('Request failed');
      window.location.href = 'confirmation.html';
    })
    .catch(() => {
      submit.disabled = false;
      let error = form.querySelector('[role=alert]');
      if (!error) {
        error = document.createElement('p');
        error.role = 'alert';
        submit.after(error);
      }
      error.textContent = 'Delivery could not be verified. Please contact reception or try again.';
    });
  });

  /* Clear individual field errors as the guest corrects them */
  [roomSelect, checkIn, checkOut, guests, fullName, email].forEach(el => {
    if (el) {
      el.addEventListener('input', () => clearError(el));
      el.addEventListener('change', () => clearError(el));
    }
  });
});