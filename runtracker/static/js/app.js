// Global UI helpers: bootstrap-style form classes, auto toasts, window.showToast
(function () {
  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("form input, form textarea, form select").forEach(function (el) {
      if (el.classList.contains("form-control") || el.classList.contains("form-select") || el.classList.contains("form-check-input")) return;
      var t = (el.getAttribute("type") || "").toLowerCase();
      if (["hidden", "checkbox", "radio", "submit", "button"].indexOf(t) !== -1) return;
      el.classList.add(el.tagName === "SELECT" ? "form-select" : "form-control");
    });
    document.querySelectorAll(".js-auto-toast").forEach(function (el) { new bootstrap.Toast(el, { delay: 5000 }).show(); });
  });
  window.showToast = function (msg, type) {
    var root = document.getElementById("toast-root");
    if (!root) return;
    var el = document.createElement("div");
    el.className = "toast align-items-center border-0 text-bg-" + (type || "dark");
    el.innerHTML = '<div class="d-flex"><div class="toast-body"></div><button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button></div>';
    el.querySelector(".toast-body").textContent = msg;
    root.appendChild(el);
    new bootstrap.Toast(el, { delay: 5000 }).show();
  };

  var installButton = document.getElementById("install-app");
  var installPrompt = null;
  var isInstalled = window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone === true;
  if (installButton) installButton.hidden = isInstalled;
  window.addEventListener("beforeinstallprompt", function (event) {
    event.preventDefault();
    installPrompt = event;
    if (installButton) installButton.hidden = false;
  });
  if (installButton) {
    installButton.addEventListener("click", async function () {
      if (!installPrompt) {
        window.showToast("Open your browser menu and choose Install app or Add to Home Screen.", "dark");
        return;
      }
      installButton.disabled = true;
      try {
        await installPrompt.prompt();
        await installPrompt.userChoice;
        installPrompt = null;
        installButton.hidden = true;
      } catch (error) {
        console.error("SpeedX installation prompt failed:", error);
        window.showToast("Could not open the install prompt. Try Install app from your browser menu.", "warning");
      } finally {
        installButton.disabled = false;
      }
    });
  }
  window.addEventListener("appinstalled", function () {
    installPrompt = null;
    if (installButton) installButton.hidden = true;
  });

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/service-worker.js").catch(function (error) {
        console.error("SpeedX service worker could not be registered:", error);
      });
    });
  }
})();
