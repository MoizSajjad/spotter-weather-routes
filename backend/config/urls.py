from django.urls import path
from django.views.generic import TemplateView

from planner import views

urlpatterns = [
    path("api/places/", views.PlacesView.as_view()),
    path("api/plan/", views.PlanView.as_view()),
    path("", TemplateView.as_view(template_name="index.html")),
]
