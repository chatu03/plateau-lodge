const form = document.querySelector('#accountForm');
const switchMode = document.querySelector('#switchMode');
let signingUp = false;

switchMode.addEventListener('click', () => {
  signingUp = !signingUp;
  const action = signingUp ? 'Sign up' : 'Log in';
  form.querySelector('h1').textContent = action;
  form.querySelector('fieldset button').textContent = action;
  form.querySelector('[type=password]').autocomplete = signingUp ? 'new-password' : 'current-password';
  form.querySelector('#prompt').textContent = signingUp ? 'Already registered?' : 'New here?';
  switchMode.textContent = signingUp ? 'Log in' : 'Sign up';
});
