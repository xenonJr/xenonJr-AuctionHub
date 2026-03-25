# auctions/serializers.py

from rest_framework import serializers
from django.contrib.auth import authenticate
from django.utils import timezone  # FIX #3: Added missing timezone import
from .models import (
    User,
    Item,
    Auction,
    Bid,
    AuctionExtension,
    Escrow,
    Payment,
    Notification,
    AuditLog,
)
from decimal import Decimal

# ==================== USER SERIALIZERS ====================


class UserRegistrationSerializer(serializers.ModelSerializer):
    """Serializer for user registration."""

    password = serializers.CharField(write_only=True, min_length=8)
    password_confirm = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = [
            "email",
            "username",
            "password",
            "password_confirm",
            "first_name",
            "last_name",
        ]

    def validate(self, data):
        if data["password"] != data["password_confirm"]:
            raise serializers.ValidationError("Passwords do not match")
        return data

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        user = User.objects.create_user(**validated_data)
        return user


class UserLoginSerializer(serializers.Serializer):
    """Serializer for user login."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, data):
        user = authenticate(username=data["email"], password=data["password"])
        if not user:
            raise serializers.ValidationError("Invalid credentials")
        data["user"] = user
        return data


class UserProfileSerializer(serializers.ModelSerializer):
    """Serializer for user profile (read & update)."""

    auctions_count = serializers.SerializerMethodField()
    bids_count = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "user_id",
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
            "address",
            "bio",
            "role",
            "rating",
            "total_sales",
            "total_purchases",
            "auctions_count",
            "bids_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "user_id",
            "role",
            "rating",
            "total_sales",
            "total_purchases",
            "created_at",
            "updated_at",
        ]

    def get_auctions_count(self, obj):
        return obj.auctions_created.filter(status="closed").count()

    def get_bids_count(self, obj):
        return obj.bids_placed.count()


class UserPublicSerializer(serializers.ModelSerializer):
    """Serializer for public user information."""

    class Meta:
        model = User
        fields = ["user_id", "username", "rating", "total_sales", "created_at"]
        read_only_fields = ["user_id", "rating", "total_sales", "created_at"]


# ==================== ITEM SERIALIZERS ====================


class ItemSerializer(serializers.ModelSerializer):
    """Serializer for item details."""

    seller = UserPublicSerializer(read_only=True)

    class Meta:
        model = Item
        fields = [
            "item_id",
            "seller",
            "title",
            "description",
            "condition",
            "specifications",
            "image_url",
            "created_at",
        ]
        read_only_fields = ["item_id", "created_at"]


# ==================== BID SERIALIZERS ====================


class BidCreateSerializer(serializers.ModelSerializer):
    """Serializer for placing a bid."""

    class Meta:
        model = Bid
        fields = ["amount"]

    def validate_amount(self, value):
        if value <= Decimal("0"):
            raise serializers.ValidationError("Bid amount must be positive")
        return value


class BidDetailSerializer(serializers.ModelSerializer):
    """Serializer for bid details."""

    bidder = UserPublicSerializer(read_only=True)

    class Meta:
        model = Bid
        fields = ["bid_id", "amount", "bidder", "bid_time", "is_winning_bid"]
        read_only_fields = fields


class BidListSerializer(serializers.ModelSerializer):
    """Serializer for bid list (minimal info)."""

    bidder_username = serializers.CharField(source="bidder.username", read_only=True)

    class Meta:
        model = Bid
        fields = ["bid_id", "amount", "bidder_username", "bid_time"]
        read_only_fields = fields


# ==================== AUCTION SERIALIZERS ====================


class AuctionExtensionSerializer(serializers.ModelSerializer):
    """Serializer for auction extensions."""

    class Meta:
        model = AuctionExtension
        fields = [
            "extension_id",
            "minutes_extended",
            "new_end_time",
            "reason",
            "created_at",
        ]
        read_only_fields = fields


class AuctionCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating an auction."""

    class Meta:
        model = Auction
        fields = [
            "start_time",
            "end_time",
            "starting_price",
            "reserve_price",
            "category",
            "min_bid_increment",
        ]

    def validate(self, data):
        if data["start_time"] >= data["end_time"]:
            raise serializers.ValidationError("Start time must be before end time")
        if data["start_time"] < timezone.now():
            raise serializers.ValidationError("Start time cannot be in the past")
        return data


