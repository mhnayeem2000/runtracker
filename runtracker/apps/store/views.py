from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from .forms import GearProductCreateForm
from .models import GearProduct


def _shop_context(request, product_form=None, open_add_modal=False):
    products = list(GearProduct.objects.filter(is_active=True))
    customer_name = " ".join((request.user.first_name, request.user.last_name)).strip() or request.user.get_username()
    phone = "".join(character for character in settings.SHOP_WHATSAPP_NUMBER if character.isdigit())

    for product in products:
        product.price_display = f"৳{product.price:,.2f}"
        message = "\n".join((
            "Hello, I would like to order this product.",
            f"Product: {product.title}",
            f"Price: {product.price_display}",
            f"Details: {product.description}",
            f"Customer name: {customer_name}",
        ))
        product.whatsapp_url = f"https://wa.me/{phone}?{urlencode({'text': message})}"

    if product_form is None and request.user.has_perm("store.add_gearproduct"):
        product_form = GearProductCreateForm()
    return {
        "products": products,
        "product_form": product_form,
        "open_add_modal": open_add_modal,
    }


@login_required
@require_GET
def shop(request):
    return render(request, "store/shop.html", _shop_context(request))


@login_required
@permission_required("store.add_gearproduct", raise_exception=True)
@require_POST
def add_product(request):
    product_form = GearProductCreateForm(request.POST, request.FILES)
    if product_form.is_valid():
        product_form.save()
        messages.success(request, "Product added to the store.")
        return redirect("store:shop")
    return render(
        request,
        "store/shop.html",
        _shop_context(request, product_form=product_form, open_add_modal=True),
        status=400,
    )


@login_required
@permission_required("store.delete_gearproduct", raise_exception=True)
@require_POST
def delete_product(request, product_id):
    product = get_object_or_404(GearProduct, pk=product_id)
    title = product.title
    product.delete()
    messages.success(request, f"{title} was deleted.")
    return redirect("dashboard:home")
