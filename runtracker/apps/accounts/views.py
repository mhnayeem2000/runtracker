from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, PasswordResetView
from django.shortcuts import redirect, render
from django.utils.decorators import method_decorator

from apps.core.ratelimit import ratelimit

from .forms import ProfileForm, RegisterForm, UserForm


@ratelimit("register", 10, 3600)
def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard:home")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, "Welcome! Your account is ready.")
        return redirect("dashboard:home")
    return render(request, "accounts/register.html", {"form": form})


@method_decorator(ratelimit("login", 20, 300), name="post")
class RateLimitedLoginView(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True


@login_required
def profile(request):
    uform = UserForm(request.POST or None, instance=request.user)
    pform = ProfileForm(request.POST or None, request.FILES or None, instance=request.user.profile)
    if request.method == "POST" and uform.is_valid() and pform.is_valid():
        uform.save()
        pform.save()
        messages.success(request, "Profile updated.")
        return redirect("accounts:profile")
    return render(request, "accounts/profile.html", {"uform": uform, "pform": pform})


@method_decorator(ratelimit("pwreset", 5, 3600), name="post")
class RateLimitedPasswordResetView(PasswordResetView):
    pass
