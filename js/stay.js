// Update these listing details after management confirms them.
const lodge = {
  address: 'New Mayadi Area, Off Ukwimi Road, Petauke, Zambia',
  phone: '+260 76 3556222'
};

function showContact() {
  const digits = lodge.phone.replace(/\D/g, '');
  document.querySelectorAll('[data-phone]').forEach(link => {
    link.href = 'tel:+' + digits;
    link.textContent = lodge.phone;
  });
  const address = document.querySelector('[data-address]');
  if (address) {
    address.textContent = lodge.address;
    document.querySelector('[data-map]').href =
      'https://www.google.com/maps/dir/?api=1&destination=' + encodeURIComponent(lodge.address);
    document.querySelector('[data-chat]').href = 'https://wa.me/' + digits;
  }
}

const stayParams = new URLSearchParams();
const today = new Intl.DateTimeFormat('sv-SE', {timeZone:'Africa/Lusaka'}).format(new Date());
const stayForm = document.querySelector('.stay, #bookingForm');
if (stayForm) {
  const start = stayForm.querySelector('[name=checkIn], #checkIn');
  const end = stayForm.querySelector('[name=checkOut], #checkOut');
  const count = stayForm.querySelector('[name=guests], #guests');
  const query = new URLSearchParams(location.search);
  start.min = today;
  start.value = query.get('checkIn') || '';
  if (!start.validity.valid) start.value = '';
  end.value = query.get('checkOut') || '';
  function setMinimum() {
    end.min = new Date(Date.parse(start.value || today) + 86400000).toISOString().slice(0,10);
    if (end.value < end.min) end.value = '';
  }
  setMinimum();
  start.addEventListener('change', setMinimum);
  if (/^([1-9]|10)$/.test(query.get('guests'))) {
    count.value = query.get('guests');
    stayParams.set('guests', count.value);
  }
  if (start.value && end.value) {
    stayParams.set('checkIn', start.value);
    stayParams.set('checkOut', end.value);
    const summary = document.querySelector('#staySummary');
    const nights = (end.valueAsNumber - start.valueAsNumber) / 86400000;
    if (summary) summary.textContent = nights + ' night(s) · ' + count.value +
      ' guest(s) · Showing rooms by capacity. Reception must confirm these dates.';
  }
}
showContact();

const dates = document.querySelector('#dates');
if (dates) {
  document.querySelector('.availability').addEventListener('click', () => dates.showModal());
  dates.querySelector('.dismiss').addEventListener('click', () => dates.close());
}
