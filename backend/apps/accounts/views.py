from django.contrib.auth import login, logout, update_session_auth_hash
from django.db.models import Count, Q
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from django.middleware.csrf import get_token

from apps.accounts.models import User
from apps.accounts.serializers import (
    AdminUserCreateSerializer,
    AdminUserUpdateSerializer,
    ChangePasswordSerializer,
    LoginSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    UserSerializer,
)
from apps.audit.services import record_audit_log
from apps.common.permissions import (
    IsActiveAccount,
    IsDeptOrPlatformAdmin,
    IsPlatformAdmin,
)

ACTIVE_WORKLOAD_STATUSES = [
    "ASSIGNED",
    "IN_PROGRESS",
    "RESOLUTION_SUBMITTED",
    "REOPENED",
]


class CsrfCookieView(APIView):
    """Issue a CSRF cookie and return its token to the SPA."""

    permission_classes = [AllowAny]

    @method_decorator(ensure_csrf_cookie)
    def get(self, request):
        token = get_token(request)
        return Response({
            "detail": "CSRF cookie set.",
            "csrfToken": token,
        })

class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        login(request, user)
        record_audit_log(
            actor=user,
            action="USER_REGISTERED",
            target_type="User",
            target_id=user.id,
            summary=f"Citizen account registered: {user.email}",
            request=request,
        )
        return Response(
            {
                "detail": "Registration successful.",
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        login(request, user)
        record_audit_log(
            actor=user,
            action="USER_LOGIN",
            target_type="User",
            target_id=user.id,
            summary=f"User signed in ({user.role})",
            request=request,
        )
        return Response(
            {
                "detail": "Login successful.",
                "user": UserSerializer(user).data,
            }
        )


class LogoutView(APIView):
    permission_classes = [IsActiveAccount]

    def post(self, request):
        user = request.user
        record_audit_log(
            actor=user,
            action="USER_LOGOUT",
            target_type="User",
            target_id=user.id,
            summary="User signed out.",
            request=request,
        )
        logout(request)
        return Response({"detail": "Logged out successfully."})


class MeView(APIView):
    permission_classes = [IsActiveAccount]

    def get(self, request):
        user = (
            User.objects.select_related(
                "profile",
                "profile__managed_department",
                "officer_profile",
                "officer_profile__department",
            )
            .get(pk=request.user.pk)
        )
        return Response(UserSerializer(user).data)


class ChangePasswordView(APIView):
    permission_classes = [IsActiveAccount]

    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password", "updated_at"])
        update_session_auth_hash(request, request.user)
        record_audit_log(
            actor=request.user,
            action="PASSWORD_CHANGED",
            target_type="User",
            target_id=request.user.id,
            summary="User changed account password.",
            request=request,
        )
        return Response({"detail": "Password updated successfully."})


class CitizenProfileView(APIView):
    permission_classes = [IsActiveAccount]

    def get(self, request):
        user = User.objects.select_related(
            "profile",
            "profile__managed_department",
            "officer_profile",
            "officer_profile__department",
        ).get(pk=request.user.pk)
        return Response(UserSerializer(user).data)

    def patch(self, request):
        serializer = ProfileUpdateSerializer(
            instance=request.user,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        record_audit_log(
            actor=request.user,
            action="PROFILE_UPDATED",
            target_type="User",
            target_id=user.id,
            summary="User updated profile details.",
            request=request,
        )
        return Response(UserSerializer(user).data)


class AdminUserListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsPlatformAdmin]
    filterset_fields = ["role", "account_status"]
    search_fields = ["email", "full_name", "phone"]
    ordering_fields = ["date_joined", "full_name", "role"]

    def get_queryset(self):
        return User.objects.select_related(
            "profile",
            "profile__managed_department",
            "officer_profile",
            "officer_profile__department",
        ).order_by("-date_joined")

    def get_serializer_class(self):
        if self.request.method == "POST":
            return AdminUserCreateSerializer
        return UserSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        record_audit_log(
            actor=request.user,
            action="ADMIN_USER_CREATED",
            target_type="User",
            target_id=user.id,
            summary=f"Platform admin created {user.role} account for {user.email}",
            request=request,
        )
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class AdminUserDetailView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsPlatformAdmin]
    queryset = User.objects.select_related(
        "profile",
        "profile__managed_department",
        "officer_profile",
        "officer_profile__department",
    )

    def get_serializer_class(self):
        if self.request.method in ("PATCH", "PUT"):
            return AdminUserUpdateSerializer
        return UserSerializer

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        record_audit_log(
            actor=request.user,
            action="ADMIN_USER_UPDATED",
            target_type="User",
            target_id=updated.id,
            summary=f"Updated user {updated.email} (role={updated.role}, status={updated.account_status})",
            request=request,
        )
        return Response(UserSerializer(updated).data)


class OfficerListCreateView(APIView):
    permission_classes = [IsDeptOrPlatformAdmin]

    def get(self, request):
        qs = (
            User.objects.filter(role=User.Role.OFFICER)
            .select_related("profile", "officer_profile", "officer_profile__department")
            .annotate(
                active_workload=Count(
                    "assigned_complaints",
                    filter=Q(assigned_complaints__status__in=ACTIVE_WORKLOAD_STATUSES),
                )
            )
            .order_by("full_name")
        )
        if request.user.role == User.Role.DEPT_ADMIN:
            managed_dept = getattr(getattr(request.user, "profile", None), "managed_department_id", None)
            if not managed_dept:
                return Response({"results": []})
            qs = qs.filter(officer_profile__department_id=managed_dept)
        else:
            dept_id = request.query_params.get("department")
            if dept_id:
                qs = qs.filter(officer_profile__department_id=dept_id)

        city = request.query_params.get("city")
        if city:
            qs = qs.filter(officer_profile__city__iexact=city)

        available = request.query_params.get("is_available")
        if available in ("true", "false"):
            qs = qs.filter(officer_profile__is_available=(available == "true"))

        results = []
        for officer in qs:
            data = UserSerializer(officer).data
            data["active_workload"] = officer.active_workload
            results.append(data)
        return Response({"results": results})

    def post(self, request):
        payload = request.data.copy()
        payload["role"] = User.Role.OFFICER

        if request.user.role == User.Role.DEPT_ADMIN:
            managed_dept = getattr(getattr(request.user, "profile", None), "managed_department_id", None)
            if not managed_dept:
                return Response(
                    {"detail": "Your account is not linked to a department."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            payload["department_id"] = managed_dept

        serializer = AdminUserCreateSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        officer = serializer.save()
        record_audit_log(
            actor=request.user,
            action="OFFICER_CREATED",
            target_type="User",
            target_id=officer.id,
            summary=f"Officer account created: {officer.email}",
            request=request,
        )
        data = UserSerializer(officer).data
        data["active_workload"] = 0
        return Response(data, status=status.HTTP_201_CREATED)


class OfficerDetailView(APIView):
    permission_classes = [IsDeptOrPlatformAdmin]

    def patch(self, request, pk):
        try:
            officer = User.objects.select_related(
                "officer_profile", "officer_profile__department", "profile"
            ).get(pk=pk, role=User.Role.OFFICER)
        except User.DoesNotExist:
            return Response({"detail": "Officer not found."}, status=status.HTTP_404_NOT_FOUND)

        if request.user.role == User.Role.DEPT_ADMIN:
            managed_dept = getattr(getattr(request.user, "profile", None), "managed_department_id", None)
            if not managed_dept or officer.officer_profile.department_id != managed_dept:
                return Response(
                    {"detail": "You can only manage officers in your own department."},
                    status=status.HTTP_403_FORBIDDEN,
                )

        allowed_data = {}
        for key in ("account_status", "is_available", "max_active_workload"):
            if key in request.data:
                allowed_data[key] = request.data[key]

        serializer = AdminUserUpdateSerializer(officer, data=allowed_data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = serializer.save()
        record_audit_log(
            actor=request.user,
            action="OFFICER_UPDATED",
            target_type="User",
            target_id=updated.id,
            summary=f"Officer profile/status updated for {updated.email}",
            request=request,
        )
        return Response(UserSerializer(updated).data)
