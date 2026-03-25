# auctions/admin.py

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import (
    User, Item, Auction, Bid, AuctionExtension,
    Escrow, Payment, Notification, AuditLog
)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Custom User model admin."""
    
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Personal info', {'fields': ('first_name', 'last_name', 'username', 'phone', 'address', 'bio')}),
        ('Roles & Ratings', {'fields': ('role', 'rating', 'total_sales', 'total_purchases')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Important dates', {'fields': ('last_login', 'date_joined', 'created_at', 'updated_at')}),
    )
    
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'username', 'password1', 'password2'),
        }),
    )
    
    list_display = ('email', 'username', 'role', 'is_staff', 'rating', 'created_at')
    list_filter = ('role', 'is_staff', 'is_superuser', 'is_active', 'created_at')
    search_fields = ('email', 'username', 'first_name', 'last_name')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at', 'date_joined', 'last_login')


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    """Item model admin."""
    
    list_display = ('title', 'seller', 'condition', 'created_at')
    list_filter = ('condition', 'created_at', 'seller')
    search_fields = ('title', 'description', 'seller__username')
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        ('Basic Info', {'fields': ('seller', 'title', 'description', 'condition')}),
        ('Additional Info', {'fields': ('specifications', 'image_url')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at'), 'classes': ('collapse',)}),
    )


@admin.register(Auction)
class AuctionAdmin(admin.ModelAdmin):
    """Auction model admin."""
    
    list_display = ('auction_id', 'item', 'seller', 'status', 'end_time', 'view_count')
    list_filter = ('status', 'category', 'start_time', 'end_time')
    search_fields = ('item__title', 'seller__username')
    readonly_fields = ('created_at', 'updated_at', 'view_count', 'extension_count')
    
    fieldsets = (
        ('Auction Details', {'fields': ('item', 'seller', 'status', 'category')}),
        ('Timing', {'fields': ('start_time', 'end_time')}),
        ('Pricing', {'fields': ('starting_price', 'reserve_price', 'min_bid_increment')}),
        ('Statistics', {'fields': ('view_count', 'extension_count'), 'classes': ('collapse',)}),
        ('Timestamps', {'fields': ('created_at', 'updated_at'), 'classes': ('collapse',)}),
    )


@admin.register(Bid)
class BidAdmin(admin.ModelAdmin):
    """Bid model admin."""
    
    list_display = ('bid_id', 'auction', 'bidder', 'amount', 'is_winning_bid', 'bid_time')
    list_filter = ('is_winning_bid', 'bid_time', 'auction__status')
    search_fields = ('bidder__username', 'auction__item__title')
    readonly_fields = ('bid_time', 'ip_address')
    
    fieldsets = (
        ('Bid Info', {'fields': ('auction', 'bidder', 'amount', 'is_winning_bid')}),
        ('Tracking', {'fields': ('ip_address', 'user_agent'), 'classes': ('collapse',)}),
        ('Timestamp', {'fields': ('bid_time',), 'classes': ('collapse',)}),
    )


@admin.register(AuctionExtension)
class AuctionExtensionAdmin(admin.ModelAdmin):
    """Auction Extension model admin."""
    
    list_display = ('extension_id', 'auction', 'minutes_extended', 'new_end_time', 'created_at')
    list_filter = ('created_at', 'auction')
    search_fields = ('auction__item__title', 'reason')
    readonly_fields = ('created_at',)


@admin.register(Escrow)
class EscrowAdmin(admin.ModelAdmin):
    """Escrow model admin."""
    
    list_display = ('escrow_id', 'auction', 'seller', 'buyer', 'amount', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('seller__username', 'buyer__username', 'auction__item__title')
    readonly_fields = ('created_at', 'released_at')
    
    fieldsets = (
        ('Transaction', {'fields': ('auction', 'seller', 'buyer', 'amount')}),
        ('Status', {'fields': ('status', 'released_at')}),
        ('Timestamp', {'fields': ('created_at',)}),
    )


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    """Payment model admin."""
    
    list_display = ('payment_id', 'escrow', 'amount', 'method', 'status', 'created_at')
    list_filter = ('status', 'method', 'created_at')
    search_fields = ('escrow__auction__item__title', 'transaction_id')
    readonly_fields = ('created_at', 'processed_at')
    
    fieldsets = (
        ('Payment Info', {'fields': ('escrow', 'amount', 'method', 'transaction_id')}),
        ('Status', {'fields': ('status', 'error_message')}),
        ('Timestamps', {'fields': ('created_at', 'processed_at')}),
    )


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    """Notification model admin."""
    
    list_display = ('notification_id', 'user', 'type', 'is_read', 'created_at')
    list_filter = ('type', 'is_read', 'created_at')
    search_fields = ('user__username', 'message')
    readonly_fields = ('created_at',)
    
    fieldsets = (
        ('Notification', {'fields': ('user', 'type', 'message')}),
        ('Status', {'fields': ('is_read',)}),
        ('Auction Reference', {'fields': ('auction',), 'classes': ('collapse',)}),
        ('Timestamp', {'fields': ('created_at',)}),
    )


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Audit Log model admin (read-only)."""
    
    list_display = ('audit_id', 'user', 'action', 'timestamp')
    list_filter = ('action', 'timestamp')
    search_fields = ('user__username', 'action')
    readonly_fields = ('audit_id', 'user', 'auction', 'action', 'details', 'ip_address', 'user_agent', 'timestamp')
    
    fieldsets = (
        ('Audit Info', {'fields': ('audit_id', 'user', 'action')}),
        ('Details', {'fields': ('auction', 'details')}),
        ('Tracking', {'fields': ('ip_address', 'user_agent')}),
        ('Timestamp', {'fields': ('timestamp',)}),
    )
    
    def has_add_permission(self, request):
        return False
    
    def has_delete_permission(self, request, obj=None):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False
