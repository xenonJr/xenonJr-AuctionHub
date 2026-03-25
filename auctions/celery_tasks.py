# auctions/celery_tasks.py

from celery import shared_task
from django.utils import timezone
from django.core.mail import send_mail
from django.template.loader import render_to_string
from .models import Auction, Bid, Escrow, Notification, AuditLog, User
import logging

logger = logging.getLogger(__name__)


# ==================== AUCTION MANAGEMENT TASKS ====================


@shared_task(bind=True, max_retries=3)
def close_auctions_auto(self):
    """
    Celery task: Close all auctions past their end time.
    Run every 5 minutes via Beat scheduler.
    """
    try:
        now = timezone.now()

        # Find all active/extended auctions that should be closed
        expired_auctions = Auction.objects.filter(
            status__in=["active", "extended"], end_time__lte=now
        )

        closed_count = 0
        for auction in expired_auctions:
            try:
                escrow = auction.close_auction()
                closed_count += 1

                # Notify winning bidder
                if escrow:
                    notify_winner.delay(escrow.escrow_id)
                else:
                    # No winning bid - notify seller
                    notify_no_bids.delay(auction.auction_id)

            except Exception as e:
                logger.error(f"Error closing auction {auction.auction_id}: {str(e)}")
                continue

        logger.info(f"Closed {closed_count} auctions")
        return {"closed_auctions": closed_count, "timestamp": str(now)}

    except Exception as exc:
        logger.error(f"Task close_auctions_auto failed: {str(exc)}")
        raise self.retry(exc=exc, countdown=60)


@shared_task
def send_auction_ending_reminders():
    """
    Celery task: Send notifications to watchers 24 hours before auction ends.
    Run every hour via Beat scheduler.
    """
    now = timezone.now()
    in_24_hours = now + timezone.timedelta(hours=24)
    window_start = in_24_hours - timezone.timedelta(minutes=65)
    window_end = in_24_hours - timezone.timedelta(minutes=55)

    # Find auctions ending in ~24 hours
    upcoming_auctions = Auction.objects.filter(
        status__in=["active", "extended"], end_time__range=[window_start, window_end]
    )

    notif_count = 0
    for auction in upcoming_auctions:
        try:
            # Get all bidders on this auction
            bidders = User.objects.filter(bids_placed__auction=auction).distinct()

            for bidder in bidders:
                # Check if already notified
                existing = Notification.objects.filter(
                    user=bidder, auction=auction, type="auction_ending"
                ).exists()

                if not existing:
                    Notification.objects.create(
                        user=bidder,
                        auction=auction,
                        type="auction_ending",
                        message=f"Auction ending soon: {auction.item.title}",
                    )
                    notif_count += 1

        except Exception as e:
            logger.error(f"Error notifying for auction {auction.auction_id}: {str(e)}")
            continue

    logger.info(f"Sent {notif_count} auction ending reminders")
    return {"notifications_sent": notif_count}


# ==================== NOTIFICATION TASKS ====================


@shared_task
def notify_winner(escrow_id):
    """
    Celery task: Notify winning bidder that they won and need to pay.
    """
    try:
        escrow = Escrow.objects.get(escrow_id=escrow_id)

        Notification.objects.create(
            user=escrow.buyer,
            auction=escrow.auction,
            type="payment_required",
            message=f"Congratulations! You won {escrow.auction.item.title}. Please complete payment.",
        )

        # Send email
        send_winner_email.delay(escrow.buyer.user_id, escrow.auction.auction_id)

        logger.info(f"Winner notification sent for escrow {escrow_id}")

    except Escrow.DoesNotExist:
        logger.error(f"Escrow {escrow_id} not found")


@shared_task
def notify_no_bids(auction_id):
    """
    Celery task: Notify seller that auction closed with no bids.
    """
    try:
        auction = Auction.objects.get(auction_id=auction_id)

        Notification.objects.create(
            user=auction.seller,
            auction=auction,
            type="auction_closed",
            message=f"Your auction for {auction.item.title} closed with no bids.",
        )

        logger.info(f"No-bids notification sent for auction {auction_id}")

    except Auction.DoesNotExist:
        logger.error(f"Auction {auction_id} not found")


@shared_task
def notify_outbid(bid_id):
    """
    Celery task: Notify user that they were outbid.
    FIX #9: This task is now called from Bid.validate_and_save()
    """
    try:
        bid = Bid.objects.get(bid_id=bid_id)
        previous_bids = bid.auction.bids.filter(is_winning_bid=False).order_by(
            "-amount"
        )

        for prev_bid in previous_bids[:1]:  # Notify highest previous bidder
            if prev_bid.bidder != bid.bidder:
                Notification.objects.create(
                    user=prev_bid.bidder,
                    auction=bid.auction,
                    type="outbid",
                    message=f"You were outbid on {bid.auction.item.title}",
                )
                logger.info(f"Outbid notification sent to {prev_bid.bidder.username}")

    except Bid.DoesNotExist:
        logger.error(f"Bid {bid_id} not found")


# ==================== EMAIL TASKS ====================


@shared_task
def send_winner_email(user_id, auction_id):
    """
    Celery task: Send email to winner with auction details and payment link.
    """
    try:
        user = User.objects.get(user_id=user_id)
        auction = Auction.objects.get(auction_id=auction_id)
        escrow = Escrow.objects.get(auction=auction)

        context = {
            "winner_name": user.first_name or user.username,
            "item_title": auction.item.title,
            "item_description": auction.item.description,
            "winning_bid": escrow.amount,
            "seller_username": auction.seller.username,
            "escrow_id": escrow.escrow_id,
            "auction_id": auction.auction_id,
        }

        html_message = render_to_string("emails/winner_notification.html", context)

        send_mail(
            subject=f"You won! {auction.item.title}",
            message=f"Congratulations! You won the auction for {auction.item.title}",
            from_email="noreply@auction.platform.com",
            recipient_list=[user.email],
            html_message=html_message,
            fail_silently=False,
        )

        logger.info(f"Winner email sent to {user.email}")

    except (User.DoesNotExist, Auction.DoesNotExist, Escrow.DoesNotExist) as e:
        logger.error(f"Error sending winner email: {str(e)}")


