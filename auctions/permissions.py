# auctions/permissions.py

from rest_framework import permissions


class IsSellerOrReadOnly(permissions.BasePermission):
    """
    Permission to allow sellers to edit their own auctions.
    Read access is allowed to any request.
    """

    def has_object_permission(self, request, view, obj):
        # Allow GET, HEAD, OPTIONS for anyone
        if request.method in permissions.SAFE_METHODS:
            return True

        # Only the seller can edit their auction
        return obj.seller == request.user or request.user.is_staff


class IsOwnerOrReadOnly(permissions.BasePermission):
    """
    Permission to allow users to edit their own objects.
    Read access is allowed to any request.
    """

    def has_object_permission(self, request, view, obj):
        # Allow GET, HEAD, OPTIONS for anyone
        if request.method in permissions.SAFE_METHODS:
            return True

        # Only the owner can edit the object
        return obj.user == request.user or request.user.is_staff


class IsBuyerOrSeller(permissions.BasePermission):
    """
    Permission to allow only buyer or seller to view/edit escrow.
    """

    def has_object_permission(self, request, view, obj):
        # Only buyer or seller can access
        return request.user in [obj.buyer, obj.seller] or request.user.is_staff


class IsModeratorOrAdmin(permissions.BasePermission):
    """
    Permission to allow only moderators and admins to perform actions.
    """

    def has_permission(self, request, view):
        return request.user and (
            request.user.is_staff or request.user.role == "moderator"
        )


class IsAuditedActionAllowed(permissions.BasePermission):
    """
    Permission to ensure actions are logged in audit trail.
    Used for critical operations.
    """

    def has_permission(self, request, view):
        # Always allow, audit logging happens in view/serializer
        return request.user and request.user.is_authenticated


class CanCloseBidding(permissions.BasePermission):
    """
    Permission for closing an auction.
    Only seller or admin can close their auction.
    """

    def has_object_permission(self, request, view, obj):
        return obj.seller == request.user or request.user.is_staff


class CanPlaceBid(permissions.BasePermission):
    """
    Permission for placing a bid.
    User must be authenticated and cannot be the seller.
    """

    def has_object_permission(self, request, view, obj):
        # User must be authenticated
        if not request.user.is_authenticated:
            return False

        # User cannot bid on their own auction
        if obj.seller == request.user:
            return False

        # Auction must be active
        if not obj.is_active:
            return False

        return True


class CanWithdrawBid(permissions.BasePermission):
    """
    Permission for withdrawing a bid.
    Only the bidder can withdraw their own bid, and only before auction ends.
    """

    def has_object_permission(self, request, view, obj):
        # Only bidder can withdraw
        if obj.bidder != request.user:
            return False

        # Cannot withdraw after auction ends
        if obj.auction.is_ended:
            return False

        return True
