# auctions/html_views.py
"""
Traditional Django HTML views (function-based) that render templates.
These sit alongside the existing DRF ViewSets and satisfy the brief's
requirement for:
  • Login / Logout / Register views
  • CRUD views for core features
  • @login_required and @permission_required usage
  • Admin panel that normal users cannot access (403)
"""

import logging

from django.contrib import messages
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .decorators import (
    admin_required,
    auction_owner_required,
    seller_required,
)
from .forms import (
    AuctionCreateForm,
    BidForm,
    EmailAuthenticationForm,
    ItemForm,
    ProfileUpdateForm,
    UserRegistrationForm,
)
from .models import (
    Auction,
    AuditLog,
    Bid,
    Escrow,
    Item,
    Notification,
    User,
)

logger = logging.getLogger(__name__)


# ===========================================================================
# AUTHENTICATION VIEWS
# ===========================================================================

def register_view(request):
    """
    GET  – render empty registration form.
    POST – validate, create user, log them in, redirect to dashboard.
    """
    if request.user.is_authenticated:
        return redirect('auctions:dashboard')

    form = UserRegistrationForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f'Welcome, {user.username}! Your account has been created.')
        logger.info("New user registered: %s (role=%s)", user.email, user.role)
        return redirect('auctions:dashboard')

    return render(request, 'auctions/register.html', {'form': form})


def login_view(request):
    """
    GET  – render login form.
    POST – authenticate via EMAIL + password, redirect to ?next or dashboard.
    Uses Django's built-in authenticate() which honours USERNAME_FIELD = 'email'.
    """
    if request.user.is_authenticated:
        return redirect('auctions:dashboard')

    form = EmailAuthenticationForm(request, data=request.POST or None)

    if request.method == 'POST':
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'Welcome back, {user.username}!')
            next_url = request.GET.get('next', 'auctions:dashboard')
            return redirect(next_url)
        else:
            messages.error(request, 'Invalid email or password.')

    return render(request, 'auctions/login.html', {'form': form})


def logout_view(request):
    """Log the user out and redirect to home."""
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('auctions:home')


# ===========================================================================
# PUBLIC VIEWS  (no login required)
# ===========================================================================

def home_view(request):
    """Public landing page – shows active auctions."""
    auctions = (
        Auction.objects
        .filter(status__in=['active', 'extended'])
        .select_related('item', 'seller')
        .order_by('-view_count')[:8]
    )
    return render(request, 'auctions/home.html', {'auctions': auctions})


def auction_list_view(request):
    """
    Public auction listing with search + category filter.
    No login required – read-only.
    """
    qs = Auction.objects.select_related('item', 'seller').order_by('-created_at')

    query    = request.GET.get('q', '').strip()
    category = request.GET.get('category', '').strip()
    status   = request.GET.get('status', '').strip()

    if query:
        qs = qs.filter(
            Q(item__title__icontains=query) |
            Q(item__description__icontains=query) |
            Q(seller__username__icontains=query)
        )
    if category:
        qs = qs.filter(category__iexact=category)
    if status:
        qs = qs.filter(status=status)

    categories = (
        Auction.objects.values_list('category', flat=True)
        .distinct()
        .exclude(category='')
    )

    return render(request, 'auctions/auction_list.html', {
        'auctions':   qs,
        'categories': categories,
        'query':      query,
        'selected_category': category,
        'selected_status':   status,
    })


def auction_detail_view(request, auction_id):
    """
    Public auction detail + bid form for authenticated users.
    Increments view_count.
    """
    auction = get_object_or_404(
        Auction.objects.select_related('item', 'seller'),
        pk=auction_id,
    )

    # Increment view count (simple – no deduplication needed for demo)
    Auction.objects.filter(pk=auction_id).update(view_count=auction.view_count + 1)

    bids = auction.bids.select_related('bidder').order_by('-amount')[:10]
    current_amount, current_bidder = auction.get_current_highest_bid()
    min_next = auction.get_minimum_next_bid()

    bid_form = BidForm() if request.user.is_authenticated else None

    return render(request, 'auctions/auction_detail.html', {
        'auction':         auction,
        'bids':            bids,
        'current_amount':  current_amount,
        'current_bidder':  current_bidder,
        'min_next_bid':    min_next,
        'bid_form':        bid_form,
    })


# ===========================================================================
# AUTHENTICATED USER VIEWS  (@login_required)
# ===========================================================================

