from django.urls import path

from . import views

app_name = "groups"
urlpatterns = [
    path("", views.group_list, name="list"),
    path("new/", views.group_create, name="create"),
    path("invitations/<str:token>/", views.invitation, name="invitation"),
    path("<int:pk>/", views.group_detail, name="detail"),
    path("<int:pk>/edit/", views.group_edit, name="edit"),
    path("<int:pk>/invite/", views.invite, name="invite"),
    path("<int:pk>/leave/", views.leave, name="leave"),
    path("<int:pk>/competitions/new/", views.competition_create, name="competition_create"),
    path("<int:pk>/members/<int:user_id>/remove/", views.remove_member, name="remove_member"),
    path("<int:pk>/members/<int:user_id>/promote/", views.promote_member, name="promote_member"),
]
