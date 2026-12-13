from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from apps.dashboard.selectors import personal_records
from apps.groups.selectors import groups_for

from . import selectors, services
from .forms import ActivityEditForm, DateFilterForm
from .gpx import build_gpx


@login_required
@ensure_csrf_cookie
def tracker(request):
    active = selectors.active_activity(request.user)
    return render(request, "running/tracker.html", {
        "active": active, "groups": groups_for(request.user),
        "default_visibility": "private",
        "gps_max_accuracy_m": settings.GPS_MAX_ACCURACY_M,
    })


@login_required
def activity_list(request):
    form = DateFilterForm(request.GET or None)
    df = dt = None
    if form.is_valid():
        df, dt = form.cleaned_data["date_from"], form.cleaned_data["date_to"]
    qs = selectors.user_history(request.user, df, dt).select_related("group")
    page = Paginator(qs, 12).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "running/list.html", {"page": page, "form": form, "qs": params.urlencode()})


@login_required
def activity_detail(request, pk):
    activity = selectors.get_visible_activity(request.user, pk)
    is_owner = activity.user_id == request.user.pk
    edit_form = ActivityEditForm(instance=activity, user=request.user) if is_owner else None
    return render(request, "running/detail.html", {
        "activity": activity, "is_owner": is_owner, "edit_form": edit_form,
        "records": personal_records(request.user) if is_owner else None,
    })


@login_required
@require_POST
def activity_update(request, pk):
    activity = selectors.get_own_activity(request.user, pk)
    form = ActivityEditForm(request.POST, instance=activity, user=request.user)
    if form.is_valid():
        try:
            services.update_activity(activity, form.cleaned_data["title"], form.cleaned_data["visibility"],
                                     form.cleaned_data["group"], set_group=True)
            messages.success(request, "Activity updated.")
        except (ValidationError, PermissionDenied) as e:
            messages.error(request, getattr(e, "message", None) or str(e))
    else:
        messages.error(request, "; ".join(sum(form.errors.values(), [])))
    return redirect("running:detail", pk)


@login_required
@require_POST
def activity_delete(request, pk):
    activity = selectors.get_own_activity(request.user, pk)
    activity.delete()
    messages.success(request, "Activity deleted.")
    return redirect("running:list")


@login_required
def routes_overview(request):
    return render(request, "running/routes.html")


@login_required
def export_gpx(request, pk):
    activity = selectors.get_own_activity(request.user, pk)  # owner only
    pts = activity.points.order_by("seq").values_list("segment", "latitude", "longitude", "altitude", "recorded_at")
    segs, cur, seg_id = [], [], None
    for sg, la, lo, el, t in pts:
        if seg_id is not None and sg != seg_id and cur:
            segs.append(cur)
            cur = []
        seg_id = sg
        cur.append((la, lo, el, t.strftime("%Y-%m-%dT%H:%M:%SZ")))
    if cur:
        segs.append(cur)
    resp = HttpResponse(build_gpx(activity.title, segs), content_type="application/gpx+xml")
    resp["Content-Disposition"] = f'attachment; filename="run-{activity.started_at:%Y%m%d-%H%M}.gpx"'
    return resp
