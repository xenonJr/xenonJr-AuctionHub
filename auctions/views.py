# auctions/views.py

from rest_framework import viewsets, status, permissions, pagination, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from django.db.models import Q
from django.utils import timezone
import logging

from .models import (
    User, Item, Auction, Bid, Escrow, Payment, 
    Notification, AuditLog, AuctionExtension
)
from .serializers import (
    UserRegistrationSerializer, UserProfileSerializer, 
    UserPublicSerializer,
    ItemSerializer,
    AuctionListSerializer, AuctionDetailSerializer, 
    AuctionCreateSerializer, AuctionExtensionSerializer,
    BidCreateSerializer, BidDetailSerializer, BidListSerializer,
    EscrowDetailSerializer, EscrowUpdateSerializer,
    PaymentCreateSerializer, PaymentDetailSerializer,
    NotificationSerializer,
    AuditLogSerializer
)
from .permissions import (
    IsSellerOrReadOnly, IsOwnerOrReadOnly, IsBuyerOrSeller,
    IsModeratorOrAdmin, CanPlaceBid, CanWithdrawBid
)

logger = logging.getLogger(__name__)


# ==================== PAGINATION ====================

class StandardPagination(pagination.PageNumberPagination):
    """Standard pagination for list views."""
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


# ==================== USER VIEWSETS ====================

class UserRegistrationView(viewsets.ViewSet):
    """User registration endpoint."""
    permission_classes = [permissions.AllowAny]
    
    def create(self, request):
        """Register a new user."""
        serializer = UserRegistrationSerializer(data=request.data)
        
        if serializer.is_valid():
            user = serializer.save()
            return Response(
                {'user_id': user.user_id, 'email': user.email, 'username': user.username},
                status=status.HTTP_201_CREATED
            )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UserProfileViewSet(viewsets.ViewSet):
    """User profile management endpoints."""
    permission_classes = [IsAuthenticated]
    
    def get_user(self, pk=None):
        """Get user or 404."""
        if pk:
            return get_object_or_404(User, pk=pk)
        return None
    
    @action(detail=False, methods=['get'])
    def me(self, request):
        """Get current user profile."""
        serializer = UserProfileSerializer(request.user)
        return Response(serializer.data)
    
    @action(detail=False, methods=['put', 'patch'])
    def update_profile(self, request):
        """Update current user profile."""
        serializer = UserProfileSerializer(
            request.user, 
            data=request.data, 
            partial=True
        )
        
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['get'])
    def my_auctions(self, request):
        """Get user's auctions."""
        auctions = Auction.objects.filter(seller=request.user).order_by('-created_at')
        paginator = StandardPagination()
        page = paginator.paginate_queryset(auctions, request)
        
        serializer = AuctionListSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def my_bids(self, request):
        """Get user's bids."""
        bids = Bid.objects.filter(bidder=request.user).order_by('-bid_time')
        paginator = StandardPagination()
        page = paginator.paginate_queryset(bids, request)
        
        serializer = BidListSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


# ==================== AUCTION VIEWSETS ====================

