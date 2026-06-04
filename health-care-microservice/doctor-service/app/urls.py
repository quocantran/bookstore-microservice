from django.urls import path

from .views import DoctorAvailabilityView, DoctorDetailView, DoctorListCreateView, DoctorLoginView

urlpatterns = [
    path("doctors", DoctorListCreateView.as_view()),
    path("doctors/login", DoctorLoginView.as_view()),
    path("doctors/<int:pk>", DoctorDetailView.as_view()),
    path("doctors/<int:pk>/availability", DoctorAvailabilityView.as_view()),
]
