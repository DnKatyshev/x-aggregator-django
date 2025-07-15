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
    def calculate_metrics(queryset, user_groups=None, date_filters=None):
        """Основной метод расчета метрик БЕЗ КЭША"""
        try:
            # DISABLE CACHE COMPLETELY
            logger.debug("Вычисляем метрики БЕЗ кэша")
            data = DashboardCalculator._perform_calculation(queryset)
            
            if date_filters:
                data['custom_date_filter'] = True
                data['filter_date_from'] = date_filters.get('date_from', '')
                data['filter_date_to'] = date_filters.get('date_to', '')
            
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
        
        # НЕ ИСПОЛЬЗУЕМ only() - это может вызвать проблемы с доступом к связанным полям
        try:
            # Используем select_related для оптимизации, но не ограничиваем поля
            optimized_qs = queryset.select_related('merchant__user_account', 'trader__user_account', 'way')
        except Exception as e:
            logger.error(f"Ошибка оптимизации queryset: {e}")
            optimized_qs = queryset
        
        # Статусы
        status_data = DashboardCalculator._calculate_status_stats(optimized_qs, total_orders)
        
        # Финансы (только завершенные)
        completed_qs = optimized_qs.filter(status=Orders.Status.COMPLETED)
        financial_data = DashboardCalculator._calculate_financial_stats(completed_qs)
        
        # Дополнительная статистика с проверками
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
            
            # Топ мерчанты - с проверкой существования связи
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
                # Fallback без join
                merchant_stats = completed_qs.values('merchant_id').annotate(
                    count=models.Count('id'),
                    sum_incoming=models.Sum('incoming_amount'),
                    sum_commission=models.Sum('commission')
                ).order_by('-sum_incoming')[:10]
            
            # Топ трейдеры - с проверкой существования связи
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
                # Fallback без join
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
    def _generate_cache_key(queryset, user_groups=None, date_filters=None):
        """Генерирует уникальный ключ кэша с учетом всех фильтров"""
        import hashlib
        
        try:
            # Build unique components
            components = []
            
            # 1. Query signature
            query_str = str(queryset.query)
            components.append(f"query_{hashlib.md5(query_str.encode()).hexdigest()[:8]}")
            
            # 2. User groups
            if user_groups:
                groups_str = "_".join(sorted(user_groups))
                components.append(f"groups_{hashlib.md5(groups_str.encode()).hexdigest()[:8]}")
            
            # 3. Date filters (IMPORTANT: this was missing proper uniqueness)
            if date_filters:
                date_from = date_filters.get('date_from', 'none')
                date_to = date_filters.get('date_to', 'none')
                date_str = f"from_{date_from}_to_{date_to}"
                components.append(f"dates_{hashlib.md5(date_str.encode()).hexdigest()[:8]}")
            else:
                components.append("dates_none")
            
            # 4. Queryset count (ensures different data = different cache)
            try:
                count = queryset.count()
                components.append(f"count_{count}")
            except:
                components.append("count_unknown")
            
            # 5. Time component (cache expires every 5 minutes)
            import time
            time_component = int(time.time() / 300)  # 5 minutes
            components.append(f"time_{time_component}")
            
            cache_key = "dashboard_" + "_".join(components)
            
            logger.debug(f"Generated cache key: {cache_key}")
            logger.debug(f"Components: {components}")
            
            return cache_key
            
        except Exception as e:
            logger.error(f"Ошибка генерации ключа кэша: {e}")
            # Fallback - always unique
            import uuid
            return f"dashboard_fallback_{str(uuid.uuid4())[:8]}"
    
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
        # Очистка кэша
        cache_keys = [
            key for key in cache._cache.keys() 
            if isinstance(key, str) and key.startswith('dashboard_metrics_')
        ]
        cache.delete_many(cache_keys)
        logger.debug(f"Очищено {len(cache_keys)} ключей кэша")
    except Exception as e:
        logger.error(f"Ошибка очистки кэша: {e}")


def setup_dashboard_context(request, admin_instance, extra_context):
    """Настраивает контекст дашборда с поддержкой фильтра дат"""
    from UsersApp.models import UserGroup
    from django.http import QueryDict
    
    try:
        # Сохраняем пользовательские параметры
        date_from = request.GET.get('date_from', '')
        date_to = request.GET.get('date_to', '')
        
        # Создаем копию GET параметров без пользовательских полей
        filtered_get = request.GET.copy()
        filtered_get.pop('date_from', None)
        filtered_get.pop('date_to', None)
        
        # Временно заменяем GET параметры
        original_get = request.GET
        request.GET = filtered_get
        
        try:
            # URL экспорта с исходными параметрами
            export_url = reverse("admin:orders_export_csv", current_app=admin_instance.admin_site.name)
            query = original_get.urlencode()
            extra_context["export_url"] = f"{export_url}?{query}" if query else export_url
            
            # Add date range values to context
            extra_context['date_from'] = date_from
            extra_context['date_to'] = date_to
            
            # Проверяем права
            user_groups = set(request.user.groups.values_list("name", flat=True))
            is_admin_only = (
                UserGroup.Groups.ADMIN in user_groups or
                request.user.is_superuser
            )
            
            if is_admin_only:
                try:
                    # Получаем данные с учетом стандартных фильтров (без пользовательских)
                    cl = admin_instance.get_changelist_instance(request)
                    filtered_qs = cl.get_queryset(request)
                    
                    # ИСПРАВЛЕНО: Применяем пользовательские фильтры по дате БЕЗ использования __date
                    if date_from and date_from.strip():
                        try:
                            date_from_obj = datetime.datetime.strptime(date_from.strip(), '%Y-%m-%d')
                            # Используем начало дня
                            date_from_start = timezone.make_aware(date_from_obj.replace(hour=0, minute=0, second=0, microsecond=0))
                            filtered_qs = filtered_qs.filter(created_at__gte=date_from_start)
                        except ValueError:
                            logger.warning(f"Неверный формат date_from: {date_from}")
                            
                    if date_to and date_to.strip():
                        try:
                            date_to_obj = datetime.datetime.strptime(date_to.strip(), '%Y-%m-%d')
                            # Используем конец дня
                            date_to_end = timezone.make_aware(date_to_obj.replace(hour=23, minute=59, second=59, microsecond=999999))
                            filtered_qs = filtered_qs.filter(created_at__lte=date_to_end)
                        except ValueError:
                            logger.warning(f"Неверный формат date_to: {date_to}")
                    
                    # Генерируем ключ кэша с учетом пользовательских фильтров
                    date_filters = {'date_from': date_from, 'date_to': date_to} if (date_from or date_to) else None
                    
                    # Рассчитываем метрики с учетом пользовательских фильтров
                    dashboard_data = DashboardCalculator.calculate_metrics(filtered_qs, user_groups, date_filters)
                    
                    extra_context["dashboard_data"] = dashboard_data
                    extra_context["show_dashboard"] = True
                    
                    logger.info(f"Дашборд загружен для {request.user.username} с фильтрами: {original_get.dict()}")
                    
                except Exception as e:
                    logger.error(f"Ошибка загрузки дашборда: {e}")
                    extra_context["dashboard_error"] = "Произошла ошибка при загрузке аналитики"
        
        finally:
            # Восстанавливаем исходные GET параметры
            request.GET = original_get
        
        return extra_context
        
    except Exception as e:
        logger.error(f"Критическая ошибка в setup_dashboard_context: {e}")
        return extra_context