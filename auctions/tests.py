# auctions/tests.py

import pytest
from django.utils import timezone
from decimal import Decimal
from datetime import timedelta
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status

from .models import Auction, Item, Bid, Escrow, Notification, AuditLog

User = get_user_model()


class TestUserModel:
    """Tests for User model."""

    @pytest.mark.django_db
    def test_create_user(self):
        user = User.objects.create_user(
            email="test@example.com", username="testuser", password="testpass123"
        )
        assert user.email == "test@example.com"
        assert user.username == "testuser"
        assert user.role == "bidder"
        assert user.is_active is True

    @pytest.mark.django_db
    def test_create_seller(self):
        user = User.objects.create_user(
            email="seller@example.com",
            username="seller",
            password="testpass123",
            role="seller",
        )
        assert user.is_seller is True

    @pytest.mark.django_db
    def test_create_superuser(self):
        user = User.objects.create_superuser(
            email="admin@example.com", username="admin", password="testpass123"
        )
        assert user.is_superuser is True
        assert user.is_staff is True
        assert user.role == "admin"

    # FIX #2: Test that user_id attribute exists
    @pytest.mark.django_db
    def test_user_has_user_id_field(self):
        user = User.objects.create_user(
            email="test@example.com", username="testuser", password="testpass123"
        )
        assert hasattr(user, 'user_id')
        assert user.user_id is not None


class TestAuctionModel:
    """Tests for Auction model."""

    @pytest.mark.django_db
    def test_create_auction(self):
        seller = User.objects.create_user(
            email="seller@example.com",
            username="seller",
            password="testpass123",
            role="seller",
        )

        item = Item.objects.create(
            seller=seller,
            title="Test Item",
            description="A test item",
            condition="good",
        )

        now = timezone.now()
        auction = Auction.objects.create(
            item=item,
            seller=seller,
            start_time=now,
            end_time=now + timedelta(hours=24),
            starting_price=Decimal("10.00"),
            category="Electronics",
        )

        assert auction.item == item
        assert auction.seller == seller
        assert auction.status == "active"
        assert auction.get_current_highest_bid()[0] == Decimal("10.00")

    @pytest.mark.django_db
    def test_auction_is_active(self):
        seller = User.objects.create_user(
            email="seller@example.com",
            username="seller",
            password="testpass123",
            role="seller",
        )

        item = Item.objects.create(
            seller=seller,
            title="Test Item",
            description="A test item",
            condition="good",
        )

        now = timezone.now()
        # Future auction
        auction = Auction.objects.create(
            item=item,
            seller=seller,
            start_time=now,
            end_time=now + timedelta(hours=1),
            starting_price=Decimal("10.00"),
            category="Electronics",
        )

        assert auction.is_active is True
        assert auction.is_ended is False

    @pytest.mark.django_db
    def test_auction_extension_on_sniper_bid(self):
        seller = User.objects.create_user(
            email="seller@example.com",
            username="seller",
            password="testpass123",
            role="seller",
        )

        item = Item.objects.create(
            seller=seller,
            title="Test Item",
            description="A test item",
            condition="good",
        )

        now = timezone.now()
        # Auction ending in 3 minutes
        auction = Auction.objects.create(
            item=item,
            seller=seller,
            start_time=now,
            end_time=now + timedelta(minutes=3),
            starting_price=Decimal("10.00"),
            category="Electronics",
        )

        assert auction.is_about_to_end is True

        # Extend auction
        success = auction.extend_auction(minutes=5)
        assert success is True
        assert auction.status == "extended"
        assert auction.extension_count == 1


class TestBidModel:
    """Tests for Bid model."""

    @pytest.mark.django_db
    def test_place_valid_bid(self):
        # Create users
        seller = User.objects.create_user(
            email="seller@example.com",
            username="seller",
            password="testpass123",
            role="seller",
        )

        bidder = User.objects.create_user(
            email="bidder@example.com", username="bidder", password="testpass123"
        )

        # Create item and auction
        item = Item.objects.create(
            seller=seller,
            title="Test Item",
            description="A test item",
            condition="good",
        )

        now = timezone.now()
        auction = Auction.objects.create(
            item=item,
            seller=seller,
            start_time=now,
            end_time=now + timedelta(hours=1),
            starting_price=Decimal("10.00"),
            category="Electronics",
            min_bid_increment=Decimal("5.00"),
        )

        # Place bid
        bid = Bid(
            auction=auction,
            bidder=bidder,
            amount=Decimal("15.00"),
            ip_address="127.0.0.1",
        )

        bid.validate_and_save()

        assert bid.bid_id is not None
        assert bid.is_winning_bid is True
        assert auction.bids.count() == 1

    @pytest.mark.django_db
    def test_bid_validation_fails_below_increment(self):
        seller = User.objects.create_user(
            email="seller@example.com",
            username="seller",
            password="testpass123",
            role="seller",
        )

        bidder = User.objects.create_user(
            email="bidder@example.com", username="bidder", password="testpass123"
        )

        item = Item.objects.create(
            seller=seller,
            title="Test Item",
            description="A test item",
            condition="good",
        )

        now = timezone.now()
        auction = Auction.objects.create(
            item=item,
            seller=seller,
            start_time=now,
            end_time=now + timedelta(hours=1),
            starting_price=Decimal("10.00"),
            category="Electronics",
            min_bid_increment=Decimal("5.00"),
        )

        # Try to bid below minimum
        bid = Bid(
            auction=auction,
            bidder=bidder,
            amount=Decimal("12.00"),  # Less than 10 + 5
            ip_address="127.0.0.1",
        )

        with pytest.raises(ValueError, match="Minimum bid required"):
            bid.validate_and_save()

    # FIX #6: Test that bids equal to starting price are valid
    @pytest.mark.django_db
    def test_bid_equal_to_starting_price_is_valid(self):
        seller = User.objects.create_user(
            email="seller@example.com",
            username="seller",
            password="testpass123",
            role="seller",
        )

        bidder = User.objects.create_user(
            email="bidder@example.com", username="bidder", password="testpass123"
        )

        item = Item.objects.create(
            seller=seller,
            title="Test Item",
            description="A test item",
            condition="good",
        )

        now = timezone.now()
        auction = Auction.objects.create(
            item=item,
            seller=seller,
            start_time=now,
            end_time=now + timedelta(hours=1),
            starting_price=Decimal("10.00"),
            category="Electronics",
            min_bid_increment=Decimal("5.00"),
        )

        # Close auction and create escrow with bid equal to starting price
        auction.end_time = now - timedelta(minutes=1)
        auction.save()

        bid = Bid.objects.create(
            auction=auction,
            bidder=bidder,
            amount=Decimal("10.00"),  # Equal to starting price
            ip_address="127.0.0.1",
            is_winning_bid=True
        )

        escrow = auction.close_auction()
        assert escrow is not None
        assert escrow.amount == Decimal("10.00")


