(() => {
  const setStatus = (form, message, isError = false) => {
    const el = form.querySelector('[data-status]');
    if (!el) return;
    el.textContent = message;
    el.classList.toggle('is-error', isError);
    el.classList.toggle('is-success', !isError && Boolean(message));
  };

  const postJson = async (url, payload) => {
    const response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || !data.ok) {
      throw new Error(data.error || 'Не вдалося виконати запит');
    }
    return data;
  };

  document.querySelectorAll('[data-order-form]').forEach((form) => {
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const button = form.querySelector('button[type="submit"]');
      const payload = Object.fromEntries(new FormData(form).entries());
      if (button) button.disabled = true;
      setStatus(form, 'Надсилаємо замовлення…');
      try {
        await postJson(form.action, payload);
        form.reset();
        setStatus(form, "Замовлення прийнято! Ми зв'яжемося з вами найближчим часом.");
      } catch (error) {
        setStatus(form, error.message || 'Помилка замовлення', true);
      } finally {
        if (button) button.disabled = false;
      }
    });
  });

  document.querySelectorAll('[data-message-form]').forEach((form) => {
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const button = form.querySelector('button[type="submit"]');
      const payload = Object.fromEntries(new FormData(form).entries());
      if (button) button.disabled = true;
      setStatus(form, 'Додаємо повідомлення…');
      try {
        const data = await postJson(form.action, payload);
        const message = data.message || {};
        const list = document.querySelector('[data-messages]');
        if (list) {
          const empty = list.querySelector('[data-messages-empty]');
          if (empty) empty.remove();
          const item = document.createElement('div');
          item.className = 'message-item';
          const meta = document.createElement('div');
          meta.className = 'message-meta';
          const author = document.createElement('strong');
          author.textContent = message.userId || payload.userId || 'guest';
          const date = document.createElement('span');
          date.textContent = message.createdAt || '';
          meta.append(author, date);
          const text = document.createElement('p');
          text.textContent = message.content || payload.content || '';
          item.append(meta, text);
          list.append(item);
        }
        form.reset();
        setStatus(form, 'Повідомлення додано.');
      } catch (error) {
        setStatus(form, error.message || 'Помилка', true);
      } finally {
        if (button) button.disabled = false;
      }
    });
  });
})();
