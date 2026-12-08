from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """Custom user so the model can be extended later without a painful migration."""
