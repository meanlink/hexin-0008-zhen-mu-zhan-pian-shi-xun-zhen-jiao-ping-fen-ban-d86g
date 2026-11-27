import {flash} from './ui.js';

export function action(form, run) {
  if (!form) return;
  form.onsubmit = async event => {
    event.preventDefault();
    const button = form.querySelector('button[type=submit]');
    button.disabled = true;
    flash(form, '正在记录…');
    try {
      const body = Object.fromEntries(new FormData(form));
      for (const input of form.querySelectorAll('input[type=number]')) body[input.name] = Number(input.value);
      await run(body);
    } catch (error) { flash(form, error.message, 'error'); }
    finally { button.disabled = false; }
  };
}
