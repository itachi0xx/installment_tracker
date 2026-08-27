document.addEventListener('DOMContentLoaded', () => {
  const root = document.documentElement;
  const toggleButton = document.getElementById('theme-toggle');
  const searchInput = document.getElementById('customer-search');
  const suggestionsList = document.getElementById('search-suggestions');

  const applyTheme = (theme) => {
    root.setAttribute('data-theme', theme);
    localStorage.setItem('theme', theme);
    if (toggleButton) {
      toggleButton.textContent = theme === 'dark' ? '☀️' : '🌙';
    }
  };

  const savedTheme = localStorage.getItem('theme') || 'light';
  applyTheme(savedTheme);

  if (toggleButton) {
    toggleButton.addEventListener('click', () => {
      const currentTheme = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      applyTheme(currentTheme);
    });
  }

  const renderSuggestions = (items) => {
    if (!suggestionsList) return;

    suggestionsList.innerHTML = '';

    if (!items.length) {
      suggestionsList.classList.remove('visible');
      return;
    }

    items.forEach((item) => {
      const li = document.createElement('li');
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = item.name;
      button.addEventListener('click', () => {
        if (searchInput) {
          searchInput.value = item.name;
        }
        suggestionsList.classList.remove('visible');
        const form = document.getElementById('customer-search-form');
        if (form) form.submit();
      });
      li.appendChild(button);
      suggestionsList.appendChild(li);
    });

    suggestionsList.classList.add('visible');
  };

  if (searchInput && suggestionsList) {
    searchInput.addEventListener('input', async () => {
      const value = searchInput.value.trim();
      if (!value) {
        suggestionsList.innerHTML = '';
        suggestionsList.classList.remove('visible');
        return;
      }

      try {
        const response = await fetch(`/customers/search?q=${encodeURIComponent(value)}`);
        const data = await response.json();
        renderSuggestions(data.results || []);
      } catch (error) {
        suggestionsList.innerHTML = '';
        suggestionsList.classList.remove('visible');
      }
    });

    document.addEventListener('click', (event) => {
      if (!suggestionsList.contains(event.target) && event.target !== searchInput) {
        suggestionsList.classList.remove('visible');
      }
    });
  }

  // Auto-calculate installment value when device price, down payment, or installment count changes
  const devicePriceInput = document.getElementById('device_price');
  const downPaymentInput = document.getElementById('down_payment');
  const installmentCountInput = document.getElementById('installment_count');
  const installmentValueInput = document.getElementById('installment_value');

  const computeInstallmentValue = () => {
    if (!devicePriceInput || !downPaymentInput || !installmentCountInput || !installmentValueInput) return;
    const price = parseFloat(devicePriceInput.value) || 0;
    const down = parseFloat(downPaymentInput.value) || 0;
    const count = parseInt(installmentCountInput.value) || 0;
    if (count <= 0) {
      installmentValueInput.value = '';
      return;
    }
    const remaining = Math.max(price - down, 0);
    const value = remaining / count;
    installmentValueInput.value = Number.isFinite(value) ? value.toFixed(2) : '';
  };

  [devicePriceInput, downPaymentInput, installmentCountInput].forEach((el) => {
    if (!el) return;
    el.addEventListener('input', computeInstallmentValue);
  });

});
