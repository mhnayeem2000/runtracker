document.addEventListener("DOMContentLoaded", () => {
  const modal = document.getElementById("gearModal");
  const type = document.getElementById("id_gear_type");
  const shoeMileage = document.getElementById("gear-shoe-mileage-field");

  if (!modal || !type || !shoeMileage) return;

  const updateMileageVisibility = () => {
    shoeMileage.hidden = type.value !== "shoes";
  };

  type.addEventListener("change", updateMileageVisibility);
  updateMileageVisibility();

  if (modal.dataset.showModal === "true") {
    bootstrap.Modal.getOrCreateInstance(modal).show();
  }
});
