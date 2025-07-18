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


"""
Исправленная логика расчета метрик дашборда
"""

import logging
from decimal import Decimal
from django.db import models
from django.utils import timezone
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class DashboardCalculator:
    """
    Калькулятор метрик дашборда с правильными расчетами
    """
    
    @staticmethod
    def calculate_metrics(queryset, user_groups):
        """
        Основной метод для расчета всех метрик дашборда
        """
        try:
            from FinanceApp.models import Orders
            from UsersApp.models import UserGroup
            
            # Фильтруем только завершенные заявки для расчетов
            completed_qs = queryset.filter(status=Orders.Status.COMPLETED)
            
            # Базовые метрики
            total_orders = queryset.count()
            completed_orders = completed_qs.count()
            
            # Финансовые метрики
            financial_stats = DashboardCalculator._calculate_financial_stats(completed_qs)
            
            # Метрики по статусам
            status_stats = DashboardCalculator._calculate_status_stats(queryset)
            
            # Конверсия (общая) - исправленный расчет
            if total_orders > 0:
                conversion_rate = (completed_orders / total_orders) * 100
                conversion_decimal = round(Decimal(str(conversion_rate)), 2)
            else:
                conversion_decimal = Decimal('0.00')
            
            # Отладочная информация
            logger.info(f"Dashboard metrics: total={total_orders}, completed={completed_orders}, conversion={conversion_decimal}")
            
            dashboard_data = {
                # Общие метрики
                'total_orders': total_orders,
                'completed_orders': completed_orders,
                'conversion': conversion_decimal,  # Основная метрика конверсии
                'conversion_rate': conversion_decimal,  # Дублирование для совместимости
                
                # Финансовые метрики
                'turnover_in': financial_stats['turnover_in'],
                'turnover_out': financial_stats['turnover_out'],
                'total_commission': financial_stats['total_commission'],
                'trader_commission': financial_stats['trader_commission'],
                'owner_commission': financial_stats['owner_commission'],
                
                # Среднее за день
                'avg_daily_conversion': financial_stats['conversion'],
                'avg_daily_profit': financial_stats['total_commission'],
                
                # Статистика по статусам
                'status_stats': status_stats,
                
                # Дополнительные метрики
                'success_rate': conversion_decimal,
            }
            
            # Добавляем специфичные метрики для разных групп пользователей
            if UserGroup.Groups.ADMIN in user_groups or UserGroup.Groups.OWNER in user_groups:
                dashboard_data.update({
                    'merchant_stats': DashboardCalculator._calculate_merchant_stats(completed_qs),
                    'trader_stats': DashboardCalculator._calculate_trader_stats(completed_qs),
                })
            
            # Дополнительная отладка
            logger.debug(f"Dashboard data keys: {list(dashboard_data.keys())}")
            logger.debug(f"Conversion value in data: {dashboard_data.get('conversion', 'NOT_FOUND')}")
            
            return dashboard_data
            
        except Exception as e:
            logger.error(f"Ошибка в calculate_metrics: {e}", exc_info=True)
            return DashboardCalculator._get_empty_dashboard_data()
    
    @staticmethod
    def _calculate_financial_stats(completed_qs):
        """Рассчитывает финансовые метрики с правильной логикой"""
        try:
            # 1. ОБОРОТ НА ВХОД (ПРАВИЛЬНО) - общий успешный оборот
            turnover_in = completed_qs.aggregate(
                total=models.Sum('incoming_amount')
            )['total'] or Decimal('0')
            
            # 2. ОБОРОТ НА ВЫХОД (если технически реализован)
            # Пока оставляем как есть, но можно закомментить если не нужно
            turnover_out = completed_qs.aggregate(
                total=models.Sum('outgoing_amount')
            )['total'] or Decimal('0')
            
            # 3. КОНВЕРСИЯ - СРЕДНЕЕ ЗНАЧЕНИЕ ЗА ДЕНЬ
            conversion_per_day = DashboardCalculator._calculate_daily_conversion(completed_qs)
            
            # 4. ПРОФИТ - СРЕДНЕЕ ЗНАЧЕНИЕ ЗА ДЕНЬ  
            profit_per_day = DashboardCalculator._calculate_daily_profit(completed_qs)
            
            return {
                'turnover_in': turnover_in,
                'turnover_out': turnover_out,
                'conversion': conversion_per_day,  # Среднее за день
                'total_commission': profit_per_day,  # Среднее за день
                # Дополнительные метрики
                'trader_commission': completed_qs.aggregate(total=models.Sum('commission_trader'))['total'] or Decimal('0'),
                'owner_commission': completed_qs.aggregate(total=models.Sum('commission_owner'))['total'] or Decimal('0'),
            }
            
        except Exception as e:
            logger.error(f"Ошибка расчета финансовых метрик: {e}")
            return DashboardCalculator._get_empty_financial_data()
    
    @staticmethod
    def _calculate_status_stats(queryset):
        """Рассчитывает статистику по статусам заявок"""
        try:
            from FinanceApp.models import Orders
            
            status_counts = {}
            for status_choice in Orders.Status.choices:
                status_code = status_choice[0]
                status_name = status_choice[1]
                count = queryset.filter(status=status_code).count()
                status_counts[status_name] = count
            
            return status_counts
            
        except Exception as e:
            logger.error(f"Ошибка расчета статистики по статусам: {e}")
            return {}
    
    @staticmethod
    def _calculate_merchant_stats(completed_qs):
        """Рассчитывает статистику по мерчантам"""
        try:
            return completed_qs.values('merchant__title').annotate(
                orders_count=models.Count('id'),
                total_turnover=models.Sum('incoming_amount'),
                total_profit=models.Sum('commission')
            ).order_by('-total_turnover')[:10]
            
        except Exception as e:
            logger.error(f"Ошибка расчета статистики мерчантов: {e}")
            return []
    
    @staticmethod
    def _calculate_trader_stats(completed_qs):
        """Рассчитывает статистику по трейдерам"""
        try:
            return completed_qs.values('trader__title').annotate(
                orders_count=models.Count('id'),
                total_turnover=models.Sum('incoming_amount'),
                total_commission=models.Sum('commission_trader')
            ).order_by('-total_turnover')[:10]
            
        except Exception as e:
            logger.error(f"Ошибка расчета статистики трейдеров: {e}")
            return []
    
    @staticmethod
    def _calculate_daily_conversion(completed_qs):
        """
        Рассчитывает среднюю конверсию за день
        """
        try:
            # Получаем все заявки (не только completed) для правильного расчета конверсии
            from FinanceApp.models import Orders
            
            # Определяем диапазон дат из completed заявок
            date_range = completed_qs.aggregate(
                min_date=models.Min('created_at'),
                max_date=models.Max('created_at')
            )
            
            if not date_range['min_date'] or not date_range['max_date']:
                return Decimal('0')
            
            # Группируем по дням и считаем конверсию для каждого дня
            start_date = date_range['min_date'].date()
            end_date = date_range['max_date'].date()
            
            daily_conversions = []
            current_date = start_date
            
            while current_date <= end_date:
                # Все заявки за этот день
                day_start = timezone.make_aware(datetime.combine(current_date, datetime.min.time()))
                day_end = timezone.make_aware(datetime.combine(current_date, datetime.max.time()))
                
                total_orders_day = Orders.objects.filter(
                    created_at__gte=day_start,
                    created_at__lte=day_end
                ).count()
                
                completed_orders_day = Orders.objects.filter(
                    created_at__gte=day_start,
                    created_at__lte=day_end,
                    status=Orders.Status.COMPLETED
                ).count()
                
                if total_orders_day > 0:
                    day_conversion = (completed_orders_day / total_orders_day) * 100
                    daily_conversions.append(day_conversion)
                
                current_date += timedelta(days=1)
            
            # Среднее значение конверсии за день
            if daily_conversions:
                avg_conversion = sum(daily_conversions) / len(daily_conversions)
                return round(Decimal(str(avg_conversion)), 2)
            else:
                return Decimal('0')
                
        except Exception as e:
            logger.error(f"Ошибка расчета дневной конверсии: {e}")
            return Decimal('0')
    
    @staticmethod
    def _calculate_daily_profit(completed_qs):
        """
        Рассчитывает средний профит за день
        """
        try:
            # Определяем диапазон дат
            date_range = completed_qs.aggregate(
                min_date=models.Min('created_at'),
                max_date=models.Max('created_at')
            )
            
            if not date_range['min_date'] or not date_range['max_date']:
                return Decimal('0')
            
            # Общий профит
            total_profit = completed_qs.aggregate(
                total=models.Sum('commission')
            )['total'] or Decimal('0')
            
            # Количество дней
            start_date = date_range['min_date'].date()
            end_date = date_range['max_date'].date()
            days_count = (end_date - start_date).days + 1
            
            # Средний профит за день
            if days_count > 0:
                daily_profit = total_profit / days_count
                return round(daily_profit, 2)
            else:
                return total_profit
                
        except Exception as e:
            logger.error(f"Ошибка расчета дневного профита: {e}")
            return Decimal('0')
    
    @staticmethod
    def _get_empty_financial_data():
        """Возвращает пустые финансовые данные"""
        return {
            'turnover_in': Decimal('0'),
            'turnover_out': Decimal('0'),
            'conversion': Decimal('0'),
            'total_commission': Decimal('0'),
            'trader_commission': Decimal('0'),
            'owner_commission': Decimal('0'),
        }
    
    @staticmethod
    def _get_empty_dashboard_data():
        """Возвращает пустые данные дашборда"""
        return {
            'total_orders': 0,
            'completed_orders': 0,
            'conversion': Decimal('0.00'),  # Добавлен основной ключ конверсии
            'conversion_rate': Decimal('0.00'),
            'turnover_in': Decimal('0'),
            'turnover_out': Decimal('0'),
            'total_commission': Decimal('0'),
            'trader_commission': Decimal('0'),
            'owner_commission': Decimal('0'),
            'avg_daily_conversion': Decimal('0'),
            'avg_daily_profit': Decimal('0'),
            'status_stats': {},
            'success_rate': Decimal('0.00'),
        }

