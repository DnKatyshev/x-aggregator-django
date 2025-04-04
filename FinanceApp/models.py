import uuid

from django.db import models

from MainApp.models import Directions, Countries, StockMarkets
from MerchantApp.models import Merchant
from TraderApp.models import Trader
from decimal import Decimal

class Orders(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending'
        COMPLETED = 'confirmed'
        EXPIRED = 'expired'
        DISPUTE = 'dispute'
        CANCELED = 'canceled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    direction = models.ForeignKey(Directions, on_delete=models.CASCADE, verbose_name='Направление')
    merchant = models.ForeignKey(Merchant, on_delete=models.CASCADE, verbose_name='Мерчант')
    trader = models.ForeignKey(Trader, blank=True, null=True, on_delete=models.CASCADE, verbose_name='Трейдер')
    incoming_amount = models.FloatField(verbose_name='Резерв входящей валюты')
    outgoing_amount = models.FloatField(verbose_name='Резерв исходящей валюты')
    county = models.ForeignKey(Countries, on_delete=models.CASCADE, blank=True, verbose_name='Страна')
    status = models.CharField(max_length=50, choices=Status.choices, default=Status.PENDING, verbose_name='Статус заявки')
    rate = models.FloatField(default=.00, verbose_name='Курс')
    stock_market = models.ForeignKey(StockMarkets, on_delete=models.CASCADE, verbose_name='Биржа')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")
    commission = models.FloatField(default=.00, verbose_name='Общая комиссия',
                                   help_text='Общая комиссия за заявку в USDT')
    commission_trader = models.FloatField(default=.00, verbose_name='Комиссия трейдера',
                                          help_text='Комиссия за заявку в USDT')
    commission_merchant = models.FloatField(default=.00, verbose_name='Комиссия мерчанта',
                                            help_text='Комиссия за заявку в USDT')
    commission_agent = models.FloatField(default=.00, verbose_name='Комиссия агента',
                                         help_text='Комиссия за заявку в USDT')

    class Meta:
        verbose_name = "Заявка на обмен"
        verbose_name_plural = "Заявки на обмен"

    def __str__(self):
        return f'{self.incoming_amount}{self.direction.give_away.name} -> {self.outgoing_amount}{self.direction.receive.name}'

#TraderContract instead Settings
    # def deposit_deal_save(self, *args, **kwargs):
    #     if Decimal(str(self.amount_by_currency_merchant)) == Decimal(str(1.0)):
    #         try:
    #             # Get settings for merchant using the Settings model
    #             percent_settings_merchant = Settings.objects.get(
    #                 percent_settings_role=Settings.PercentSettingsRole.MERCHANT,
    #                 country=self.county,
    #                 currency=self.currency,
    #                 method=self.method
    #             )
    #         except Settings.DoesNotExist:
    #             # If settings do not exist, create new settings using base values
    #             base_percent_settings = Settings.objects.get(
    #                 percent_settings_role=Settings.PercentSettingsRole.MERCHANT,
    #                 country=self.county,
    #                 currency=self.currency,
    #                 method=self.method
    #             )
    #             percent_settings_merchant = Settings.objects.create(
    #                 percent_settings_role=Settings.PercentSettingsRole.MERCHANT,
    #                 country=self.county,
    #                 currency=self.currency,
    #                 deposit_percent=base_percent_settings.deposit_percent,
    #                 withdraw_percent=base_percent_settings.withdraw_percent,
    #                 method=self.method
    #             )
            
    #         # Calculate amount after applying merchant's deposit percentage
    #         self.amount_by_currency_merchant = Decimal(str(self.amount_by_currency)) - \
    #             Decimal(str(Decimal(str(percent_settings_merchant.deposit_percent)) / Decimal(str(100.0)) * Decimal(str(self.amount_by_currency))))

    #     if self.responsible_id:
    #         # Retrieve trader's settings
    #         percent_settings_trader = Settings.objects.filter(
    #             percent_settings_role=Settings.PercentSettingsRole.TRAIDER,
    #             country=self.county,
    #             currency=self.currency,
    #             method=self.method
    #         ).first()

    #         # Calculate trader's amount after applying deposit percentage
    #         self.amount_by_currency_trader = Decimal(str(self.amount_by_currency)) - \
    #             Decimal(str(Decimal(str(percent_settings_trader.deposit_percent)) / Decimal(str(100.0)) * Decimal(str(self.amount_by_currency))))

    #         # Update trader's balance
    #         #update_balance_trader(self.responsible_id.id, self.amount_by_currency_trader)

    #     super().save(*args, **kwargs)



    # def withdraw_deal_save(self, *args, **kwargs):
    #     if Decimal(str(self.amount_by_currency_merchant)) == Decimal(str(1.0)):
    #         try:
    #             # Get settings for merchant using the Settings model
    #             percent_settings_merchant = Settings.objects.get(
    #                 percent_settings_role=Settings.PercentSettingsRole.MERCHANT,
    #                 country=self.county,
    #                 currency=self.currency,
    #                 method=self.method
    #             )
    #         except Settings.DoesNotExist:
    #             # If settings do not exist, create new settings using base values
    #             base_percent_settings = Settings.objects.get(
    #                 percent_settings_role=Settings.PercentSettingsRole.MERCHANT,
    #                 country=self.county,
    #                 currency=self.currency,
    #                 method=self.method
    #             )
    #             percent_settings_merchant = Settings.objects.create(
    #                 percent_settings_role=Settings.PercentSettingsRole.MERCHANT,
    #                 country=self.county,
    #                 currency=self.currency,
    #                 deposit_percent=base_percent_settings.deposit_percent,
    #                 withdraw_percent=base_percent_settings.withdraw_percent,
    #                 method=self.method
    #             )
            
    #         # Calculate amount after applying merchant's withdraw percentage
    #         self.amount_by_currency_merchant = Decimal(str(self.amount_by_currency)) - \
    #             Decimal(str(Decimal(str(percent_settings_merchant.withdraw_percent)) / Decimal(str(100.0)) * Decimal(str(self.amount_by_currency))))

    #     if self.responsible_id:
    #         # Retrieve trader's settings
    #         percent_settings_trader = Settings.objects.filter(
    #             percent_settings_role=Settings.PercentSettingsRole.TRAIDER,
    #             country=self.county,
    #             currency=self.currency,
    #             method=self.method
    #         ).first()

    #         # If no trader settings found, create new settings
    #         if not percent_settings_trader:
    #             base_percent_settings = Settings.objects.get(
    #                 percent_settings_role=Settings.PercentSettingsRole.TRAIDER,
    #                 country=self.county,
    #                 currency=self.currency,
    #                 method=self.method
    #             )

    #             percent_settings_trader = Settings.objects.create(
    #                 percent_settings_role=Settings.PercentSettingsRole.TRAIDER,
    #                 country=self.county,
    #                 currency=self.currency,
    #                 deposit_percent=base_percent_settings.deposit_percent,
    #                 withdraw_percent=base_percent_settings.withdraw_percent,
    #                 method=self.method
    #             )

    #         # Calculate trader's amount after applying withdraw percentage
    #         self.amount_by_currency_trader = Decimal(str(self.amount_by_currency)) - \
    #             Decimal(str(Decimal(str(percent_settings_trader.withdraw_percent)) / Decimal(str(100.0)) * Decimal(str(self.amount_by_currency))))

    #     super().save(*args, **kwargs)
