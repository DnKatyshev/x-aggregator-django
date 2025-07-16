"""
Утилиты для админских методов дашборда
Все тяжелые методы вынесены сюда для чистоты кода
"""

import logging
from decimal import Decimal
from django.db import models
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.http import HttpResponse
from django.contrib import messages
from django.utils import timezone
import datetime

logger = logging.getLogger(__name__)


class DashboardCalculator:
    """
    Калькулятор метрик дашборда
    """
    
    @staticmethod
    def calculate_metrics(queryset, user_groups=None):
        """Основной метод расчета метрик"""
        try:
            logger.debug("Вычисляем метрики дашборда")
            data = DashboardCalculator._perform_calculation(queryset)
            return data
            
        except Exception as e:
            logger.error(f"Ошибка расчета метрик: {e}")
            return DashboardCalculator._get_empty_data()
        
        
    @staticmethod
    def _perform_calculation(queryset):
        """Выполняет расчеты"""
        from FinanceApp.models import Orders
        
        # Проверяем что queryset не пустой
        try:
            total_orders = queryset.count()
            if total_orders == 0:
                return DashboardCalculator._get_empty_data()
        except Exception as e:
            logger.error(f"Ошибка подсчета заявок: {e}")
            return DashboardCalculator._get_empty_data()
        
        # Используем select_related для оптимизации
        try:
            optimized_qs = queryset.select_related('merchant__user_account', 'trader__user_account', 'way')
        except Exception as e:
            logger.error(f"Ошибка оптимизации queryset: {e}")
            optimized_qs = queryset
        
        # Статусы
        status_data = DashboardCalculator._calculate_status_stats(optimized_qs, total_orders)
        
        # Финансы (только завершенные)
        completed_qs = optimized_qs.filter(status=Orders.Status.COMPLETED)
        financial_data = DashboardCalculator._calculate_financial_stats(completed_qs)
        
        # Дополнительная статистика
        additional_stats = DashboardCalculator._calculate_additional_stats(completed_qs)
        
        # Объединяем все данные
        return {
            'total_orders': total_orders,
            **status_data,
            **financial_data,
            **additional_stats,
            'date_range': DashboardCalculator._get_date_range(queryset),
        }
    
    @staticmethod
    def _calculate_status_stats(queryset, total_orders):
        """Рассчитывает статистику по статусам"""
        from FinanceApp.models import Orders
        
        try:
            status_counts = queryset.values('status').annotate(
                count=models.Count('id'),
                sum_incoming=models.Sum('incoming_amount')
            )
            
            completed_orders = 0
            pending_orders = 0
            canceled_orders = 0
            dispute_orders = 0
            status_stats = []
            
            for stat in status_counts:
                status_code = stat['status']
                count = stat['count'] or 0
                sum_amount = stat['sum_incoming'] or Decimal('0')
                
                if status_code == Orders.Status.COMPLETED:
                    completed_orders = count
                elif status_code == Orders.Status.PENDING:
                    pending_orders = count
                elif status_code == Orders.Status.CANCELED:
                    canceled_orders = count
                elif status_code == Orders.Status.DISPUTE:
                    dispute_orders = count
                
                status_name = dict(Orders.Status.choices).get(status_code, status_code)
                
                status_stats.append({
                    'status': status_code,
                    'status_name': status_name,
                    'count': count,
                    'sum_amount': sum_amount,
                    'percentage': round((count / total_orders * 100) if total_orders > 0 else 0, 1)
                })
            
            conversion = round((completed_orders / total_orders * 100) if total_orders > 0 else 0, 2)
            
            return {
                'completed_orders': completed_orders,
                'pending_orders': pending_orders,
                'canceled_orders': canceled_orders,
                'dispute_orders': dispute_orders,
                'conversion': conversion,
                'status_stats': status_stats,
            }
        except Exception as e:
            logger.error(f"Ошибка расчета статистики статусов: {e}")
            return {
                'completed_orders': 0,
                'pending_orders': 0,
                'canceled_orders': 0,
                'dispute_orders': 0,
                'conversion': 0,
                'status_stats': [],
            }
    
    @staticmethod
    def _calculate_financial_stats(completed_qs):
        """Рассчитывает финансовые метрики"""
        try:
            financial_metrics = completed_qs.aggregate(
                turnover_in=models.Sum('incoming_amount'),
                turnover_out=models.Sum('outgoing_amount'), 
                total_commission=models.Sum('commission'),
                trader_commission=models.Sum('commission_trader'),
                agent_commission=models.Sum('commission_agent'),
                owner_commission=models.Sum('commission_owner'),
                avg_order_amount=models.Avg('incoming_amount'),
                avg_commission_rate=models.Avg('commission')
            )
            
            return {
                'turnover_in': financial_metrics['turnover_in'] or Decimal('0'),
                'turnover_out': financial_metrics['turnover_out'] or Decimal('0'),
                'total_commission': financial_metrics['total_commission'] or Decimal('0'),
                'trader_commission': financial_metrics['trader_commission'] or Decimal('0'),
                'agent_commission': financial_metrics['agent_commission'] or Decimal('0'),
                'owner_commission': financial_metrics['owner_commission'] or Decimal('0'),
                'avg_order_amount': financial_metrics['avg_order_amount'] or Decimal('0'),
                'avg_commission_rate': financial_metrics['avg_commission_rate'] or Decimal('0'),
            }
        except Exception as e:
            logger.error(f"Ошибка расчета финансовых метрик: {e}")
            return {
                'turnover_in': Decimal('0'),
                'turnover_out': Decimal('0'),
                'total_commission': Decimal('0'),
                'trader_commission': Decimal('0'),
                'agent_commission': Decimal('0'),
                'owner_commission': Decimal('0'),
                'avg_order_amount': Decimal('0'),
                'avg_commission_rate': Decimal('0'),
            }
    
    @staticmethod
    def _calculate_additional_stats(completed_qs):
        """Рассчитывает дополнительную статистику"""
        try:
            # Топ способы перевода
            way_stats = []
            try:
                way_stats = completed_qs.values('way__code', 'way__name').annotate(
                    count=models.Count('id'),
                    sum_incoming=models.Sum('incoming_amount')
                ).order_by('-sum_incoming')[:5]
            except Exception as e:
                logger.warning(f"Ошибка получения статистики способов: {e}")
                way_stats = completed_qs.values('way').annotate(
                    count=models.Count('id'),
                    sum_incoming=models.Sum('incoming_amount')
                ).order_by('-sum_incoming')[:5]
            
            # Топ мерчанты
            merchant_stats = []
            try:
                merchant_stats = completed_qs.values(
                    'merchant__user_account__username'
                ).annotate(
                    count=models.Count('id'),
                    sum_incoming=models.Sum('incoming_amount'),
                    sum_commission=models.Sum('commission')
                ).order_by('-sum_incoming')[:10]
            except Exception as e:
                logger.warning(f"Ошибка получения статистики мерчантов: {e}")
                merchant_stats = completed_qs.values('merchant_id').annotate(
                    count=models.Count('id'),
                    sum_incoming=models.Sum('incoming_amount'),
                    sum_commission=models.Sum('commission')
                ).order_by('-sum_incoming')[:10]
            
            # Топ трейдеры
            trader_stats = []
            try:
                trader_stats = completed_qs.values(
                    'trader__user_account__username'
                ).annotate(
                    count=models.Count('id'),
                    sum_incoming=models.Sum('incoming_amount'),
                    sum_commission=models.Sum('commission_trader')
                ).order_by('-sum_incoming')[:10]
            except Exception as e:
                logger.warning(f"Ошибка получения статистики трейдеров: {e}")
                trader_stats = completed_qs.values('trader_id').annotate(
                    count=models.Count('id'),
                    sum_incoming=models.Sum('incoming_amount'),
                    sum_commission=models.Sum('commission_trader')
                ).order_by('-sum_incoming')[:10]
            
            return {
                'way_stats': list(way_stats),
                'merchant_stats': list(merchant_stats),
                'trader_stats': list(trader_stats),
            }
        except Exception as e:
            logger.error(f"Ошибка расчета дополнительной статистики: {e}")
            return {
                'way_stats': [],
                'merchant_stats': [],
                'trader_stats': [],
            }
    
    @staticmethod
    def _get_date_range(queryset):
        """Получает диапазон дат"""
        try:
            dates = queryset.aggregate(
                min_date=models.Min('created_at'),
                max_date=models.Max('created_at')
            )
            return {
                'start': dates['min_date'],
                'end': dates['max_date']
            }
        except Exception as e:
            logger.error(f"Ошибка получения дат: {e}")
            return {'start': None, 'end': None}
    
    @staticmethod
    def _get_empty_data():
        """Возвращает пустые данные"""
        return {
            'total_orders': 0,
            'completed_orders': 0,
            'pending_orders': 0,
            'canceled_orders': 0,
            'dispute_orders': 0,
            'conversion': 0,
            'turnover_in': Decimal('0'),
            'turnover_out': Decimal('0'),
            'total_commission': Decimal('0'),
            'trader_commission': Decimal('0'),
            'agent_commission': Decimal('0'),
            'owner_commission': Decimal('0'),
            'avg_order_amount': Decimal('0'),
            'avg_commission_rate': Decimal('0'),
            'status_stats': [],
            'way_stats': [],
            'merchant_stats': [],
            'trader_stats': [],
            'date_range': {'start': None, 'end': None},
            'is_empty': True
        }


