// Only reload safe GET pages. An edit or open dialog always takes priority.
const version = document.currentScript.dataset.version;
const notice = document.querySelector('#syncNotice');
let editing = false;
let checking = false;
document.addEventListener('input', () => { editing = true; });
async function refreshIfChanged() {
  if (checking || document.hidden) return;
  checking = true;
  try {
    const response = await fetch('/api/revision/', {cache: 'no-store'});
    if (!response.ok) throw new Error();
    const data = await response.json();
    if (data.revision !== version) {
      if (!editing && !document.querySelector('dialog[open],details[open],form:focus-within')) {
        location.reload();
        return;
      }
      notice.textContent = 'Records changed. Refresh before submitting to review updates.';
      notice.hidden = false;
    } else {
      notice.hidden = true;
    }
  } catch {
    notice.textContent = 'Updates paused. Retrying automatically.';
    notice.hidden = false;
  } finally {
    checking = false;
  }
}
window.addEventListener('focus', refreshIfChanged);
document.addEventListener('visibilitychange', refreshIfChanged);
setInterval(refreshIfChanged, 15000);
