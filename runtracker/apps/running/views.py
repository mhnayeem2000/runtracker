import csv

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.http import Http404, HttpResponse, HttpResponseBadRequest, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from apps.core.geo import TrackPoint, process_track
from apps.dashboard.selectors import personal_records
from apps.groups.selectors import groups_for

from . import selectors, services
from .forms import ActivityEditForm, DateFilterForm, HistoryMonthForm, RunningGearForm
from .gpx import build_gpx
from .models import RunningGear


class _CsvEcho:
    def write(self, value):
        return value


def _spreadsheet_safe(value):
    value = str(value)
    if value.lstrip(" \t\r\n").startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


@login_required
@ensure_csrf_cookie
def tracker(request):
    active = selectors.active_activity(request.user)
    profile = request.user.profile
    return render(request, "running/tracker.html", {
        "active": active, "groups": groups_for(request.user),
        "default_visibility": "private",
        "gps_max_accuracy_m": settings.GPS_MAX_ACCURACY_M,
        "height_cm": profile.height_cm,
        "weight_kg": profile.weight_kg,
    })


@login_required
def activity_list(request):
    form = DateFilterForm(request.GET or None)
    month_form = HistoryMonthForm(request.GET or None)
    df = dt = None
    if form.is_valid():
        df, dt = form.cleaned_data["date_from"], form.cleaned_data["date_to"]
    month = month_form.cleaned_data["month"] if month_form.is_valid() else None
    qs = selectors.user_history(request.user, df, dt).select_related("group", "gear")
    page = Paginator(qs, 12).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "running/list.html", {
        "page": page, "form": form, "month_form": month_form,
        "calendar": selectors.history_calendar(request.user, month), "qs": params.urlencode(),
    })


@login_required
def activity_detail(request, pk):
    activity = selectors.get_visible_activity(request.user, pk)
    is_owner = activity.user_id == request.user.pk
    profile = activity.user.profile
    edit_form = ActivityEditForm(instance=activity, user=request.user) if is_owner else None
    return render(request, "running/detail.html", {
        "activity": activity, "is_owner": is_owner, "edit_form": edit_form,
        "records": personal_records(request.user) if is_owner else None,
        "estimated_calories": (
            round(activity.distance_meters / 1000 * float(profile.weight_kg))
            if is_owner and profile.weight_kg is not None else None
        ),
        "estimated_steps": (
            round(activity.distance_meters / (profile.height_cm / 100 * 0.65))
            if is_owner and profile.height_cm is not None else None
        ),
    })


@login_required
@require_POST
def activity_update(request, pk):
    activity = selectors.get_own_activity(request.user, pk)
    form = ActivityEditForm(request.POST, instance=activity, user=request.user)
    if form.is_valid():
        try:
            services.update_activity(activity, form.cleaned_data["title"], form.cleaned_data["visibility"],
                                     form.cleaned_data["group"], set_group=True,
                                     gear=form.cleaned_data["gear"], set_gear=True)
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
def export_history_csv(request):
    form = DateFilterForm(request.GET)
    if not form.is_valid():
        return HttpResponseBadRequest("Invalid history date filter.")

    runs = selectors.user_history(
        request.user, form.cleaned_data["date_from"], form.cleaned_data["date_to"]
    ).select_related("gear").order_by("started_at", "pk")
    writer = csv.writer(_CsvEcho())

    def csv_rows():
        yield "\ufeff" + writer.writerow([
            "started_at_local", "title", "distance_meters", "distance_km", "duration_seconds",
            "average_pace_seconds_per_km", "average_speed_mps",             "max_speed_mps", "gear", "visibility",
        ])
        for run in runs.iterator(chunk_size=1000):
            yield writer.writerow([
                timezone.localtime(run.started_at).isoformat(),
                _spreadsheet_safe(run.title),
                run.distance_meters,
                round(run.distance_meters / 1000, 3),
                run.duration_seconds,
                run.average_pace,
                run.average_speed,
                run.max_speed,
                _spreadsheet_safe(run.gear.name) if run.gear else "",
                _spreadsheet_safe(run.get_visibility_display()),
            ])

    response = StreamingHttpResponse(csv_rows(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="runtracker-history.csv"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@login_required
def gear(request):
    instance = None
    if request.method == "POST" and request.POST.get("gear_id"):
        instance = _owned_gear(request.user, request.POST["gear_id"])
    elif request.method == "GET" and request.GET.get("edit"):
        instance = _owned_gear(request.user, request.GET["edit"])
    form = RunningGearForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        gear_item = form.save(commit=False)
        gear_item.user = request.user
        gear_item.save()
        messages.success(request, f"{gear_item.name} {'updated' if instance else 'added to your gear'}.")
        return redirect("running:gear")
    return render(request, "running/gear.html", {
        "form": form, "gear_items": selectors.gear_for(request.user), "editing_gear": instance,
        "open_gear_modal": bool(instance) or request.method == "POST",
    })


def _owned_gear(user, pk):
    try:
        pk = int(pk)
    except (TypeError, ValueError) as exc:
        raise Http404("Running gear not found.") from exc
    return get_object_or_404(RunningGear, pk=pk, user=user)


@login_required
@require_POST
def gear_toggle_retired(request, pk):
    gear_item = get_object_or_404(RunningGear, pk=pk, user=request.user)
    gear_item.is_retired = not gear_item.is_retired
    gear_item.save(update_fields=["is_retired"])
    messages.success(request, f"{gear_item.name} {'retired' if gear_item.is_retired else 'restored'}.")
    return redirect("running:gear")


@login_required
@require_POST
def gear_delete(request, pk):
    gear_item = get_object_or_404(RunningGear, pk=pk, user=request.user)
    name = gear_item.name
    gear_item.delete()
    messages.success(request, f"{name} deleted. Saved runs were kept.")
    return redirect("running:gear")


@login_required
def export_gpx(request, pk):
    activity = selectors.get_own_activity(request.user, pk)  # owner only
    rows = list(activity.points.order_by("seq").values_list(
        "seq", "segment", "latitude", "longitude", "accuracy", "recorded_at", "altitude"))
    points = [TrackPoint(seq, segment, lat, lon, accuracy, recorded_at.timestamp())
              for seq, segment, lat, lon, accuracy, recorded_at, _ in rows]
    accepted = {
        point.seq for point in process_track(
            points, settings.GPS_MAX_ACCURACY_M, settings.GPS_MAX_SPEED_MPS, settings.GPS_MIN_MOVE_M
        ).accepted
    }
    segs, cur, seg_id = [], [], None
    for seq, sg, la, lo, _, t, el in rows:
        if seq not in accepted:
            continue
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