class OrdersBusinessLogic:
    """
    Бизнес-логика для заявок
    """
    
    @staticmethod
    def handle_commission_recalculation(obj):
        """Пересчитывает комиссии"""
        from MerchantApp.models import MerchantContracts
        from TraderApp.models import TraderContractRange
        from utils.calculate import CalcCourse
        
        merchant_contract = MerchantContracts.objects.filter(
            merchant=obj.merchant, 
            direction=obj.direction
        ).first()
        
        if not merchant_contract:
            raise ValidationError("Не найден контракт мерчанта для данного направления")
        
        selected_range = (
            TraderContractRange.objects.filter(
                contract__trader=obj.trader,
                contract__direction=obj.direction,
                min_limit__lte=obj.incoming_amount,
                max_limit__gte=obj.incoming_amount,
            )
            .order_by("fee")
            .first()
        )
        
        if not selected_range:
            raise ValidationError("Не найден подходящий тарифный план трейдера")
        
        calc = CalcCourse().get_all_fee(
            obj.direction, 
            obj.incoming_amount, 
            merchant_contract.stock_market, 
            merchant_contract.fee, 
            selected_range.fee
        )
        
        obj.outgoing_amount = calc.get("outgoing")
        obj.commission = calc.get("abs_fee")
        obj.commission_trader = calc.get("trader_fee")
        obj.commission_agent = calc.get("agent_merch_fee")
        obj.commission_owner = calc.get("owner_fee")
        obj.save()
    
    @staticmethod
    def handle_status_change(obj, old_status, new_status):
        """Обрабатывает изменение статуса"""
        from django.db import transaction
        from FinanceApp.models import Orders
        
        if old_status == Orders.Status.CANCELED and new_status == Orders.Status.COMPLETED:
            with transaction.atomic():
                obj.pending()
                obj.completed()
            return
        
        if new_status == Orders.Status.COMPLETED:
            obj.completed()
        elif new_status == Orders.Status.CANCELED:
            obj.canceled()
        elif new_status == Orders.Status.DISPUTE:
            obj.dispute()


