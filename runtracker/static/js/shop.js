document.addEventListener("DOMContentLoaded", () => {
  const productModal = document.getElementById("productModal");

  if (productModal) {
    productModal.addEventListener("show.bs.modal", (event) => {
      const product = event.relatedTarget;
      if (!product) return;

      const image = productModal.querySelector("#productModalImage");
      image.src = product.dataset.productImage;
      image.alt = product.dataset.productTitle;
      productModal.querySelector("#productModalTitle").textContent = product.dataset.productTitle;
      productModal.querySelector("#productModalPrice").textContent = product.dataset.productPrice;
      productModal.querySelector("#productModalDescription").textContent = product.dataset.productDescription;
      productModal.querySelector("#productBuyNow").href = product.dataset.productWhatsappUrl;
    });
  }

  const addModal = document.getElementById("addProductModal");
  if (addModal && addModal.dataset.showModal === "true") {
    bootstrap.Modal.getOrCreateInstance(addModal).show();
  }
});
