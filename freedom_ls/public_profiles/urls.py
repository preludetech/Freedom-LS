from django.urls import path

from freedom_ls.public_profiles import views

app_name = "public_profiles"

urlpatterns = [
    path("p/<str:handle>/", views.public_profile, name="profile"),
    # Names nobody: it always shows the signed-in user's own profile.
    path("profile-preview/", views.preview, name="preview"),
]
