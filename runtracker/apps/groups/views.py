from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.core.ratelimit import ratelimit
from apps.running.selectors import visible_activities_for

from . import selectors, services
from .forms import CompetitionForm, GroupForm, InviteForm
from .models import GroupMembership


@login_required
def group_list(request):
    return render(request, "groups/list.html", {"groups": selectors.groups_for(request.user)})


@login_required
def group_create(request):
    form = GroupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        g = services.create_group(request.user, **form.cleaned_data)
        messages.success(request, "Group created. Invite your family!")
        return redirect("groups:detail", g.pk)
    return render(request, "groups/form.html", {"form": form, "title": "New group"})


@login_required
def group_detail(request, pk):
    group, membership = selectors.get_group_for_member(request.user, pk)
    period = request.GET.get("period", "weekly")
    if period not in ("weekly", "monthly"):
        period = "weekly"
    start, end, board = selectors.board_for_period(group, period)
    # Only activities the viewer is allowed to see (selector enforces privacy)
    shared = (visible_activities_for(request.user).filter(group=group, visibility="group", status="completed")
              .select_related("user").order_by("-started_at")[:15])
    competitions = []
    for c in group.competitions.all()[:5]:
        s, e = selectors.competition_bounds(c)
        competitions.append({"c": c, "board": selectors.leaderboard(group, s, e, c.metric)[:5]})
    ctx = {
        "group": group, "membership": membership, "is_admin": membership.role == GroupMembership.ADMIN,
        "period": period, "board": board, "shared": shared, "stats": selectors.group_stats(group),
        "members": selectors.active_members(group), "competitions": competitions,
        "invite_form": InviteForm(),
        "pending": group.invitations.filter(status="pending") if membership.role == "admin" else [],
    }
    return render(request, "groups/detail.html", ctx)


@login_required
def group_edit(request, pk):
    group, _ = selectors.get_group_for_admin(request.user, pk)
    form = GroupForm(request.POST or None, instance=group)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Group updated.")
        return redirect("groups:detail", group.pk)
    return render(request, "groups/form.html", {"form": form, "title": f"Edit {group.name}"})


@login_required
@require_POST
@ratelimit("invite", 30, 3600)
def invite(request, pk):
    group, _ = selectors.get_group_for_admin(request.user, pk)
    form = InviteForm(request.POST)
    if form.is_valid():
        try:
            services.invite_by_email(group, request.user, form.cleaned_data["email"])
            messages.success(request, "Invitation sent.")
        except ValidationError as e:
            messages.error(request, "; ".join(e.messages))
    else:
        messages.error(request, "Enter a valid email address.")
    return redirect("groups:detail", pk)


@login_required
@require_POST
def remove_member(request, pk, user_id):
    group, _ = selectors.get_group_for_admin(request.user, pk)
    try:
        services.remove_member(group, request.user, user_id)
        messages.success(request, "Member removed.")
    except ValidationError as e:
        messages.error(request, "; ".join(e.messages))
    return redirect("groups:detail", pk)


@login_required
@require_POST
def promote_member(request, pk, user_id):
    group, _ = selectors.get_group_for_admin(request.user, pk)
    services.set_role(group, user_id, GroupMembership.ADMIN)
    messages.success(request, "Member promoted to group admin.")
    return redirect("groups:detail", pk)


@login_required
@require_POST
def leave(request, pk):
    group, _ = selectors.get_group_for_member(request.user, pk)
    try:
        services.remove_member(group, request.user, request.user.pk)
        messages.success(request, "You left the group.")
        return redirect("groups:list")
    except ValidationError as e:
        messages.error(request, "; ".join(e.messages))
        return redirect("groups:detail", pk)


@login_required
def competition_create(request, pk):
    group, _ = selectors.get_group_for_admin(request.user, pk)
    form = CompetitionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        c = form.save(commit=False)
        c.group = group
        c.save()
        messages.success(request, "Competition created.")
        return redirect("groups:detail", pk)
    return render(request, "groups/form.html", {"form": form, "title": "New competition"})


@login_required
def invitation(request, token):
    inv = services.get_pending_invitation(token)
    if not inv:
        return render(request, "groups/invitation.html", {"inv": None}, status=404)
    mismatch = (request.user.email or "").lower() != inv.email.lower()
    if request.method == "POST":
        try:
            g = services.respond_to_invitation(token, request.user, request.POST.get("action") == "accept")
            if g:
                messages.success(request, f"You joined {g.name}!")
                return redirect("groups:detail", g.pk)
            messages.info(request, "Invitation declined.")
            return redirect("groups:list")
        except (ValidationError, PermissionDenied) as e:
            messages.error(request, getattr(e, "message", None) or str(e))
            return redirect("groups:list")
    return render(request, "groups/invitation.html", {"inv": inv, "mismatch": mismatch})
