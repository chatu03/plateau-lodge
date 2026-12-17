/* =====================================================================
   PETAUKE PLATEAU — confirmation.html behaviour
   Reads the most recent booking from localStorage and renders it.
   If no booking is found (e.g. direct visit), shows an empty state.
   ===================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  const content = document.getElementById('confirmationContent');
  const emptyState = document.getElementById('emptyState');
  if (!content) return;

  const raw = localStorage.getItem('petaukePlateauBooking');
  const booking = raw ? JSON.parse(raw) : null;

  if (!booking){
    content.style.display = 'none';
    if (emptyState) emptyState.style.display = 'block';
    return;
  }

  function formatDate(dateStr){
    const d = new Date(dateStr + 'T00:00:00');
    return d.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' });
  }

  document.getElementById('confGuestName').textContent = booking.fullName;
  document.getElementById('confRoomName').textContent = booking.roomName;
  document.getElementById('confCheckIn').textContent = formatDate(booking.checkIn);
  document.getElementById('confCheckOut').textContent = formatDate(booking.checkOut);
  document.getElementById('confNights').textContent = `${booking.nights} night${booking.nights === 1 ? '' : 's'}`;
  document.getElementById('confGuests').textContent = `${booking.guests} guest${booking.guests === 1 ? '' : 's'}`;
  document.getElementById('confEmail').textContent = booking.email;
  document.getElementById('confTotal').textContent = `ZMK ${booking.total.toLocaleString()}`;

  const requestsRow = document.getElementById('confRequestsRow');
  if (booking.specialRequests){
    document.getElementById('confRequests').textContent = booking.specialRequests;
  } else {
    requestsRow.style.display = 'none';
  }
});