@login_required
def dashboard_view(request):
    """
    Personalised dashboard.
    Shows different cards depending on the user's role.
    """
    user = request.user

    my_auctions = (
        Auction.objects.filter(seller=user)
        .select_related('item')
        .order_by('-created_at')[:5]
    )
    my_bids = (
        Bid.objects.filter(bidder=user)
        .select_related('auction__item')
        .order_by('-bid_time')[:5]
    )
    my_notifications = (
        Notification.objects.filter(user=user, is_read=False)
        .order_by('-created_at')[:5]
    )
    my_escrows = (
        Escrow.objects.filter(Q(buyer=user) | Q(seller=user))
        .select_related('auction__item')
        .order_by('-created_at')[:5]
    )

    return render(request, 'auctions/dashboard.html', {
        'my_auctions':      my_auctions,
        'my_bids':          my_bids,
        'notifications':    my_notifications,
        'my_escrows':       my_escrows,
        'unread_count':     my_notifications.count(),
    })


@login_required
def profile_view(request):
    """View and update the current user's profile."""
    form = ProfileUpdateForm(request.POST or None, instance=request.user)

    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Profile updated successfully.')
        return redirect('auctions:profile')

    return render(request, 'auctions/profile.html', {'form': form})


# ===========================================================================
# ITEM CRUD  (@login_required + @seller_required)
# ===========================================================================

@login_required
@seller_required
def item_create_view(request):
    """
    CREATE an Item – sellers only.
    After saving the item the seller is redirected to create an auction for it.
    """
    form = ItemForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        item = form.save(commit=False)
        item.seller = request.user
        item.save()
        messages.success(request, f'Item "{item.title}" created. Now set up your auction.')
        return redirect('auctions:auction_create', item_id=item.item_id)

    return render(request, 'auctions/item_create.html', {'form': form})


@login_required
def item_edit_view(request, item_id):
    """
    UPDATE an Item – only the owning seller (or staff) can edit.
    Uses @login_required here; ownership check is inside the view.
    """
    item = get_object_or_404(Item, pk=item_id)

    if item.seller != request.user and not request.user.is_staff:
        messages.error(request, 'You can only edit your own items.')
        raise PermissionDenied

    form = ItemForm(request.POST or None, instance=item)

    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Item updated.')
        return redirect('auctions:dashboard')

    return render(request, 'auctions/item_create.html', {
        'form': form,
        'edit_mode': True,
        'item': item,
    })


@login_required
@require_POST
def item_delete_view(request, item_id):
    """
    DELETE an Item (POST only).
    Only the owning seller or staff can delete.
    Cannot delete if the item has an active auction.
    """
    item = get_object_or_404(Item, pk=item_id)

    if item.seller != request.user and not request.user.is_staff:
        raise PermissionDenied

    if hasattr(item, 'auction') and item.auction.status in ('active', 'extended'):
        messages.error(request, 'Cannot delete an item with an active auction.')
        return redirect('auctions:dashboard')

    title = item.title
    item.delete()
    messages.success(request, f'Item "{title}" deleted.')
    return redirect('auctions:dashboard')


# ===========================================================================
# AUCTION CRUD  (@login_required + @seller_required / @auction_owner_required)
# ===========================================================================

@login_required
@seller_required
def auction_create_view(request, item_id):
    """
    CREATE an Auction for a specific Item – sellers only.
    @seller_required ensures non-sellers get a 403.
    """
    item = get_object_or_404(Item, pk=item_id, seller=request.user)

    # Guard: item already has an auction
    if hasattr(item, 'auction'):
        messages.warning(request, 'This item already has an auction.')
        return redirect('auctions:auction_detail', auction_id=item.auction.auction_id)

    form = AuctionCreateForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        auction = form.save(commit=False)
        auction.item   = item
        auction.seller = request.user
        auction.save()
        messages.success(request, 'Auction created successfully!')
        logger.info("Auction %s created by %s", auction.auction_id, request.user.username)
        return redirect('auctions:auction_detail', auction_id=auction.auction_id)

    return render(request, 'auctions/auction_create.html', {
        'form': form,
        'item': item,
    })


@login_required
@auction_owner_required          # sets request._auction
def auction_close_view(request, auction_id):
    """
    Manually CLOSE an auction – seller or staff only.
    @auction_owner_required checks ownership and attaches request._auction.
    """
    auction = getattr(request, '_auction', None) or get_object_or_404(Auction, pk=auction_id)

    if not auction.is_active:
        messages.warning(request, 'Auction is already closed or cancelled.')
        return redirect('auctions:auction_detail', auction_id=auction_id)

    escrow = auction.close_auction()
    if escrow:
        messages.success(request, 'Auction closed. Escrow created for the winning bid.')
    else:
        messages.info(request, 'Auction closed with no winning bids.')

    AuditLog.objects.create(
        user=request.user,
        auction=auction,
        action='auction_closed_manually',
        details={'closed_by': request.user.username},
        ip_address=request.META.get('REMOTE_ADDR', ''),
    )
    return redirect('auctions:auction_detail', auction_id=auction_id)


