from django.urls import path

from apps.accounts.views import (
    AdminUserDetailView,
    AdminUserListCreateView,
    ChangePasswordView,
    CitizenProfileView,
    CsrfCookieView,
    LoginView,
    LogoutView,
    MeView,
    OfficerDetailView,
    OfficerListCreateView,
    RegisterView,
)

urlpatterns = [
    path("auth/csrf/", CsrfCookieView.as_view(), name="auth-csrf"),
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("auth/change-password/", ChangePasswordView.as_view(), name="auth-change-password"),
    path("citizens/profile/", CitizenProfileView.as_view(), name="citizen-profile"),
    path("admin/users/", AdminUserListCreateView.as_view(), name="admin-user-list"),
    path("admin/users/<int:pk>/", AdminUserDetailView.as_view(), name="admin-user-detail"),
    path("officers/", OfficerListCreateView.as_view(), name="officer-list"),
    path("officers/<int:pk>/", OfficerDetailView.as_view(), name="officer-detail"),
]
