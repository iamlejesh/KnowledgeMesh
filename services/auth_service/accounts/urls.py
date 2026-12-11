from django.urls import path
from .views import RegisterView, ProfileView, CreateTenantView, MyTenantsView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .views import VerifyTenantMembershipView
urlpatterns = [
    path('register/', RegisterView.as_view(), name='register'),
    path('login/', TokenObtainPairView.as_view(), name='login'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('me/', ProfileView.as_view(), name='profile'),
    path('tenants/create/', CreateTenantView.as_view(), name='create_tenant'),
    path('tenants/', MyTenantsView.as_view(), name='my_tenants'),
    path('tenants/verify/', VerifyTenantMembershipView.as_view(), name='verify_tenant'),
]