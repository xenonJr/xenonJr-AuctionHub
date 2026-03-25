# auctions/urls.py
"""
URL configuration for the auctions app.

Two groups of routes:
  1. HTML views  – traditional Django templates (path prefix: /auctions/)
  2. REST API    – DRF ViewSets (path prefix: /api/)

The html_views section satisfies the brief's requirement for
Login/Logout/Register views and CRUD views with decorator-based auth.
"""

from django.urls import path, include
from django.contrib.auth.views import PasswordResetView, PasswordResetDoneView
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
)

# ── DRF ViewSets (existing) ────────────────────────────────────────────────
from .views import (
    UserRegistrationView,
    UserProfileViewSet,
    AuctionViewSet,
    BidViewSet,
    EscrowViewSet,
    PaymentViewSet,
    NotificationViewSet,
    AuditLogViewSet,
)

# ── New HTML function-based views ──────────────────────────────────────────
from .html_views import (
    # Auth
    register_view,
    login_view,
    logout_view,
    # Public
    home_view,
    auction_list_view,
    auction_detail_view,
    # Authenticated
    dashboard_view,
    profile_view,
    # Item CRUD
    item_create_view,
    item_edit_view,
    item_delete_view,
    # Auction CRUD
    auction_create_view,
    auction_close_view,
    # Bidding
    place_bid_view,
    withdraw_bid_view,
    # Notifications
    notifications_view,
    mark_notification_read_view,
    # Admin / Moderator
    admin_panel_view,
    audit_log_view,
)

app_name = 'auctions'   # enables {% url 'auctions:login' %} etc.

# ===========================================================================
# HTML URL PATTERNS  (served at /auctions/…)
# ===========================================================================

html_urlpatterns = [
    # ── Authentication ───────────────────────────────────────────────────
    path('register/',  register_view,  name='register'),
    path('login/',     login_view,     name='login'),
    path('logout/',    logout_view,    name='logout'),

    # ── Public pages ─────────────────────────────────────────────────────
    path('',                     home_view,         name='home'),
    path('auctions/',            auction_list_view, name='auction_list'),
    path('auctions/<int:auction_id>/', auction_detail_view, name='auction_detail'),

    # ── Authenticated pages ───────────────────────────────────────────────
    path('dashboard/',  dashboard_view, name='dashboard'),
    path('profile/',    profile_view,   name='profile'),

    # ── Item CRUD ─────────────────────────────────────────────────────────
    path('items/create/',               item_create_view, name='item_create'),
    path('items/<int:item_id>/edit/',   item_edit_view,   name='item_edit'),
    path('items/<int:item_id>/delete/', item_delete_view, name='item_delete'),

    # ── Auction CRUD ──────────────────────────────────────────────────────
    path('items/<int:item_id>/auction/create/', auction_create_view, name='auction_create'),
    path('auctions/<int:auction_id>/close/',    auction_close_view,  name='auction_close'),

    # ── Bidding ───────────────────────────────────────────────────────────
    path('auctions/<int:auction_id>/bid/',  place_bid_view,    name='place_bid'),
    path('bids/<int:bid_id>/withdraw/',     withdraw_bid_view, name='withdraw_bid'),

    # ── Notifications ─────────────────────────────────────────────────────
    path('notifications/',                          notifications_view,          name='notifications'),
    path('notifications/<int:notification_id>/read/', mark_notification_read_view, name='mark_read'),

    # ── Admin Panel (demonstrates @admin_required / 403 on access by normal user) ──
    path('admin-panel/', admin_panel_view, name='admin_panel'),
    path('audit-log/',   audit_log_view,   name='audit_log'),
]

# ===========================================================================
# REST API URL PATTERNS  (served at /api/…)
# ===========================================================================

router = DefaultRouter()
router.register(r'auctions',      AuctionViewSet,      basename='auction')
router.register(r'bids',          BidViewSet,          basename='bid')
router.register(r'escrow',        EscrowViewSet,       basename='escrow')
router.register(r'payments',      PaymentViewSet,      basename='payment')
router.register(r'notifications', NotificationViewSet, basename='notification')
router.register(r'audit-logs',    AuditLogViewSet,     basename='audit-log')
router.register(r'users',         UserProfileViewSet,  basename='user')

api_urlpatterns = [
    # JWT auth
    path('auth/token/',         TokenObtainPairView.as_view(),  name='token_obtain_pair'),
    path('auth/token/refresh/', TokenRefreshView.as_view(),     name='token_refresh'),
    path('auth/token/verify/',  TokenVerifyView.as_view(),      name='token_verify'),
    path('auth/register/',      UserRegistrationView.as_view({'post': 'create'}), name='api_register'),

    # Router-generated ViewSet URLs
    path('', include(router.urls)),

    # Explicit extra actions
    path('users/profile/',        UserProfileViewSet.as_view({'get': 'me'}),             name='user_profile'),
    path('users/profile/update/', UserProfileViewSet.as_view({'put': 'update_profile'}), name='user_profile_update'),
    path('users/my-auctions/',    UserProfileViewSet.as_view({'get': 'my_auctions'}),    name='user_my_auctions'),
    path('users/my-bids/',        UserProfileViewSet.as_view({'get': 'my_bids'}),        name='user_my_bids'),

    path('auctions/<int:auction_id>/bids/',        AuctionViewSet.as_view({'get': 'bids'}),        name='auction_bids'),
    path('auctions/<int:auction_id>/current-bid/', AuctionViewSet.as_view({'get': 'current_bid'}), name='auction_current_bid'),
    path('auctions/<int:auction_id>/close/',       AuctionViewSet.as_view({'post': 'close'}),      name='api_auction_close'),
    path('auctions/<int:auction_id>/extensions/',  AuctionViewSet.as_view({'get': 'extensions'}),  name='auction_extensions'),
    path('auctions/trending/',    AuctionViewSet.as_view({'get': 'trending'}),     name='auctions_trending'),
    path('auctions/ending-soon/', AuctionViewSet.as_view({'get': 'ending_soon'}), name='auctions_ending_soon'),

    path('auctions/<int:auction_id>/place-bid/', BidViewSet.as_view({'post': 'place_bid'}), name='place_bid_api'),
    path('bids/my-bids/',          BidViewSet.as_view({'get': 'my_bids'}),   name='my_bids'),
    path('bids/<int:pk>/withdraw/', BidViewSet.as_view({'post': 'withdraw'}), name='withdraw_bid_api'),

    path('escrow/<int:pk>/release/',  EscrowViewSet.as_view({'post': 'release'}),   name='escrow_release'),
    path('escrow/<int:pk>/refund/',   EscrowViewSet.as_view({'post': 'refund'}),    name='escrow_refund'),
    path('escrow/my-escrows/',        EscrowViewSet.as_view({'get': 'my_escrows'}), name='my_escrows'),

    path('payments/my-payments/', PaymentViewSet.as_view({'get': 'my_payments'}), name='my_payments'),

    path('notifications/',                    NotificationViewSet.as_view({'get': 'list_notifications'}), name='list_notifications'),
    path('notifications/<int:pk>/mark-read/', NotificationViewSet.as_view({'post': 'mark_as_read'}),     name='mark_notification_read_api'),
    path('notifications/mark-all-read/',      NotificationViewSet.as_view({'post': 'mark_all_as_read'}), name='mark_all_read'),
    path('notifications/unread-count/',       NotificationViewSet.as_view({'get': 'unread_count'}),      name='unread_count'),
]

# ===========================================================================
# COMBINED urlpatterns
# (consumed by the root config/urls.py)
# ===========================================================================
urlpatterns = html_urlpatterns + api_urlpatterns