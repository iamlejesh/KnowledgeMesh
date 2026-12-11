
from django.contrib.auth.models import User
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from .models import Tenant, TenantMembership
from rest_framework.permissions import IsAuthenticated
from django.utils.text import slugify
from rest_framework.permissions import IsAuthenticated
from django.conf import settings
class RegisterView(APIView):

    def post(self, request):

        username = request.data.get('username')
        email = request.data.get('email')
        password = request.data.get('password')

        if not username or not email or not password:
            return Response(
                {"error": "All fields are required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if User.objects.filter(username=username).exists():
            return Response(
                {"error": "Username already exists"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if User.objects.filter(email=email).exists():
            return Response(
                {"error": "Email already exists"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if len(password) < 8:
            return Response(
                {"error": "Password must contain at least 8 characters"},
                status=status.HTTP_400_BAD_REQUEST
            )

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password
        )

        return Response(
            {
                "message": "Registration successful",
                "username": user.username,
                "email": user.email
            },
            status=status.HTTP_201_CREATED
        )

class ProfileView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({
            "message": "Authenticated successfully",
            "username": request.user.username,
            "email": request.user.email
        })
    
class CreateTenantView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        name = request.data.get('name')

        if not name:
            return Response(
                {"error": "Company name is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        tenant = Tenant.objects.create(
            name=name,
            slug=slugify(name)
        )

        TenantMembership.objects.create(
            user=request.user,
            tenant=tenant,
            role='admin'
        )

        return Response(
            {
                "message": "Company created successfully",
                "tenant_id": tenant.id,
                "company_name": tenant.name,
                "role": "admin"
            },
            status=status.HTTP_201_CREATED
        )
    
class MyTenantsView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        memberships = TenantMembership.objects.filter(
            user=request.user
        ).select_related('tenant')

        tenants = []

        for membership in memberships:
            tenants.append({
                "tenant_id": membership.tenant.id,
                "name": membership.tenant.name,
                "slug": membership.tenant.slug,
                "role": membership.role
            })

        return Response({
            "tenants": tenants
        })

class VerifyTenantMembershipView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        api_key = request.headers.get('X-Internal-API-Key')

        if api_key != settings.INTERNAL_API_KEY:
            return Response(
                {'error': 'Invalid internal API key'},
                status=status.HTTP_403_FORBIDDEN
            )
        tenant_id = request.data.get('tenant_id')

        if not tenant_id:
            return Response(
                {'error': 'tenant_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        is_member = TenantMembership.objects.filter(
            user=request.user,
            tenant_id=tenant_id
        ).exists()

        return Response({
            'tenant_id': tenant_id,
            'user_id': request.user.id,
            'is_member': is_member
        })