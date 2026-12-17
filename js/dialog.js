const dialog = document.querySelector('#dates');
document.querySelector('.availability').onclick = () => dialog.showModal();
dialog.querySelector('.dismiss').onclick = () => dialog.close();
const arrival = dialog.querySelector('[name=start]');
const departure = dialog.querySelector('[name=end]');
arrival.min = new Intl.DateTimeFormat('sv-SE',{timeZone:'Africa/Lusaka'}).format(new Date());
arrival.onchange = () => {
  if (arrival.value) departure.min = new Date(arrival.valueAsNumber + 86400000).toISOString().slice(0,10);
};
