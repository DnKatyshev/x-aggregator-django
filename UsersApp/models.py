import hashlib
import uuid

import pyotp
import qrcode
import qrcode.image.svg
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import Group, Permission, PermissionsMixin
from django.db import models

from config import settings


class UserGroup(Group):
    class Groups(models.TextChoices):
        REFERRAL = "Агент"
        MERCHANT = "Мерчант"
        PLATFORM = "Трейдер (Платформа)"
        SUPPORT = "Поддержка"
        ADMIN = "Администратор"
        OWNER = "Владелец"

    class Meta:
        proxy = True
        verbose_name = "Группа"
        verbose_name_plural = "Группы"


class UserManager(BaseUserManager):
    def create_user(self, username, password=None, **extra_fields):
        if not username:
            raise ValueError("User must have a login")

        user = self.model(username=username, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, username, password=None, **extra_fields):
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_active", True)
        return self.create_user(username, password, **extra_fields)


class UserAccounts(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    first_name = models.CharField(max_length=255, blank=True, null=True, verbose_name="Имя")
    last_name = models.CharField(max_length=255, blank=True, null=True, verbose_name="Фамилия")
    patronymic_name = models.CharField(max_length=255, blank=True, null=True, verbose_name="Отчество")

    api_key = models.CharField(max_length=255, blank=True, null=True, verbose_name="API ключ")
    username = models.CharField(max_length=30, unique=True, verbose_name="Псевдоним")
    email = models.CharField(max_length=64, blank=True, null=True, unique=True, verbose_name="Эл.почта")
    birthday = models.DateField(blank=True, null=True, verbose_name="День рождения")

    objects = UserManager()

    is_active = models.BooleanField(default=False, verbose_name="Пользователь активирован?")
    is_confirmed = models.BooleanField(
        default=False,
        verbose_name="Подтверждено?",
        help_text="Пользователь подтвердил что использует учетную запись",
    )
    is_staff = models.BooleanField(
        default=False,
        verbose_name="Сотрудник?",
        help_text="Позволяет пользоваться Django админкой",
    )

    groups = models.ManyToManyField(
        UserGroup,
        verbose_name="Группы",
        blank=True,
        related_name="user_accounts_groups",
        related_query_name="user_accounts",
    )
    user_permissions = models.ManyToManyField(
        Permission,
        verbose_name="Права пользователя",
        blank=True,
        related_name="user_accounts_permissions",
        related_query_name="user_accounts",
    )

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = []

    def __str__(self):
        return f"{self.username} - {self.email}"

    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"

    def save(self, *args, **kwargs):
        if not self.api_key:
            data = f"{self.id}:{settings.SECRET_KEY}".encode()
            self.api_key = hashlib.sha256(data).hexdigest()
        super().save(*args, **kwargs)


class UserTwoFactorAuthData(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="two_factor_auth_data", on_delete=models.CASCADE)
    otp_secret = models.CharField(max_length=255)
    session_identifier = models.UUIDField(blank=True, null=True)

    class Meta:
        verbose_name = "Токен 2fa"
        verbose_name_plural = "Токены 2fa"

    def generate_qr_code(self, name) -> str:
        totp = pyotp.TOTP(self.otp_secret)
        qr_uri = totp.provisioning_uri(name=name, issuer_name="XGOAT 2FA")

        image_factory = qrcode.image.svg.SvgPathImage
        qr_code_image = qrcode.make(qr_uri, image_factory=image_factory)

        return qr_code_image.to_string().decode("utf_8")

    def validate_otp(self, otp: str) -> bool:
        totp = pyotp.TOTP(self.otp_secret)

        return totp.verify(otp)

    def rotate_session_identifier(self):
        self.session_identifier = uuid.uuid4()

        self.save(update_fields=["session_identifier"])