class AlternativeDashboardCalculator:
    """
    Альтернативный подход с группировкой по дням
    """
    
    @staticmethod
    def _calculate_daily_metrics(completed_qs):
        """
        Рассчитывает метрики с группировкой по дням
        """
        try:
            from django.db.models import Count, Sum, Avg
            from django.db.models.functions import TruncDate
            
            # Группируем completed заявки по дням
            daily_stats = completed_qs.annotate(
                day=TruncDate('created_at')
            ).values('day').annotate(
                daily_profit=Sum('commission'),
                daily_turnover=Sum('incoming_amount'),
                daily_orders=Count('id')
            ).order_by('day')
            
            # Для конверсии нужны ВСЕ заявки, сгруппированные по дням
            from FinanceApp.models import Orders
            
            all_daily_stats = Orders.objects.annotate(
                day=TruncDate('created_at')
            ).values('day').annotate(
                total_orders=Count('id'),
                completed_orders=Count('id', filter=models.Q(status=Orders.Status.COMPLETED))
            ).order_by('day')
            
            # Рассчитываем средние значения
            daily_profits = [stat['daily_profit'] for stat in daily_stats if stat['daily_profit']]
            daily_conversions = [
                (stat['completed_orders'] / stat['total_orders']) * 100 
                for stat in all_daily_stats 
                if stat['total_orders'] > 0
            ]
            
            avg_daily_profit = sum(daily_profits) / len(daily_profits) if daily_profits else 0
            avg_daily_conversion = sum(daily_conversions) / len(daily_conversions) if daily_conversions else 0
            
            return {
                'avg_daily_profit': round(Decimal(str(avg_daily_profit)), 2),
                'avg_daily_conversion': round(Decimal(str(avg_daily_conversion)), 2),
                'total_turnover_in': sum(stat['daily_turnover'] for stat in daily_stats if stat['daily_turnover']) or 0,
            }
            
        except Exception as e:
            logger.error(f"Ошибка расчета дневных метрик: {e}")
            return {
                'avg_daily_profit': Decimal('0'),
                'avg_daily_conversion': Decimal('0'),
                'total_turnover_in': Decimal('0'),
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
                
                # Отладочная информация для проверки передаваемых данных
                logger.info(f"Передача в шаблон - conversion: {dashboard_data.get('conversion', 'MISSING')}")
                logger.info(f"Передача в шаблон - conversion_rate: {dashboard_data.get('conversion_rate', 'MISSING')}")
                logger.debug(f"Полный dashboard_data: {dashboard_data}")
                                
                extra_context["dashboard_data"] = dashboard_data
                extra_context["show_dashboard"] = True
                
                logger.info(f"Дашборд загружен для {request.user.username}")
                
            except Exception as e:
                logger.error(f"Ошибка загрузки дашборда: {e}", exc_info=True)
                extra_context["dashboard_error"] = "Произошла ошибка при загрузке аналитики"
        
        return extra_context
        
    except Exception as e:
        logger.error(f"Критическая ошибка в setup_dashboard_context: {e}", exc_info=True)
        return extra_context