import pyotp
from django.core.exceptions import ValidationError

from .models import UserTwoFactorAuthData


def user_two_factor_auth_data_create(*, user) -> UserTwoFactorAuthData:
    if UserTwoFactorAuthData.objects.filter(user=user).first() is not None:
        raise ValidationError("У вас уже есть двухфакторная аутентификация")

    two_factor_auth_data = UserTwoFactorAuthData.objects.create(user=user, otp_secret=pyotp.random_base32())

    return two_factor_auth_data