def clear_dashboard_cache():
    """Очищает кэш дашборда"""
    try:
        cache_keys = [
            key for key in cache._cache.keys() 
            if isinstance(key, str) and key.startswith('dashboard_metrics_')
        ]
        cache.delete_many(cache_keys)
        logger.debug(f"Очищено {len(cache_keys)} ключей кэша")
    except Exception as e:
        logger.error(f"Ошибка очистки кэша: {e}")


def setup_dashboard_context(request, admin_instance, extra_context):
    """Настраивает контекст дашборда (упрощенная версия)"""
    from UsersApp.models import UserGroup
    
    try:
        # Проверяем права доступа
        user_groups = set(request.user.groups.values_list("name", flat=True))
        is_admin_only = (
            UserGroup.Groups.ADMIN in user_groups or
            request.user.is_superuser
        )
        
        if is_admin_only:
            try:
                # Получаем отфильтрованные данные через стандартный changelist
                cl = admin_instance.get_changelist_instance(request)
                filtered_qs = cl.get_queryset(request)
                
                # Рассчитываем метрики на основе отфильтрованных данных
                dashboard_data = DashboardCalculator.calculate_metrics(filtered_qs, user_groups)
                
                extra_context["dashboard_data"] = dashboard_data
                extra_context["show_dashboard"] = True
                
                logger.info(f"Дашборд загружен для {request.user.username}")
                
            except Exception as e:
                logger.error(f"Ошибка загрузки дашборда: {e}")
                extra_context["dashboard_error"] = "Произошла ошибка при загрузке аналитики"
        
        return extra_context
        
    except Exception as e:
        logger.error(f"Критическая ошибка в setup_dashboard_context: {e}")
        return extra_context