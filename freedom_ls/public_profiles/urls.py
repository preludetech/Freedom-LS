from django.urls import path

from freedom_ls.public_profiles import views

app_name = "public_profiles"

urlpatterns = [
    path("p/<str:handle>/", views.public_profile, name="profile"),
]
