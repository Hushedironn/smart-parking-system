document.addEventListener("DOMContentLoaded", () => {
  // Initialize Lucide icons
  if (window.lucide) {
    window.lucide.createIcons();
  }

  // Initialize Bootstrap tooltips
  document.querySelectorAll('[data-bs-toggle="tooltip"]').forEach((el) => {
    new bootstrap.Tooltip(el);
  });

  // Mobile sidebar drawer
  const toggleBtn = document.getElementById("sidebarToggle");
  const sidebar = document.getElementById("appSidebar");
  const backdrop = document.getElementById("sidebarBackdrop");
  function closeSidebar() {
    if (sidebar) sidebar.classList.remove("open");
    if (backdrop) backdrop.classList.remove("show");
  }
  if (toggleBtn && sidebar) {
    toggleBtn.addEventListener("click", () => {
      sidebar.classList.toggle("open");
      if (backdrop) backdrop.classList.toggle("show");
    });
  }
  if (backdrop) {
    backdrop.addEventListener("click", closeSidebar);
  }

  // Confirmation dialogs + button loading states
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (e) => {
      const msg = form.getAttribute("data-confirm");
      if (msg && !window.confirm(msg)) {
        e.preventDefault();
        return;
      }
      const btn = form.querySelector('button[type="submit"]');
      if (btn && !btn.disabled) {
        btn.dataset.originalText = btn.innerHTML;
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner-border spinner-border-sm me-1" role="status"></span>Processing...';
      }
    });
  });

  document.querySelectorAll("form[data-loading-submit]").forEach((form) => {
    form.addEventListener("submit", () => {
      const btn = form.querySelector('button[type="submit"]');
      if (btn && !btn.disabled) {
        btn.disabled = true;
        btn.innerHTML = '<span class="spinner-border spinner-border-sm me-1" role="status"></span>Submitting...';
      }
    });
  });

  // Rule-Based Demo Parking Assistant
  const assistantForm = document.getElementById("assistantForm");
  const assistantInput = document.getElementById("assistantQuery");
  const assistantOutput = document.getElementById("assistantReply");

  async function askAssistant(query) {
    if (!assistantOutput) return;
    assistantOutput.innerHTML = `
      <div class="d-flex align-items-center gap-2 text-secondary">
        <span class="spinner-border spinner-border-sm text-primary"></span>
        <span>Querying live database availability...</span>
      </div>`;
    try {
      const res = await fetch(`/api/assistant?q=${encodeURIComponent(query)}`);
      const data = await res.json();
      assistantOutput.innerHTML = `
        <div class="d-flex align-items-center justify-content-between mb-1">
          <span class="badge bg-primary-subtle text-primary border border-primary-subtle">${data.label}</span>
        </div>
        <div class="text-dark mt-2">${data.reply}</div>
      `;
    } catch (err) {
      assistantOutput.innerHTML = '<span class="text-danger">Unable to query assistant right now.</span>';
    }
  }

  if (assistantForm) {
    assistantForm.addEventListener("submit", (e) => {
      e.preventDefault();
      askAssistant(assistantInput ? assistantInput.value : "");
    });
  }

  document.querySelectorAll("[data-assistant-chip]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const q = btn.getAttribute("data-assistant-chip");
      if (assistantInput) assistantInput.value = q;
      askAssistant(q);
    });
  });
});