class AuctionDetailSerializer(serializers.ModelSerializer):
    """Serializer for auction details (full view)."""

    item = ItemSerializer(read_only=True)
    seller = UserPublicSerializer(read_only=True)
    current_highest_bid = serializers.SerializerMethodField()
    minimum_next_bid = serializers.SerializerMethodField()
    time_remaining = serializers.SerializerMethodField()
    extensions = AuctionExtensionSerializer(many=True, read_only=True)
    is_active = serializers.BooleanField(read_only=True)

    class Meta:
        model = Auction
        fields = [
            "auction_id",
            "item",
            "seller",
            "start_time",
            "end_time",
            "status",
            "starting_price",
            "reserve_price",
            "category",
            "min_bid_increment",
            "view_count",
            "extension_count",
            "current_highest_bid",
            "minimum_next_bid",
            "time_remaining",
            "is_active",
            "extensions",
            "created_at",
        ]
        read_only_fields = fields

    def get_current_highest_bid(self, obj):
        amount, bidder = obj.get_current_highest_bid()
        return {"amount": amount, "bidder": bidder.username if bidder else None}

    def get_minimum_next_bid(self, obj):
        return obj.get_minimum_next_bid()

    def get_time_remaining(self, obj):
        remaining = obj.time_remaining
        return remaining.total_seconds() if remaining else 0


class AuctionListSerializer(serializers.ModelSerializer):
    """Serializer for auction list (minimal info)."""

    item_title = serializers.CharField(source="item.title", read_only=True)
    seller_username = serializers.CharField(source="seller.username", read_only=True)
    current_price = serializers.SerializerMethodField()
    bids_count = serializers.SerializerMethodField()

    class Meta:
        model = Auction
        fields = [
            "auction_id",
            "item_title",
            "seller_username",
            "status",
            "starting_price",
            "current_price",
            "end_time",
            "bids_count",
            "category",
            "view_count",
        ]
        read_only_fields = fields

    def get_current_price(self, obj):
        amount, _ = obj.get_current_highest_bid()
        return amount

    def get_bids_count(self, obj):
        return obj.bids.count()


# ==================== ESCROW SERIALIZERS ====================


class EscrowDetailSerializer(serializers.ModelSerializer):
    """Serializer for escrow details."""

    auction_id = serializers.IntegerField(source="auction.auction_id", read_only=True)
    seller_username = serializers.CharField(source="seller.username", read_only=True)
    buyer_username = serializers.CharField(source="buyer.username", read_only=True)

    class Meta:
        model = Escrow
        fields = [
            "escrow_id",
            "auction_id",
            "seller_username",
            "buyer_username",
            "amount",
            "status",
            "created_at",
            "released_at",
        ]
        read_only_fields = fields


class EscrowUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating escrow status."""

    action = serializers.CharField(write_only=True, required=True)

    class Meta:
        model = Escrow
        # FIX #5: Removed non-existent 'notes' field
        fields = ["action"]

    def validate_action(self, value):
        if value not in ["release", "refund"]:
            raise serializers.ValidationError(
                "Invalid action. Use 'release' or 'refund'"
            )
        return value


# ==================== PAYMENT SERIALIZERS ====================


class PaymentCreateSerializer(serializers.ModelSerializer):
    """Serializer for initiating payment."""

    class Meta:
        model = Payment
        fields = ["escrow", "method"]


class PaymentDetailSerializer(serializers.ModelSerializer):
    """Serializer for payment details."""

    escrow_id = serializers.IntegerField(source="escrow.escrow_id", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "payment_id",
            "escrow_id",
            "transaction_id",
            "amount",
            "method",
            "status",
            "created_at",
            "processed_at",
            "error_message",
        ]
        read_only_fields = fields


# ==================== NOTIFICATION SERIALIZERS ====================


class NotificationSerializer(serializers.ModelSerializer):
    """Serializer for notifications."""

    auction_id = serializers.IntegerField(
        source="auction.auction_id", read_only=True, allow_null=True
    )
    auction_title = serializers.CharField(
        source="auction.item.title", read_only=True, allow_null=True
    )

    class Meta:
        model = Notification
        fields = [
            "notification_id",
            "auction_id",
            "auction_title",
            "type",
            "message",
            "is_read",
            "created_at",
        ]
        read_only_fields = ["notification_id", "is_read", "created_at"]


# ==================== AUDIT LOG SERIALIZERS ====================


class AuditLogSerializer(serializers.ModelSerializer):
    """Serializer for audit logs (admin only)."""

    user_username = serializers.CharField(source="user.username", read_only=True)
    auction_id = serializers.IntegerField(
        source="auction.auction_id", read_only=True, allow_null=True
    )

    class Meta:
        model = AuditLog
        fields = [
            "audit_id",
            "user_username",
            "auction_id",
            "action",
            "details",
            "ip_address",
            "timestamp",
        ]
        read_only_fields = fields
