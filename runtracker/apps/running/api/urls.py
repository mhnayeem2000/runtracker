from django.urls import path

from . import views

urlpatterns = [
    path("activities/", views.ActivityListCreate.as_view()),
    path("activities/<uuid:pk>/", views.ActivityDetail.as_view()),
    path("activities/<uuid:pk>/pause/", views.ActivityAction.as_view(action="pause")),
    path("activities/<uuid:pk>/resume/", views.ActivityAction.as_view(action="resume")),
    path("activities/<uuid:pk>/finish/", views.ActivityAction.as_view(action="finish")),
    path("activities/<uuid:pk>/discard/", views.ActivityAction.as_view(action="discard")),
    path("activities/<uuid:pk>/points/", views.PointsIngest.as_view()),
    path("activities/<uuid:pk>/route/", views.RouteView.as_view()),
    path("routes/", views.MyRoutesView.as_view()),
]
