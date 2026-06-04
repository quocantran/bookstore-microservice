from django.urls import path

from .views import (
    AppointmentCompleteView,
    AppointmentConfirmView,
    AppointmentDetailView,
    AppointmentListCreateView,
)

urlpatterns = [
    path("appointments", AppointmentListCreateView.as_view()),
    path("appointments/<int:pk>", AppointmentDetailView.as_view()),
    path("appointments/<int:pk>/confirm", AppointmentConfirmView.as_view()),
    path("appointments/<int:pk>/complete", AppointmentCompleteView.as_view()),
]