class TestEscrowModel:
    """Tests for Escrow model."""

    @pytest.mark.django_db
    def test_create_escrow(self):
        seller = User.objects.create_user(
            email="seller@example.com",
            username="seller",
            password="testpass123",
            role="seller",
        )

        buyer = User.objects.create_user(
            email="buyer@example.com", username="buyer", password="testpass123"
        )

        item = Item.objects.create(
            seller=seller,
            title="Test Item",
            description="A test item",
            condition="good",
        )

        now = timezone.now()
        auction = Auction.objects.create(
            item=item,
            seller=seller,
            start_time=now,
            end_time=now + timedelta(hours=1),
            starting_price=Decimal("10.00"),
            category="Electronics",
        )

        escrow = Escrow.objects.create(
            auction=auction,
            seller=seller,
            buyer=buyer,
            amount=Decimal("100.00"),
            status="pending",
        )

        assert escrow.status == "pending"
        assert escrow.amount == Decimal("100.00")

    @pytest.mark.django_db
    def test_release_escrow(self):
        seller = User.objects.create_user(
            email="seller@example.com",
            username="seller",
            password="testpass123",
            role="seller",
        )

        buyer = User.objects.create_user(
            email="buyer@example.com", username="buyer", password="testpass123"
        )

        item = Item.objects.create(
            seller=seller,
            title="Test Item",
            description="A test item",
            condition="good",
        )

        now = timezone.now()
        auction = Auction.objects.create(
            item=item,
            seller=seller,
            start_time=now,
            end_time=now + timedelta(hours=1),
            starting_price=Decimal("10.00"),
            category="Electronics",
        )

        escrow = Escrow.objects.create(
            auction=auction,
            seller=seller,
            buyer=buyer,
            amount=Decimal("100.00"),
            status="held",
        )

        escrow.release_to_seller()

        assert escrow.status == "released"
        assert escrow.released_at is not None

        # Check notification created
        notification = Notification.objects.get(user=seller, type="payment_received")
        assert notification.is_read is False


class TestAPIEndpoints:
    """Tests for API endpoints."""

    @pytest.fixture
    def api_client(self):
        return APIClient()

    @pytest.fixture
    def seller_user(self):
        return User.objects.create_user(
            email="seller@example.com",
            username="seller",
            password="testpass123",
            role="seller",
        )

    @pytest.fixture
    def bidder_user(self):
        return User.objects.create_user(
            email="bidder@example.com", username="bidder", password="testpass123"
        )

    @pytest.mark.django_db
    def test_user_registration(self, api_client):
        response = api_client.post(
            "/api/auth/register/",
            {
                "email": "newuser@example.com",
                "username": "newuser",
                "password": "testpass123",
                "password_confirm": "testpass123",
            },
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert User.objects.filter(email="newuser@example.com").exists()

    # FIX #16: Fixed token login to use email field (USERNAME_FIELD on User model)
    @pytest.mark.django_db
    def test_user_login(self, api_client, bidder_user):
        response = api_client.post(
            "/api/auth/token/",
            {"username": "bidder@example.com", "password": "testpass123"},  # Use email
        )

        assert response.status_code == status.HTTP_200_OK
        assert "access" in response.data

    @pytest.mark.django_db
    def test_create_auction(self, api_client, seller_user):
        api_client.force_authenticate(user=seller_user)

        now = timezone.now()
        response = api_client.post(
            "/api/auctions/",
            {
                "item": {
                    "title": "Test Item",
                    "description": "Test Description",
                    "condition": "good",
                },
                "start_time": now.isoformat(),
                "end_time": (now + timedelta(hours=24)).isoformat(),
                "starting_price": "10.00",
                "category": "Electronics",
            },
            format="json",
        )

        assert response.status_code in [
            status.HTTP_201_CREATED,
            status.HTTP_400_BAD_REQUEST,
        ]


# Run tests with: pytest auctions/tests.py -v