@shared_task
def send_seller_payment_email(escrow_id):
    """
    Celery task: Notify seller that payment has been received and is in escrow.
    """
    try:
        escrow = Escrow.objects.get(escrow_id=escrow_id)

        context = {
            "seller_name": escrow.seller.first_name or escrow.seller.username,
            "item_title": escrow.auction.item.title,
            "winning_bid": escrow.amount,
            "buyer_username": escrow.buyer.username,
            "escrow_id": escrow_id,
        }

        html_message = render_to_string(
            "emails/seller_payment_notification.html", context
        )

        send_mail(
            subject=f"Payment received for {escrow.auction.item.title}",
            message=f"Buyer has completed payment for your item.",
            from_email="noreply@auction.platform.com",
            recipient_list=[escrow.seller.email],
            html_message=html_message,
            fail_silently=False,
        )

        logger.info(f"Payment notification sent to seller {escrow.seller.email}")

    except Escrow.DoesNotExist:
        logger.error(f"Escrow {escrow_id} not found for email")


@shared_task
def send_bulk_emails(recipient_list, subject, template_name, context):
    """
    Celery task: Send bulk emails to multiple recipients.
    """
    try:
        html_message = render_to_string(template_name, context)

        for recipient in recipient_list:
            send_mail(
                subject=subject,
                message="",
                from_email="noreply@auction.platform.com",
                recipient_list=[recipient],
                html_message=html_message,
                fail_silently=False,
            )

        logger.info(f"Bulk emails sent to {len(recipient_list)} recipients")

    except Exception as e:
        logger.error(f"Error sending bulk emails: {str(e)}")


# ==================== PAYMENT TASKS ====================


@shared_task
def process_escrow_auto_release():
    """
    Celery task: Auto-release escrow funds to seller after 14 days if no dispute.
    Run daily via Beat scheduler.
    """
    try:
        fourteen_days_ago = timezone.now() - timezone.timedelta(days=14)

        # Find old escrows still in 'held' status with no activity
        old_escrows = Escrow.objects.filter(
            status="held", created_at__lte=fourteen_days_ago
        )

        released_count = 0
        for escrow in old_escrows:
            try:
                escrow.release_to_seller()
                released_count += 1
            except Exception as e:
                logger.error(
                    f"Error auto-releasing escrow {escrow.escrow_id}: {str(e)}"
                )
                continue

        logger.info(f"Auto-released {released_count} escrows")
        return {"auto_released": released_count}

    except Exception as e:
        logger.error(f"Error in process_escrow_auto_release: {str(e)}")


# ==================== AUDIT & CLEANUP TASKS ====================


@shared_task
def cleanup_old_audit_logs():
    """
    Celery task: Archive/delete audit logs older than 1 year.
    Run monthly via Beat scheduler.
    """
    try:
        one_year_ago = timezone.now() - timezone.timedelta(days=365)
        old_logs = AuditLog.objects.filter(timestamp__lte=one_year_ago)

        count = old_logs.count()
        # In production, archive these to cold storage instead of deleting
        # old_logs.delete()

        logger.info(f"Found {count} audit logs to archive")
        return {"archived_logs": count}

    except Exception as e:
        logger.error(f"Error in cleanup_old_audit_logs: {str(e)}")


@shared_task
def generate_seller_monthly_report(seller_id):
    """
    Celery task: Generate monthly report for seller.
    """
    try:
        seller = User.objects.get(user_id=seller_id)
        now = timezone.now()
        month_start = now.replace(day=1)

        auctions = seller.auctions_created.filter(created_at__gte=month_start)

        closed_auctions = auctions.filter(status="closed")
        total_revenue = sum(
            escrow.amount
            for escrow in Escrow.objects.filter(
                auction__in=closed_auctions, status="released"
            )
        )

        report = {
            "seller": seller.username,
            "month": now.strftime("%Y-%m"),
            "total_auctions": auctions.count(),
            "closed_auctions": closed_auctions.count(),
            "total_revenue": total_revenue,
        }

        logger.info(f"Report generated for seller {seller.username}: {report}")
        return report

    except User.DoesNotExist:
        logger.error(f"Seller {seller_id} not found")


# ==================== PERIODIC TASK DEFINITIONS ====================

"""
To use these tasks, add to Django settings.py:

CELERY_BEAT_SCHEDULE = {
    'close-auctions-every-5-minutes': {
        'task': 'auctions.celery_tasks.close_auctions_auto',
        'schedule': crontab(minute='*/5'),  # Every 5 minutes
    },
    'send-auction-reminders-hourly': {
        'task': 'auctions.celery_tasks.send_auction_ending_reminders',
        'schedule': crontab(minute=0),  # Every hour
    },
    'process-escrow-auto-release-daily': {
        'task': 'auctions.celery_tasks.process_escrow_auto_release',
        'schedule': crontab(hour=0, minute=0),  # Daily at midnight
    },
    'cleanup-audit-logs-monthly': {
        'task': 'auctions.celery_tasks.cleanup_old_audit_logs',
        'schedule': crontab(day_of_month=1, hour=2, minute=0),  # 1st of month at 2am
    },
}

FIX #7: Removed duplicate schedule from here - using settings.py instead
"""
