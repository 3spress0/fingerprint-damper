(() => {
  'use strict';

  const button = document.getElementById('gpu-profile-copy');
  const field = document.getElementById('gpu-profile-config');
  const status = document.getElementById('gpu-profile-status');
  if (!button || !field || !status) return;

  button.addEventListener('click', async () => {
    if (button.disabled) return;
    button.disabled = true;
    status.textContent = '';
    try {
      if (!navigator.clipboard || typeof navigator.clipboard.writeText !== 'function') {
        throw new Error('Clipboard unavailable');
      }
      await navigator.clipboard.writeText(field.value);
      status.textContent = 'Settings copied. No browser settings were changed.';
    } catch {
      field.focus();
      field.select();
      status.textContent = 'Automatic copy unavailable. Copy the selected text manually.';
    } finally {
      button.disabled = false;
    }
  });
  button.hidden = false;
})();
