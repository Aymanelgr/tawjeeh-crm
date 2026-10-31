(() => {
  const setup = () => {
    if (document.body?.dataset?.pageId !== 'login-login') return;
    const form = document.querySelector('#kc-form-login') || document.querySelector('form');
    if (!form || document.querySelector('.tawjeeh-password-help')) return;

    const locale = document.documentElement.lang || 'en';
    const helper = document.createElement('div');
    helper.className = 'tawjeeh-password-help';
    const link = document.createElement('a');
    link.href = window.location.origin + '/password-help';
    link.textContent = locale.startsWith('fr') ? 'Mot de passe oublié ?' : 'Forgot password?';
    helper.appendChild(link);
    form.appendChild(helper);
  };
  document.readyState === 'loading'
    ? document.addEventListener('DOMContentLoaded', setup)
    : setup();
})();
