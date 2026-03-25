# auctions/apps.py

from django.apps import AppConfig


class AuctionsConfig(AppConfig):
    """Configuration class for the auctions app."""
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'auctions'
    verbose_name = 'Auction Platform'
    
    def ready(self):
        """Import signals when the app is ready."""
        try:
            import auctions.signals  # noqa
        except ImportError:
            pass
