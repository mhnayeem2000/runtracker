// Global UI helpers: bootstrap-style form classes, auto toasts, window.showToast
(function () {
  var pageLoader = document.getElementById("page-loader");
  if (pageLoader) {
    var loaderStartedAt = performance.now();
    var loaderTimer = null;
    var isPwaLaunch = document.documentElement.classList.contains("pwa-launch");
    var hidePageLoader = function () {
      var minimumDuration = isPwaLaunch ? 1350 : 450;
      var remaining = Math.max(0, minimumDuration - (performance.now() - loaderStartedAt));
      window.clearTimeout(loaderTimer);
      loaderTimer = window.setTimeout(function () {
        if (isPwaLaunch) document.documentElement.classList.add("is-leaving");
        document.documentElement.classList.remove("is-loading");
        window.setTimeout(function () {
          document.documentElement.classList.remove("pwa-launch", "is-leaving");
        }, isPwaLaunch ? 500 : 0);
      }, remaining);
    };
    window.addEventListener("load", hidePageLoader, { once: true });
    loaderTimer = window.setTimeout(hidePageLoader, 4500);
    document.addEventListener("click", function (event) {
      var trigger = event.target.closest("button, input[type='submit'], input[type='button'], a[href]");
      if (!trigger || trigger.disabled || trigger.getAttribute("aria-disabled") === "true") return;
      if (trigger.hasAttribute("data-no-loader")) return;
      document.documentElement.classList.add("is-loading");
      window.clearTimeout(loaderTimer);
      loaderTimer = window.setTimeout(hidePageLoader, 1200);
    });
  }

  function initScrollReveal() {
    var targets = document.querySelectorAll("[data-reveal]");
    if (!targets.length || !("IntersectionObserver" in window) || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    targets.forEach(function (target) { target.classList.add("scroll-reveal-pending"); });
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -24px 0px" });
    targets.forEach(function (target) { observer.observe(target); });
  }

  document.addEventListener("DOMContentLoaded", function () {
    initScrollReveal();
    initSidebar();
    document.querySelectorAll("form input, form textarea, form select").forEach(function (el) {
      if (el.classList.contains("form-control") || el.classList.contains("form-select") || el.classList.contains("form-check-input")) return;
      var t = (el.getAttribute("type") || "").toLowerCase();
      if (["hidden", "checkbox", "radio", "submit", "button"].indexOf(t) !== -1) return;
      el.classList.add(el.tagName === "SELECT" ? "form-select" : "form-control");
    });
    document.querySelectorAll(".js-auto-toast").forEach(function (el) { new bootstrap.Toast(el, { delay: 5000 }).show(); });
  });

  function initSidebar() {
    var sidebar = document.getElementById("app-sidebar");
    var toggle = document.getElementById("sidebar-toggle");
    if (!sidebar || !toggle) return;

    var storageKey = "speedx-sidebar-collapsed";
    var collapsed = false;
    try {
      collapsed = window.localStorage.getItem(storageKey) === "true";
    } catch (error) {
      console.warn("SpeedX sidebar preference could not be read:", error);
    }

    function applySidebarState(isCollapsed) {
      document.documentElement.classList.toggle("sidebar-collapsed", isCollapsed);
      toggle.setAttribute("aria-expanded", String(!isCollapsed));
      toggle.setAttribute("aria-label", isCollapsed ? "Expand sidebar" : "Collapse sidebar");
      toggle.setAttribute("title", isCollapsed ? "Expand sidebar" : "Collapse sidebar");
      toggle.querySelector("i").className = isCollapsed ? "bi bi-chevron-right" : "bi bi-chevron-left";
    }

    applySidebarState(collapsed);
    toggle.addEventListener("click", function () {
      collapsed = !document.documentElement.classList.contains("sidebar-collapsed");
      applySidebarState(collapsed);
      try {
        window.localStorage.setItem(storageKey, String(collapsed));
      } catch (error) {
        console.warn("SpeedX sidebar preference could not be saved:", error);
      }
    });
  }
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
