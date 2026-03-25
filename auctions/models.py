# auctions/models.py

from django.db import models, transaction
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from decimal import Decimal
from datetime import timedelta
import logging

logger = logging.getLogger(__name__)


class CustomUserManager(BaseUserManager):
    """Custom user manager for authentication."""
    
    def create_user(self, email, username, password=None, **extra_fields):
        if not email:
            raise ValueError('Email is required')
        if not username:
            raise ValueError('Username is required')
        
        email = self.normalize_email(email)
        user = self.model(email=email, username=username, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user
    
    def create_superuser(self, email, username, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', 'admin')
        return self.create_user(email, username, password, **extra_fields)


class User(AbstractUser):
    """Extended user model with auction-specific roles and attributes.
    
    FIX: Added related_name to groups and user_permissions to avoid
    clashes with Django's auth.User model.
    """
    
    ROLE_CHOICES = [
        ('admin', 'Administrator'),
        ('seller', 'Seller'),
        ('bidder', 'Bidder'),
        ('moderator', 'Moderator'),
    ]
    
    # FIX #2: Added explicit user_id as primary key to match serializer expectations
    user_id = models.AutoField(primary_key=True)
    username = models.CharField(max_length=150, unique=True)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    bio = models.TextField(max_length=500, blank=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='bidder')
    
    # Ratings & Statistics
    rating = models.DecimalField(
        max_digits=3, decimal_places=2, 
        default=0, 
        validators=[MinValueValidator(0), MaxValueValidator(5)]
    )
    total_sales = models.IntegerField(default=0)
    total_purchases = models.IntegerField(default=0)
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # FIX: Override groups and user_permissions with custom related_name
    groups = models.ManyToManyField(
        'auth.Group',
        related_name='auction_users',
        blank=True,
        help_text='The groups this user belongs to. A user will get all permissions granted to each of their groups.',
        verbose_name='groups',
    )
    user_permissions = models.ManyToManyField(
        'auth.Permission',
        related_name='auction_users',
        blank=True,
        help_text='Specific permissions for this user.',
        verbose_name='user permissions',
    )
    
    objects = CustomUserManager()
    
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']
    
    class Meta:
        db_table = 'users'
        indexes = [
            models.Index(fields=['email']),
            models.Index(fields=['username']),
        ]
    
    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"
    
    @property
    def is_seller(self):
        return self.role == 'seller' or self.is_superuser
    
    @property
    def is_moderator(self):
        return self.role == 'moderator' or self.is_superuser


class Item(models.Model):
    """Physical item being auctioned."""
    
    CONDITION_CHOICES = [
        ('new', 'New'),
        ('like_new', 'Like New'),
        ('good', 'Good'),
        ('fair', 'Fair'),
    ]
    
    item_id = models.AutoField(primary_key=True)
    seller = models.ForeignKey(User, on_delete=models.CASCADE, related_name='items_for_sale')
    
    title = models.CharField(max_length=255)
    description = models.TextField()
    condition = models.CharField(max_length=20, choices=CONDITION_CHOICES)
    specifications = models.JSONField(null=True, blank=True)
    image_url = models.URLField(max_length=500, blank=True, null=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'items'
        indexes = [
            models.Index(fields=['seller']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        return f"{self.title} by {self.seller.username}"


class Auction(models.Model):
    """Core auction model with business logic."""
    
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('extended', 'Extended (Sniper Prevention)'),
        ('closed', 'Closed'),
        ('cancelled', 'Cancelled'),
    ]
    
    auction_id = models.AutoField(primary_key=True)
    item = models.OneToOneField(Item, on_delete=models.CASCADE, related_name='auction')
    seller = models.ForeignKey(User, on_delete=models.CASCADE, related_name='auctions_created')
    
    # Timing
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    
    # Pricing
    starting_price = models.DecimalField(max_digits=10, decimal_places=2)
    reserve_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    min_bid_increment = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('5.00'))
    
    # Metadata
    category = models.CharField(max_length=100, blank=True)
    view_count = models.IntegerField(default=0)
    extension_count = models.IntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'auctions'
        indexes = [
            models.Index(fields=['seller']),
            models.Index(fields=['status']),
            models.Index(fields=['end_time']),
        ]
    
    def __str__(self):
        return f"Auction {self.auction_id}: {self.item.title}"
    
    @property
    def is_active(self):
        """Check if auction is still active."""
        return self.status in ['active', 'extended'] and timezone.now() < self.end_time
    
    @property
    def is_ended(self):
        """Check if auction has ended."""
        return timezone.now() >= self.end_time
    
    @property
    def is_about_to_end(self):
        """Check if auction ends within 5 minutes (sniper detection)."""
        time_remaining = self.end_time - timezone.now()
        return timedelta(0) < time_remaining <= timedelta(minutes=5)
    
    @property
    def time_remaining(self):
        """Get time remaining before auction ends."""
        return self.end_time - timezone.now()
    
    def get_current_highest_bid(self):
        """Return (amount, bidder) tuple for highest bid."""
        highest_bid = self.bids.filter(is_winning_bid=True).first()
        if highest_bid:
            return (highest_bid.amount, highest_bid.bidder)
        return (self.starting_price, None)
    
    def get_minimum_next_bid(self):
        """Calculate minimum next valid bid amount."""
        current_amount, _ = self.get_current_highest_bid()
        return current_amount + self.min_bid_increment
    
    def extend_auction(self, minutes=5, reason='Sniper prevention'):
        """Extend auction by specified minutes if conditions met."""
        if not self.is_about_to_end:
            return False
        
        self.end_time = timezone.now() + timedelta(minutes=minutes)
        self.status = 'extended'
        self.extension_count += 1
        self.save()
        
        # Create extension record
        AuctionExtension.objects.create(
            auction=self,
            minutes_extended=minutes,
            new_end_time=self.end_time,
            reason=reason
        )
        
        logger.info(f"Auction {self.auction_id} extended by {minutes} minutes - Reason: {reason}")
        return True
    
    @transaction.atomic
    def close_auction(self):
        """Close auction and create escrow if winning bid exists."""
        if self.status == 'closed':
            return None
        
        self.status = 'closed'
        self.save()
        
        # FIX #6: Changed > to >= to allow bids equal to starting price
        highest_amount, highest_bidder = self.get_current_highest_bid()
        
        if highest_bidder and highest_amount >= self.starting_price:
            # Create escrow for transaction
            escrow = Escrow.objects.create(
                auction=self,
                seller=self.seller,
                buyer=highest_bidder,
                amount=highest_amount,
                status='pending'
            )
            logger.info(f"Auction {self.auction_id} closed - Escrow {escrow.escrow_id} created")
            return escrow
        
        logger.info(f"Auction {self.auction_id} closed - No winning bid")
        return None


class Bid(models.Model):
    """Individual bid on an auction."""
    
    bid_id = models.AutoField(primary_key=True)
    auction = models.ForeignKey(Auction, on_delete=models.CASCADE, related_name='bids')
    bidder = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bids_placed')
    
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    is_winning_bid = models.BooleanField(default=False)
    
    bid_time = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField()
    user_agent = models.TextField(blank=True)
    
    class Meta:
        db_table = 'bids'
        indexes = [
            models.Index(fields=['auction']),
            models.Index(fields=['bidder']),
            models.Index(fields=['is_winning_bid']),
        ]
        ordering = ['-bid_time']
    
    def __str__(self):
        return f"Bid {self.bid_id}: ${self.amount} by {self.bidder.username}"
    
    def validate_and_save(self):
        """Validate bid and save if valid."""
        # Prevent seller from bidding
        if self.bidder == self.auction.seller:
            raise ValueError("Seller cannot bid on their own auction")
        
        # Auction must be active
        if not self.auction.is_active:
            raise ValueError("Auction is not active")
        
        # Minimum bid validation
        minimum_bid = self.auction.get_minimum_next_bid()
        if self.amount < minimum_bid:
            raise ValueError(f"Minimum bid required: ${minimum_bid}")
        
        # Reserve price check (if set)
        if self.auction.reserve_price and self.amount < self.auction.reserve_price:
            raise ValueError(f"Bid must meet reserve price: ${self.auction.reserve_price}")
        
        # Save the bid
        self.save()
        
        # Update winning bid status
        old_winning = self.auction.bids.filter(is_winning_bid=True).exclude(bid_id=self.bid_id).first()
        if old_winning:
            old_winning.is_winning_bid = False
            old_winning.save()
        
        # Mark this as winning bid
        self.is_winning_bid = True
        self.save()
        
        # Sniper detection: Extend if bid placed near end
        if self.auction.is_about_to_end:
            self.auction.extend_auction(minutes=5, reason=f'Sniper bid placed at {self.bid_time}')
        
        # FIX #9: Call notify_outbid task
        from .celery_tasks import notify_outbid
        notify_outbid.delay(self.bid_id)
        
        logger.info(f"Bid {self.bid_id} validated and saved - Amount: ${self.amount}")


class AuctionExtension(models.Model):
    """Track auction extensions (sniper prevention)."""
    
    extension_id = models.AutoField(primary_key=True)
    auction = models.ForeignKey(Auction, on_delete=models.CASCADE, related_name='extensions')
    
    minutes_extended = models.IntegerField()
    new_end_time = models.DateTimeField()
    reason = models.TextField()
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'auction_extensions'
        indexes = [
            models.Index(fields=['auction']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        return f"Extension {self.extension_id}: Auction {self.auction.auction_id} +{self.minutes_extended}min"


class Escrow(models.Model):
    """Payment holding model for secure transactions."""
    
    STATUS_CHOICES = [
        ('pending', 'Pending Payment'),
        ('held', 'Funds Held'),
        ('released', 'Released to Seller'),
        ('refunded', 'Refunded to Buyer'),
        ('disputed', 'Disputed'),
    ]
    
    escrow_id = models.AutoField(primary_key=True)
    auction = models.OneToOneField(Auction, on_delete=models.CASCADE, related_name='escrow')
    seller = models.ForeignKey(User, on_delete=models.CASCADE, related_name='escrows_as_seller')
    buyer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='escrows_as_buyer')
    
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    created_at = models.DateTimeField(auto_now_add=True)
    released_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'escrows'
        indexes = [
            models.Index(fields=['seller']),
            models.Index(fields=['buyer']),
            models.Index(fields=['status']),
        ]
    
    def __str__(self):
        return f"Escrow {self.escrow_id}: ${self.amount} ({self.status})"
    
    @transaction.atomic
    def release_to_seller(self):
        """Release funds from escrow to seller."""
        if self.status == 'released':
            return
        
        self.status = 'released'
        self.released_at = timezone.now()
        self.save()
        
        # Create notification
        Notification.objects.create(
            user=self.seller,
            auction=self.auction,
            type='payment_received',
            message=f"Payment of ${self.amount} released from escrow for {self.auction.item.title}"
        )
        
        logger.info(f"Escrow {self.escrow_id} released to seller {self.seller.username}")
    
    @transaction.atomic
    def refund_to_buyer(self):
        """Refund funds from escrow back to buyer."""
        if self.status == 'refunded':
            return
        
        self.status = 'refunded'
        self.save()
        
        # Create notification
        Notification.objects.create(
            user=self.buyer,
            auction=self.auction,
            type='refund_issued',
            message=f"Refund of ${self.amount} issued for {self.auction.item.title}"
        )
        
        logger.info(f"Escrow {self.escrow_id} refunded to buyer {self.buyer.username}")


class Payment(models.Model):
    """Track payment transactions."""
    
    METHOD_CHOICES = [
        ('credit_card', 'Credit Card'),
        ('paypal', 'PayPal'),
        ('bank_transfer', 'Bank Transfer'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('refunded', 'Refunded'),
    ]
    
    payment_id = models.AutoField(primary_key=True)
    escrow = models.ForeignKey(Escrow, on_delete=models.CASCADE, related_name='payments')
    
    transaction_id = models.CharField(max_length=100, unique=True, null=True, blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    method = models.CharField(max_length=20, choices=METHOD_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    error_message = models.TextField(blank=True, null=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'payments'
        indexes = [
            models.Index(fields=['escrow']),
            models.Index(fields=['status']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        return f"Payment {self.payment_id}: ${self.amount} ({self.status})"


class Notification(models.Model):
    """User notifications model."""
    
    TYPE_CHOICES = [
        ('auction_ending', 'Auction Ending Soon'),
        ('outbid', 'You Were Outbid'),
        ('auction_closed', 'Auction Closed'),
        ('payment_required', 'Payment Required'),
        ('payment_received', 'Payment Received'),
        ('refund_issued', 'Refund Issued'),
        ('item_shipped', 'Item Shipped'),
    ]
    
    notification_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    auction = models.ForeignKey(Auction, on_delete=models.CASCADE, related_name='notifications', null=True, blank=True)
    
    type = models.CharField(max_length=50, choices=TYPE_CHOICES)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'notifications'
        indexes = [
            models.Index(fields=['user']),
            models.Index(fields=['is_read']),
            models.Index(fields=['-created_at']),
        ]
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Notification {self.notification_id}: {self.type}"


class AuditLog(models.Model):
    """Immutable audit trail for critical operations."""
    
    ACTION_CHOICES = [
        ('create_auction', 'Create Auction'),
        ('place_bid', 'Place Bid'),
        ('withdraw_bid', 'Withdraw Bid'),
        ('close_auction', 'Close Auction'),
        ('payment_processed', 'Payment Processed'),
        ('escrow_released', 'Escrow Released'),
        ('escrow_refunded', 'Escrow Refunded'),  # FIX #4: Added missing action choice
        ('user_login', 'User Login'),
        ('permission_changed', 'Permission Changed'),
    ]
    
    audit_id = models.AutoField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='audit_logs')
    auction = models.ForeignKey(Auction, on_delete=models.SET_NULL, related_name='audit_logs', null=True, blank=True)
    
    action = models.CharField(max_length=50, choices=ACTION_CHOICES)
    details = models.JSONField()
    ip_address = models.GenericIPAddressField()
    user_agent = models.TextField(blank=True)
    
    timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'audit_logs'
        indexes = [
            models.Index(fields=['user']),
            models.Index(fields=['action']),
            models.Index(fields=['timestamp']),
        ]
        ordering = ['-timestamp']
    
    def __str__(self):
        return f"AuditLog {self.audit_id}: {self.user.username} - {self.action}"
    
    def save(self, *args, **kwargs):
        """Prevent updates to audit logs (append-only)."""
        if self.pk:
            raise ValueError("Audit logs cannot be modified after creation")
        super().save(*args, **kwargs)
