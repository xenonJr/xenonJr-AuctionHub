# auctions/decorators.py
"""
Custom decorators that mirror Django's built-in @login_required and
@permission_required but are tailored to the auction platform's role system.

Usage examples
--------------
@login_required                          – redirect to login if not authenticated
@seller_required                         – user must have role == 'seller' or be admin
@moderator_required                      – role == 'moderator' or admin
@role_required('seller', 'moderator')    – any of the listed roles (or admin)
@admin_required                          – is_staff or role == 'admin'
"""

from functools import wraps
from django.contrib.auth.decorators import login_required  # re-export for convenience
from django.contrib import messages
from django.shortcuts import redirect
from django.core.exceptions import PermissionDenied


# ---- helpers -----------------------------------------------------------------

def _get_redirect_url(request):
    """Return the login URL with ?next= pointing back at the current page."""
    from django.conf import settings
    login_url = getattr(settings, 'LOGIN_URL', '/auctions/login/')
    return f"{login_url}?next={request.path}"


# ---- role-based decorators ---------------------------------------------------

def role_required(*roles):
    """
    Decorator: user must be authenticated AND have one of the given roles.
    Staff/admin users always pass through.

    @role_required('seller', 'moderator')
    def my_view(request): ...
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                messages.warning(request, 'Please log in to continue.')
                return redirect(_get_redirect_url(request))

            if request.user.is_staff or request.user.role in roles:
                return view_func(request, *args, **kwargs)

            # Authenticated but wrong role → 403
            messages.error(
                request,
                f"Access denied. Required role(s): {', '.join(roles)}."
            )
            raise PermissionDenied
        return _wrapped
    return decorator


def seller_required(view_func):
    """
    Decorator: user must be authenticated and have role == 'seller' (or be admin/staff).

    @seller_required
    def create_auction(request): ...
    """
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.warning(request, 'Please log in to continue.')
            return redirect(_get_redirect_url(request))

        if request.user.is_staff or request.user.role in ('seller', 'admin'):
            return view_func(request, *args, **kwargs)

        messages.error(request, 'Only sellers can perform this action.')
        raise PermissionDenied
    return _wrapped


def moderator_required(view_func):
    """
    Decorator: user must be authenticated and have role == 'moderator' or be admin/staff.

    @moderator_required
    def moderate_auction(request): ...
    """
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.warning(request, 'Please log in to continue.')
            return redirect(_get_redirect_url(request))

        if request.user.is_staff or request.user.role in ('moderator', 'admin'):
            return view_func(request, *args, **kwargs)

        messages.error(request, 'Moderator access required.')
        raise PermissionDenied
    return _wrapped


def admin_required(view_func):
    """
    Decorator: user must be is_staff OR role == 'admin'.
    Standard users and sellers attempting to reach admin pages will get a 403.

    @admin_required
    def admin_panel(request): ...
    """
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.warning(request, 'Please log in to continue.')
            return redirect(_get_redirect_url(request))

        if request.user.is_staff or request.user.role == 'admin':
            return view_func(request, *args, **kwargs)

        # Log the failed admin access attempt
        import logging
        logger = logging.getLogger(__name__)
        logger.warning(
            "Unauthorised admin access attempt by user '%s' (role=%s) to %s",
            request.user.username, request.user.role, request.path,
        )

        messages.error(
            request,
            'Access denied. You do not have permission to view the Admin panel.'
        )
        raise PermissionDenied   # renders 403.html
    return _wrapped


def auction_owner_required(view_func):
    """
    Decorator for auction-specific views.
    Passes through if the requesting user is the auction's seller OR is staff.
    Expects 'auction_id' or 'pk' in URL kwargs.

    @auction_owner_required
    def close_auction(request, auction_id): ...
    """
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.warning(request, 'Please log in to continue.')
            return redirect(_get_redirect_url(request))

        from .models import Auction
        from django.shortcuts import get_object_or_404

        pk = kwargs.get('auction_id') or kwargs.get('pk')
        auction = get_object_or_404(Auction, pk=pk)

        if request.user.is_staff or auction.seller == request.user:
            # Attach auction to request so the view doesn't have to re-query
            request._auction = auction
            return view_func(request, *args, **kwargs)

        messages.error(request, 'You are not the seller of this auction.')
        raise PermissionDenied
    return _wrapped