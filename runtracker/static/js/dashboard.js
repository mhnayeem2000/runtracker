(function () {
  function initProductSlider() {
    var slider = document.querySelector("[data-product-slider]");
    if (!slider) return;

    var previous = document.querySelector("[data-slider-prev]");
    var next = document.querySelector("[data-slider-next]");
    var likedKey = "speedx-liked-products";
    var liked = [];

    try {
      liked = JSON.parse(window.localStorage.getItem(likedKey) || "[]");
    } catch (error) {
      liked = [];
    }

    function saveLiked() {
      try {
        window.localStorage.setItem(likedKey, JSON.stringify(liked));
      } catch (error) {
        // Likes remain available for the current page if storage is unavailable.
      }
    }

    slider.querySelectorAll("[data-product-id]").forEach(function (button) {
      var id = button.getAttribute("data-product-id");
      var isLiked = liked.indexOf(id) !== -1;
      button.setAttribute("aria-pressed", String(isLiked));
      button.classList.toggle("is-liked", isLiked);
      button.querySelector("i").className = isLiked ? "bi bi-heart-fill" : "bi bi-heart";
      button.addEventListener("click", function () {
        var currentlyLiked = button.getAttribute("aria-pressed") === "true";
        var updated = !currentlyLiked;
        button.setAttribute("aria-pressed", String(updated));
        button.classList.toggle("is-liked", updated);
        button.querySelector("i").className = updated ? "bi bi-heart-fill" : "bi bi-heart";
        liked = updated ? liked.concat(id) : liked.filter(function (item) { return item !== id; });
        saveLiked();
      });
    });

    function cardStep() {
      var card = slider.querySelector(".featured-product-card");
      if (!card) return slider.clientWidth;
      var gap = parseFloat(window.getComputedStyle(slider).columnGap) || 0;
      return card.getBoundingClientRect().width + gap;
    }

    function updateButtons() {
      if (previous) previous.disabled = slider.scrollLeft <= 2;
      if (next) next.disabled = slider.scrollLeft + slider.clientWidth >= slider.scrollWidth - 2;
    }

    if (previous) previous.addEventListener("click", function (event) {
      event.preventDefault();
      slider.scrollBy({ left: -cardStep(), behavior: "smooth" });
    });
    if (next) next.addEventListener("click", function (event) {
      event.preventDefault();
      slider.scrollBy({ left: cardStep(), behavior: "smooth" });
    });
    slider.addEventListener("scroll", updateButtons, { passive: true });
    window.addEventListener("resize", updateButtons);
    updateButtons();
  }

  initProductSlider();

  function build(id, dataId, color, type) {
    var canvas = document.getElementById(id), node = document.getElementById(dataId);
    if (!canvas || !node || !window.Chart) return;

    var data = JSON.parse(node.textContent);
    var context = canvas.getContext("2d");
    var gradient = context.createLinearGradient(0, 0, 0, 220);
    gradient.addColorStop(0, color + "40");
    gradient.addColorStop(1, color + "00");
    new Chart(canvas, {
      type: type,
      data: {
        labels: data.labels,
        datasets: [{
          label: "Distance",
          data: data.values,
          borderColor: color,
          backgroundColor: type === "line" ? gradient : color + "cc",
          borderWidth: type === "line" ? 2.5 : 0,
          borderRadius: type === "bar" ? 7 : 0,
          pointRadius: 3,
          pointHoverRadius: 5,
          pointBackgroundColor: "#fff",
          pointBorderColor: color,
          pointBorderWidth: 2,
          fill: type === "line",
          tension: .38,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { intersect: false, mode: "index" },
        plugins: {
          legend: { display: false },
          tooltip: {
            displayColors: false,
            backgroundColor: "#17202d",
            padding: 10,
            cornerRadius: 9,
            titleFont: { size: 11, weight: "600" },
            bodyFont: { size: 12, weight: "700" },
            callbacks: { label: function (item) { return item.parsed.y.toFixed(2) + " km"; } },
          },
        },
        scales: {
          y: {
            beginAtZero: true,
            border: { display: false },
            grid: { color: "rgba(133, 146, 164, .12)", drawTicks: false },
            ticks: { color: "#9aa3b0", padding: 8, maxTicksLimit: 5, font: { size: 10 } },
          },
          x: {
            border: { display: false },
            grid: { display: false },
            ticks: { color: "#9aa3b0", maxRotation: 0, autoSkip: true, font: { size: 10 } },
          },
        },
      },
    });
  }

  build("weeklyChart", "weekly-data", "#f04b52", "line");
  build("monthlyChart", "monthly-data", "#6975d7", "bar");
})();