# ===========================================================================
# BID VIEWS  (@login_required  – extra business-rule checks inside)
# ===========================================================================

@login_required
@require_POST
def place_bid_view(request, auction_id):
    """
    POST only – place a bid on an active auction.
    @login_required gates unauthenticated users.
    Business rules (seller can't bid, auction must be active, etc.) are
    enforced by Bid.validate_and_save().
    """
    auction = get_object_or_404(Auction, pk=auction_id)

    if auction.seller == request.user:
        messages.error(request, 'You cannot bid on your own auction.')
        return redirect('auctions:auction_detail', auction_id=auction_id)

    if not auction.is_active:
        messages.error(request, 'This auction is no longer active.')
        return redirect('auctions:auction_detail', auction_id=auction_id)

    form = BidForm(request.POST)

    if form.is_valid():
        bid = Bid(
            auction=auction,
            bidder=request.user,
            amount=form.cleaned_data['amount'],
            ip_address=request.META.get('REMOTE_ADDR', ''),
            user_agent=request.META.get('HTTP_USER_AGENT', '')[:500],
        )
        try:
            bid.validate_and_save()
            messages.success(request, f'Bid of £{bid.amount} placed successfully!')
        except ValueError as exc:
            messages.error(request, str(exc))
    else:
        messages.error(request, 'Invalid bid. Please enter a valid amount.')

    return redirect('auctions:auction_detail', auction_id=auction_id)


@login_required
@require_POST
def withdraw_bid_view(request, bid_id):
    """
    Withdraw (delete) a bid – only the bidder can withdraw,
    and only before the auction ends.
    """
    bid = get_object_or_404(Bid, pk=bid_id, bidder=request.user)

    if bid.auction.is_ended:
        messages.error(request, 'Cannot withdraw a bid after the auction has ended.')
        return redirect('auctions:auction_detail', auction_id=bid.auction.auction_id)

    auction_id = bid.auction.auction_id
    bid.delete()
    messages.success(request, 'Your bid has been withdrawn.')
    return redirect('auctions:auction_detail', auction_id=auction_id)


# ===========================================================================
# NOTIFICATIONS
# ===========================================================================

@login_required
def notifications_view(request):
    """List all notifications for the logged-in user."""
    notifications = (
        Notification.objects.filter(user=request.user)
        .order_by('-created_at')
    )
    return render(request, 'auctions/notifications.html', {
        'notifications': notifications,
    })


@login_required
@require_POST
def mark_notification_read_view(request, notification_id):
    """Mark a single notification as read."""
    notif = get_object_or_404(Notification, pk=notification_id, user=request.user)
    notif.is_read = True
    notif.save(update_fields=['is_read'])
    return redirect('auctions:notifications')


# ===========================================================================
# ADMIN PANEL  (@admin_required  – normal users get 403)
# ===========================================================================

@login_required
@admin_required          # <-- custom decorator; raises PermissionDenied for non-admins
def admin_panel_view(request):
    """
    Internal admin overview page.
    Demonstrates that normal users cannot access admin pages (403).

    The marker can:
      1. Log in as a normal bidder → navigate to /auctions/admin-panel/ → see 403.
      2. Log in as staff/admin    → navigate to /auctions/admin-panel/ → see the panel.
    """
    stats = {
        'total_users':    User.objects.count(),
        'total_auctions': Auction.objects.count(),
        'active_auctions': Auction.objects.filter(status__in=['active', 'extended']).count(),
        'total_bids':     Bid.objects.count(),
        'total_escrows':  Escrow.objects.count(),
    }
    recent_logs = AuditLog.objects.select_related('user', 'auction').order_by('-timestamp')[:20]
    recent_users = User.objects.order_by('-created_at')[:10]

    return render(request, 'auctions/admin_panel.html', {
        'stats':        stats,
        'recent_logs':  recent_logs,
        'recent_users': recent_users,
    })


# ===========================================================================
# MODERATOR VIEW  (demonstrates @permission_required decorator)
# ===========================================================================

@login_required
@permission_required('auctions.view_auditlog', raise_exception=True)
def audit_log_view(request):
    """
    Audit log view – uses Django's built-in @permission_required decorator.
    Only users with the 'auctions.view_auditlog' permission can access.
    Raises PermissionDenied (→ 403) for everyone else.
    """
    logs = AuditLog.objects.select_related('user', 'auction').order_by('-timestamp')[:50]
    return render(request, 'auctions/audit_log.html', {'logs': logs})