class AuctionViewSet(viewsets.ViewSet):
    """API endpoints for auctions."""
    permission_classes = [IsAuthenticated]
    pagination_class = StandardPagination
    
    def list(self, request):
        """List all auctions."""
        queryset = Auction.objects.all().select_related('item', 'seller')
        
        # Filtering
        status_filter = request.query_params.get('status')
        category = request.query_params.get('category')
        search = request.query_params.get('search')
        
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        if category:
            queryset = queryset.filter(category=category)
        if search:
            queryset = queryset.filter(
                Q(item__title__icontains=search) |
                Q(item__description__icontains=search)
            )
        
        # Ordering
        ordering = request.query_params.get('ordering', '-created_at')
        queryset = queryset.order_by(ordering)
        
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = AuctionListSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)
    
    def retrieve(self, request, pk=None):
        """Get auction details."""
        auction = get_object_or_404(Auction, auction_id=pk)
        serializer = AuctionDetailSerializer(auction)
        return Response(serializer.data)
    
    def create(self, request):
        """Create new auction."""
        serializer = AuctionCreateSerializer(data=request.data)
        
        if serializer.is_valid():
            # FIX #8: Improved item creation with proper validation
            item_data = request.data.get('item', {})
            
            # Validate item data
            if not item_data:
                return Response(
                    {'item': 'Item data is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            item_serializer = ItemSerializer(data=item_data)
            if not item_serializer.is_valid():
                return Response(
                    {'item': item_serializer.errors},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Create item with seller
            item = Item.objects.create(
                seller=request.user,
                title=item_data.get('title'),
                description=item_data.get('description'),
                condition=item_data.get('condition'),
                specifications=item_data.get('specifications')
            )
            
            # Create auction
            auction = Auction.objects.create(
                item=item,
                seller=request.user,
                start_time=serializer.validated_data['start_time'],
                end_time=serializer.validated_data['end_time'],
                starting_price=serializer.validated_data['starting_price'],
                reserve_price=serializer.validated_data.get('reserve_price'),
                category=serializer.validated_data.get('category'),
                min_bid_increment=serializer.validated_data.get('min_bid_increment', '5.00')
            )
            
            # Log audit
            AuditLog.objects.create(
                user=request.user,
                auction=auction,
                action='create_auction',
                details={'item_title': item.title},
                ip_address=self.get_client_ip(request)
            )
            
            response_serializer = AuctionDetailSerializer(auction)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['get'])
    def bids(self, request, pk=None):
        """Get bids for auction."""
        auction = get_object_or_404(Auction, auction_id=pk)
        bids = auction.bids.all().order_by('-bid_time')
        
        serializer = BidListSerializer(bids, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def current_bid(self, request, pk=None):
        """Get current highest bid for auction."""
        auction = get_object_or_404(Auction, auction_id=pk)
        amount, bidder = auction.get_current_highest_bid()
        
        return Response({
            'amount': amount,
            'bidder': bidder.username if bidder else None,
            'minimum_next_bid': auction.get_minimum_next_bid()
        })
    
    @action(detail=True, methods=['post'])
    def close(self, request, pk=None):
        """Close auction (seller only)."""
        auction = get_object_or_404(Auction, auction_id=pk)
        
        if auction.seller != request.user and not request.user.is_staff:
            return Response(
                {'error': 'Only seller or admin can close auction'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if auction.status == 'closed':
            return Response({'error': 'Auction already closed'})
        
        escrow = auction.close_auction()
        
        AuditLog.objects.create(
            user=request.user,
            auction=auction,
            action='close_auction',
            details={'escrow_created': escrow is not None},
            ip_address=self.get_client_ip(request)
        )
        
        return Response({'status': 'closed', 'escrow_id': escrow.escrow_id if escrow else None})
    
    @action(detail=True, methods=['get'])
    def extensions(self, request, pk=None):
        """Get auction extensions."""
        auction = get_object_or_404(Auction, auction_id=pk)
        extensions = auction.extensions.all().order_by('-created_at')
        
        serializer = AuctionExtensionSerializer(extensions, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def trending(self, request):
        """Get trending auctions (most viewed)."""
        auctions = Auction.objects.filter(
            status__in=['active', 'extended']
        ).order_by('-view_count')[:10]
        
        serializer = AuctionListSerializer(auctions, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def ending_soon(self, request):
        """Get auctions ending soon."""
        now = timezone.now()
        soon = now + timezone.timedelta(hours=24)
        
        auctions = Auction.objects.filter(
            status__in=['active', 'extended'],
            end_time__range=[now, soon]
        ).order_by('end_time')
        
        serializer = AuctionListSerializer(auctions, many=True)
        return Response(serializer.data)
    
    def get_client_ip(self, request):
        """Get client IP address."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


# ==================== BID VIEWSETS ====================

class BidViewSet(viewsets.ViewSet):
    """API endpoints for bidding."""
    permission_classes = [IsAuthenticated]
    
    @action(detail=False, methods=['post'])
    def place_bid(self, request, pk=None, auction_id=None):
        """Place a bid on an auction."""
        # FIX #8: Get auction_id from URL path or parameter
        if not auction_id:
            return Response(
                {'error': 'auction_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        auction = get_object_or_404(Auction, auction_id=auction_id)
        
        serializer = BidCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            bid = Bid(
                auction=auction,
                bidder=request.user,
                amount=serializer.validated_data['amount'],
                ip_address=self.get_client_ip(request),
                user_agent=request.META.get('HTTP_USER_AGENT', '')
            )
            
            bid.validate_and_save()
            
            # Log audit
            AuditLog.objects.create(
                user=request.user,
                auction=auction,
                action='place_bid',
                details={'bid_amount': str(bid.amount)},
                ip_address=self.get_client_ip(request)
            )
            
            response_serializer = BidDetailSerializer(bid)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)
        
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['get'])
    def my_bids(self, request):
        """Get user's bids."""
        bids = Bid.objects.filter(bidder=request.user).order_by('-bid_time')
        serializer = BidListSerializer(bids, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def withdraw(self, request, pk=None):
        """Withdraw a bid."""
        bid = get_object_or_404(Bid, bid_id=pk)
        
        if bid.bidder != request.user:
            return Response(
                {'error': 'Only bidder can withdraw'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        if bid.auction.is_ended:
            return Response(
                {'error': 'Cannot withdraw after auction ends'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        bid.delete()
        
        AuditLog.objects.create(
            user=request.user,
            auction=bid.auction,
            action='withdraw_bid',
            details={'bid_id': pk},
            ip_address=self.get_client_ip(request)
        )
        
        return Response({'status': 'withdrawn'})
    
    def get_client_ip(self, request):
        """Get client IP address."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


# ==================== ESCROW VIEWSETS ====================

class EscrowViewSet(viewsets.ViewSet):
    """API endpoints for escrow management."""
    permission_classes = [IsAuthenticated]
    
    def list(self, request):
        """List escrows."""
        escrows = Escrow.objects.filter(
            Q(buyer=request.user) | Q(seller=request.user)
        ).order_by('-created_at')
        
        paginator = StandardPagination()
        page = paginator.paginate_queryset(escrows, request)
        serializer = EscrowDetailSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)
    
    def retrieve(self, request, pk=None):
        """Get escrow details."""
        escrow = get_object_or_404(Escrow, escrow_id=pk)
        
        if request.user not in [escrow.buyer, escrow.seller] and not request.user.is_staff:
            return Response(
                {'error': 'No permission'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        serializer = EscrowDetailSerializer(escrow)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def release(self, request, pk=None):
        """Release escrow to seller."""
        escrow = get_object_or_404(Escrow, escrow_id=pk)
        
        if escrow.seller != request.user and not request.user.is_staff:
            return Response(
                {'error': 'Only seller or admin can release'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        escrow.release_to_seller()
        
        AuditLog.objects.create(
            user=request.user,
            auction=escrow.auction,
            action='escrow_released',
            details={'escrow_id': pk},
            ip_address=self.get_client_ip(request)
        )
        
        return Response({'status': 'released'})
    
    @action(detail=True, methods=['post'])
    def refund(self, request, pk=None):
        """Refund escrow to buyer."""
        escrow = get_object_or_404(Escrow, escrow_id=pk)
        
        if not request.user.is_staff:
            return Response(
                {'error': 'Admin only'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        escrow.refund_to_buyer()
        
        # FIX #4: Using correct action choice name
        AuditLog.objects.create(
            user=request.user,
            auction=escrow.auction,
            action='escrow_refunded',
            details={'escrow_id': pk},
            ip_address=self.get_client_ip(request)
        )
        
        return Response({'status': 'refunded'})
    
    @action(detail=False, methods=['get'])
    def my_escrows(self, request):
        """Get user's escrows."""
        escrows = Escrow.objects.filter(
            Q(buyer=request.user) | Q(seller=request.user)
        ).order_by('-created_at')
        
        serializer = EscrowDetailSerializer(escrows, many=True)
        return Response(serializer.data)
    
    def get_client_ip(self, request):
        """Get client IP address."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


# ==================== PAYMENT VIEWSETS ====================

class PaymentViewSet(viewsets.ViewSet):
    """API endpoints for payments."""
    permission_classes = [IsAuthenticated]
    
    def list(self, request):
        """List payments for user."""
        payments = Payment.objects.filter(
            escrow__buyer=request.user
        ).order_by('-created_at')
        
        serializer = PaymentDetailSerializer(payments, many=True)
        return Response(serializer.data)
    
    # FIX #13: Added missing create method for payment initiation
    def create(self, request):
        """Create/initiate a payment."""
        serializer = PaymentCreateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            escrow = Escrow.objects.get(escrow_id=serializer.validated_data['escrow'].escrow_id)
            
            # Only buyer can initiate payment
            if escrow.buyer != request.user and not request.user.is_staff:
                return Response(
                    {'error': 'Only buyer can initiate payment'},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            # Create payment
            payment = Payment.objects.create(
                escrow=escrow,
                amount=escrow.amount,
                method=serializer.validated_data['method'],
                status='pending'
            )
            
            # Log audit
            AuditLog.objects.create(
                user=request.user,
                auction=escrow.auction,
                action='payment_processed',
                details={'payment_id': payment.payment_id, 'method': payment.method},
                ip_address=self.get_client_ip(request)
            )
            
            response_serializer = PaymentDetailSerializer(payment)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)
        
        except Escrow.DoesNotExist:
            return Response(
                {'error': 'Escrow not found'},
                status=status.HTTP_404_NOT_FOUND
            )
    
    @action(detail=False, methods=['get'])
    def my_payments(self, request):
        """Get user's payments."""
        payments = Payment.objects.filter(
            escrow__buyer=request.user
        ).order_by('-created_at')
        
        serializer = PaymentDetailSerializer(payments, many=True)
        return Response(serializer.data)
    
    def get_client_ip(self, request):
        """Get client IP address."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


# ==================== NOTIFICATION VIEWSETS ====================

class NotificationViewSet(viewsets.ViewSet):
    """API endpoints for notifications."""
    permission_classes = [IsAuthenticated]
    
    @action(detail=False, methods=['get'])
    def list_notifications(self, request):
        """List user notifications."""
        is_read = request.query_params.get('is_read')
        notif_type = request.query_params.get('type')
        
        notifications = Notification.objects.filter(user=request.user)
        
        if is_read:
            notifications = notifications.filter(is_read=is_read.lower() == 'true')
        
        if notif_type:
            notifications = notifications.filter(type=notif_type)
        
        notifications = notifications.order_by('-created_at')
        
        paginator = StandardPagination()
        page = paginator.paginate_queryset(notifications, request)
        serializer = NotificationSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def mark_as_read(self, request, pk=None):
        """Mark notification as read."""
        notification = get_object_or_404(Notification, notification_id=pk)
        
        if notification.user != request.user:
            return Response(
                {'error': 'No permission'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        notification.is_read = True
        notification.save()
        
        return Response({'status': 'read'})
    
    @action(detail=False, methods=['post'])
    def mark_all_as_read(self, request):
        """Mark all notifications as read."""
        count = Notification.objects.filter(
            user=request.user,
            is_read=False
        ).update(is_read=True)
        
        return Response({'updated': count})
    
    @action(detail=False, methods=['get'])
    def unread_count(self, request):
        """Get unread notification count."""
        count = Notification.objects.filter(
            user=request.user,
            is_read=False
        ).count()
        
        return Response({'unread_count': count})


# ==================== AUDIT LOG VIEWSETS ====================

class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """API endpoints for audit logs (read-only, admin only)."""
    permission_classes = [IsAuthenticated, IsModeratorOrAdmin]
    pagination_class = StandardPagination
    
    def list(self, request):
        """List audit logs."""
        logs = AuditLog.objects.all().order_by('-timestamp')
        
        paginator = StandardPagination()
        page = paginator.paginate_queryset(logs, request)
        serializer = AuditLogSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)
    
    def retrieve(self, request, pk=None):
        """Get audit log details."""
        log = get_object_or_404(AuditLog, audit_id=pk)
        serializer = AuditLogSerializer(log)
        return Response(serializer.data)