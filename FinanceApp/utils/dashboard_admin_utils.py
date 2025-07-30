"""
Утилиты для админских методов дашборда
Все тяжелые методы вынесены сюда для чистоты кода
"""
import time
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
import redis
from config.settings import REDIS_CASCADE_DB, REDIS_HOST, REDIS_PORT

# Добавить после logger = logging.getLogger(__name__)
redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_CASCADE_DB)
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

            # 🆕 ОБЯЗАТЕЛЬНО: Рассчитываем Redis статистику
            redis_stats = DashboardCalculator._calculate_redis_stats(queryset)

            # Конверсия (общая) - исправленный расчет
            if total_orders > 0:
                conversion_rate = (completed_orders / total_orders) * 100
                conversion_decimal = round(Decimal(str(conversion_rate)), 2)
            else:
                conversion_decimal = Decimal("0.00")

            # Отладочная информация
            logger.info(f"Dashboard metrics: total={total_orders}, completed={completed_orders}, conversion={conversion_decimal}")
            logger.info(f"Redis stats calculated: {len(redis_stats.get('trader_priorities', {})) if redis_stats else 0} traders")

            dashboard_data = {
                # Общие метрики
                "total_orders": total_orders,
                "completed_orders": completed_orders,
                "conversion": conversion_decimal,  # Основная метрика конверсии
                "conversion_rate": conversion_decimal,  # Дублирование для совместимости
                # Финансовые метрики
                "turnover_in": financial_stats["turnover_in"],
                "turnover_out": financial_stats["turnover_out"],
                "total_commission": financial_stats["total_commission"],
                "trader_commission": financial_stats["trader_commission"],
                "owner_commission": financial_stats["owner_commission"],
                # Среднее за день
                "avg_daily_conversion": financial_stats["conversion"],
                "avg_daily_profit": financial_stats["total_commission"],
                # Статистика по статусам
                "status_stats": status_stats,
                # 🆕 КРИТИЧЕСКИ ВАЖНО: Добавляем Redis статистику
                "redis_stats": redis_stats,
                # Дополнительные метрики
                "success_rate": conversion_decimal,
            }

            # Добавляем специфичные метрики для разных групп пользователей
            if UserGroup.Groups.ADMIN in user_groups or UserGroup.Groups.OWNER in user_groups:
                dashboard_data.update(
                    {
                        "merchant_stats": DashboardCalculator._calculate_merchant_stats(completed_qs),
                        "trader_stats": DashboardCalculator._calculate_trader_stats(completed_qs),
                    }
                )

            # Дополнительная отладка
            logger.debug(f"Dashboard data keys: {list(dashboard_data.keys())}")
            logger.debug(f"Redis stats in data: {dashboard_data.get('redis_stats', 'NOT_FOUND')}")
            logger.debug(f"Conversion value in data: {dashboard_data.get('conversion', 'NOT_FOUND')}")

            return dashboard_data

        except Exception as e:
            logger.error(f"Ошибка в calculate_metrics: {e}", exc_info=True)
            return DashboardCalculator._get_empty_dashboard_data()

    @staticmethod
    def _calculate_redis_stats(queryset):
        """Рассчитывает статистику из Redis по запросам трейдеров"""
        try:
            # Получаем список трейдеров из текущего queryset
            trader_titles = queryset.values_list('trader__title', flat=True).distinct()
            
            # Группируем уникальные трейдеры и считаем количество каждого
            from collections import Counter
            trader_counts = Counter(queryset.values_list('trader__title', flat=True))
            unique_traders = list(trader_counts.keys())
            
            # Отладочная информация - показываем уникальные трейдеры с их количеством
            logger.info(f"Calculating Redis stats for {len(unique_traders)} unique traders from {sum(trader_counts.values())} total orders")
            
            # Логируем уникальные трейдеры с их количеством
            trader_summary = []
            for trader, count in trader_counts.most_common():
                if trader:  # Пропускаем None значения
                    trader_summary.append(f"{trader}({count})")
            
            if trader_summary:
                logger.info(f"Trader distribution: {', '.join(trader_summary)}")
            
            total_success = 0
            total_failure = 0
            trader_priorities = {}
            priorities_list = []  # For calculating average priority
            
            for trader_title in trader_titles:
                if not trader_title:
                    continue
                    
                try:
                    # Очищаем старые события (старше часа)
                    now = timezone.now().timestamp()
                    cutoff = now - 3600  # 1 час
                    
                    success_key = f"trader:{trader_title}:success"
                    failure_key = f"trader:{trader_title}:failure"
                    
                    # Проверяем существование ключей
                    if not redis_client.exists(success_key) and not redis_client.exists(failure_key):
                        logger.debug(f"No Redis keys found for trader {trader_title}")
                        # Создаем пустую запись для трейдера
                        trader_priorities[trader_title] = {
                            'success': 0,
                            'failure': 0,
                            'priority': 1.0,  # Дефолтный приоритет
                            'total_requests': 0
                        }
                        # Логируем количество запросов за час для этого трейдера
                        logger.info(f"📊 Trader '{trader_title}': Запросы за час = 0 (success=0, failure=0)")
                        continue
                    
                    redis_client.zremrangebyscore(success_key, 0, cutoff)
                    redis_client.zremrangebyscore(failure_key, 0, cutoff)
                    
                    # Получаем количество успешных и неудачных запросов
                    success_count = redis_client.zcard(success_key)
                    failure_count = redis_client.zcard(failure_key)
                    
                    # Логируем количество запросов за час для этого трейдера
                    total_requests_for_trader = success_count + failure_count
                    priority_preview = success_count / (success_count + failure_count) if total_requests_for_trader > 0 else 1.0
                    logger.info(f"📊 Trader '{trader_title}': Запросы за час = {total_requests_for_trader} (success={success_count}, failure={failure_count}, приоритет={priority_preview:.3f})")
                    
                    total_success += success_count
                    total_failure += failure_count
                    
                    # Рассчитываем приоритет трейдера (от 0 до 1)
                    if success_count + failure_count == 0:
                        priority = 1.0  # Дефолтный приоритет для новых трейдеров
                    elif success_count == 0 and failure_count > 0:
                        priority = 0.0  # Нулевой приоритет при только неудачах
                    else:
                        # Формула приоритета: успешные / общие (от 0 до 1)
                        priority = success_count / (success_count + failure_count)
                        priority = max(0.0, min(1.0, priority))  # Гарантируем диапазон 0-1
                    
                    # Добавляем приоритет в список для расчета среднего (только если есть запросы)
                    if success_count + failure_count > 0:
                        priorities_list.append(priority)
                    
                    trader_priorities[trader_title] = {
                        'success': success_count,
                        'failure': failure_count,
                        'priority': round(priority, 3),
                        'total_requests': success_count + failure_count
                    }
                    
                    logger.debug(f"Trader {trader_title}: success={success_count}, failure={failure_count}, priority={priority:.3f}")
                    
                except Exception as e:
                    logger.error(f"Ошибка получения Redis данных для трейдера {trader_title}: {e}")
                    # Создаем запись с дефолтными значениями
                    trader_priorities[trader_title] = {
                        'success': 0,
                        'failure': 0,
                        'priority': 1.0,
                        'total_requests': 0
                    }
                    # Логируем ошибку для этого трейдера
                    logger.info(f"📊 Trader '{trader_title}': Запросы за час = 0 (ERROR)")
                    continue
            
            # Рассчитываем общую конверсию запросов
            total_requests = total_success + total_failure
            if total_requests > 0:
                request_conversion = (total_success / total_requests) * 100
            else:
                request_conversion = 0.0
            
            # Рассчитываем средний приоритет
            avg_priority = sum(priorities_list) / len(priorities_list) if priorities_list else 0.0
            
            # Создаем рейтинг трейдеров по приоритету
            traders_with_requests = {k: v for k, v in trader_priorities.items() if v['total_requests'] > 0}
            traders_without_requests = {k: v for k, v in trader_priorities.items() if v['total_requests'] == 0}
            
            # Сортируем по приоритету для определения рангов
            sorted_traders = sorted(
                traders_with_requests.items(),
                key=lambda x: x[1]['priority'],
                reverse=True
            )
            
            # Присваиваем ранги трейдерам с запросами
            for rank, (trader_name, trader_data) in enumerate(sorted_traders, 1):
                trader_priorities[trader_name]['rank'] = rank
                
            # Трейдерам без запросов присваиваем ранг после всех активных
            next_rank = len(sorted_traders) + 1
            for trader_name in traders_without_requests:
                trader_priorities[trader_name]['rank'] = next_rank
                
            # Логируем ранги трейдеров
            if sorted_traders:
                logger.info(f"🏆 Рейтинг трейдеров по приоритету:")
                for rank, (trader_name, trader_data) in enumerate(sorted_traders[:10], 1):  # Топ 10
                    priority = trader_data['priority']
                    success_rate = f"{priority * 100:.1f}%" if priority > 0 else "0%"
                    logger.info(f"   {rank}. {trader_name}: приоритет {priority:.3f} ({success_rate})")
            
            # Сортируем трейдеров по приоритету для топ-списка
            top_traders = sorted_traders[:5]  # Топ 5 трейдеров по приоритету
            
            redis_result = {
                'total_requests': total_requests,
                'total_success': total_success,
                'total_failure': total_failure,
                'request_conversion': round(request_conversion, 2),
                'avg_priority': round(avg_priority, 3),
                'trader_priorities': trader_priorities,
                'top_traders': top_traders
            }
            
            # Итоговая сводка
            logger.info(f"📈 ИТОГ Redis статистики:")
            logger.info(f"   • Всего уникальных трейдеров: {len(trader_priorities)}")
            logger.info(f"   • Трейдеров с запросами за час: {len(traders_with_requests)}")
            logger.info(f"   • Общие запросы за час: {total_requests} (success={total_success}, failure={total_failure})")
            logger.info(f"   • Средний приоритет: {avg_priority:.3f}")
            logger.info(f"   • Конверсия запросов: {request_conversion:.2f}%")
            
            if sorted_traders:
                top_3 = sorted_traders[:3]
                top_names = [f"{name} (#{data['rank']})" for name, data in top_3]
                logger.info(f"   • Топ-3 трейдера: {', '.join(top_names)}")
            
            return redis_result
            
        except redis.ConnectionError as e:
            logger.error(f"Ошибка подключения к Redis: {e}")
            return DashboardCalculator._get_empty_redis_data()
        except Exception as e:
            logger.error(f"Ошибка расчета Redis статистики: {e}", exc_info=True)
            return DashboardCalculator._get_empty_redis_data()
        
    @staticmethod
    def _get_empty_redis_data():
        """Возвращает пустые Redis данные"""
        return {
            'total_requests': 0,
            'total_success': 0,
            'total_failure': 0,
            'request_conversion': 0.0,
            'avg_priority': 0.0,  
            'trader_priorities': {},
            'top_traders': []
        }

    @staticmethod
    def _calculate_financial_stats(completed_qs):
        """Рассчитывает финансовые метрики с правильной логикой"""
        try:
            # 1. ОБОРОТ НА ВХОД (ПРАВИЛЬНО) - общий успешный оборот
            turnover_in = completed_qs.aggregate(total=models.Sum("incoming_amount"))["total"] or Decimal("0")

            # 2. ОБОРОТ НА ВЫХОД (если технически реализован)
            # Пока оставляем как есть, но можно закомментить если не нужно
            turnover_out = completed_qs.aggregate(total=models.Sum("outgoing_amount"))["total"] or Decimal("0")

            # 3. КОНВЕРСИЯ - СРЕДНЕЕ ЗНАЧЕНИЕ ЗА ДЕНЬ
            conversion_per_day = DashboardCalculator._calculate_daily_conversion(completed_qs)

            # 4. ПРОФИТ - СРЕДНЕЕ ЗНАЧЕНИЕ ЗА ДЕНЬ
            profit_per_day = DashboardCalculator._calculate_daily_profit(completed_qs)

            return {
                "turnover_in": turnover_in,
                "turnover_out": turnover_out,
                "conversion": conversion_per_day,  # Среднее за день
                "total_commission": profit_per_day,  # Среднее за день
                # Дополнительные метрики
                "trader_commission": completed_qs.aggregate(total=models.Sum("commission_trader"))["total"] or Decimal("0"),
                "owner_commission": completed_qs.aggregate(total=models.Sum("commission_owner"))["total"] or Decimal("0"),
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
            return (
                completed_qs.values("merchant__title")
                .annotate(orders_count=models.Count("id"), total_turnover=models.Sum("incoming_amount"), total_profit=models.Sum("commission"))
                .order_by("-total_turnover")[:10]
            )

        except Exception as e:
            logger.error(f"Ошибка расчета статистики мерчантов: {e}")
            return []

    @staticmethod
    def _calculate_trader_stats(completed_qs):
        """Рассчитывает статистику по трейдерам"""
        try:
            return (
                completed_qs.values("trader__title")
                .annotate(
                    orders_count=models.Count("id"), total_turnover=models.Sum("incoming_amount"), total_commission=models.Sum("commission_trader")
                )
                .order_by("-total_turnover")[:10]
            )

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
            date_range = completed_qs.aggregate(min_date=models.Min("created_at"), max_date=models.Max("created_at"))

            if not date_range["min_date"] or not date_range["max_date"]:
                return Decimal("0")

            # Группируем по дням и считаем конверсию для каждого дня
            start_date = date_range["min_date"].date()
            end_date = date_range["max_date"].date()

            daily_conversions = []
            current_date = start_date

            while current_date <= end_date:
                # Все заявки за этот день
                day_start = timezone.make_aware(datetime.datetime.combine(current_date, datetime.datetime.min.time()))
                day_end = timezone.make_aware(datetime.datetime.combine(current_date, datetime.datetime.max.time()))

                total_orders_day = Orders.objects.filter(created_at__gte=day_start, created_at__lte=day_end).count()

                completed_orders_day = Orders.objects.filter(
                    created_at__gte=day_start, created_at__lte=day_end, status=Orders.Status.COMPLETED
                ).count()

                if total_orders_day > 0:
                    day_conversion = (completed_orders_day / total_orders_day) * 100
                    daily_conversions.append(day_conversion)

                current_date += datetime.timedelta(days=1)

            # Среднее значение конверсии за день
            if daily_conversions:
                avg_conversion = sum(daily_conversions) / len(daily_conversions)
                return round(Decimal(str(avg_conversion)), 2)
            else:
                return Decimal("0")

        except Exception as e:
            logger.error(f"Ошибка расчета дневной конверсии: {e}")
            return Decimal("0")

    @staticmethod
    def _calculate_daily_profit(completed_qs):
        """
        Рассчитывает средний профит за день
        """
        try:
            # Определяем диапазон дат
            date_range = completed_qs.aggregate(min_date=models.Min("created_at"), max_date=models.Max("created_at"))

            if not date_range["min_date"] or not date_range["max_date"]:
                return Decimal("0")

            # Общий профит
            total_profit = completed_qs.aggregate(total=models.Sum("commission"))["total"] or Decimal("0")

            # Количество дней
            start_date = date_range["min_date"].date()
            end_date = date_range["max_date"].date()
            days_count = (end_date - start_date).days + 1

            # Средний профит за день
            if days_count > 0:
                daily_profit = total_profit / days_count
                return round(daily_profit, 2)
            else:
                return total_profit

        except Exception as e:
            logger.error(f"Ошибка расчета дневного профита: {e}")
            return Decimal("0")

    @staticmethod
    def _get_empty_financial_data():
        """Возвращает пустые финансовые данные"""
        return {
            "turnover_in": Decimal("0"),
            "turnover_out": Decimal("0"),
            "conversion": Decimal("0"),
            "total_commission": Decimal("0"),
            "trader_commission": Decimal("0"),
            "owner_commission": Decimal("0"),
        }

    @staticmethod
    def _get_empty_dashboard_data():
        """Возвращает пустые данные дашборда"""
        return {
            "total_orders": 0,
            "completed_orders": 0,
            "conversion": Decimal("0.00"),  # Добавлен основной ключ конверсии
            "conversion_rate": Decimal("0.00"),
            "turnover_in": Decimal("0"),
            "turnover_out": Decimal("0"),
            "total_commission": Decimal("0"),
            "trader_commission": Decimal("0"),
            "owner_commission": Decimal("0"),
            "avg_daily_conversion": Decimal("0"),
            "avg_daily_profit": Decimal("0"),
            "status_stats": {},
            "success_rate": Decimal("0.00"),
            # 🆕 КРИТИЧЕСКИ ВАЖНО: Добавляем пустые Redis данные
            "redis_stats": DashboardCalculator._get_empty_redis_data(),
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
            daily_stats = (
                completed_qs.annotate(day=TruncDate("created_at"))
                .values("day")
                .annotate(daily_profit=Sum("commission"), daily_turnover=Sum("incoming_amount"), daily_orders=Count("id"))
                .order_by("day")
            )

            # Для конверсии нужны ВСЕ заявки, сгруппированные по дням
            from FinanceApp.models import Orders

            all_daily_stats = (
                Orders.objects.annotate(day=TruncDate("created_at"))
                .values("day")
                .annotate(total_orders=Count("id"), completed_orders=Count("id", filter=models.Q(status=Orders.Status.COMPLETED)))
                .order_by("day")
            )

            # Рассчитываем средние значения
            daily_profits = [stat["daily_profit"] for stat in daily_stats if stat["daily_profit"]]
            daily_conversions = [(stat["completed_orders"] / stat["total_orders"]) * 100 for stat in all_daily_stats if stat["total_orders"] > 0]

            avg_daily_profit = sum(daily_profits) / len(daily_profits) if daily_profits else 0
            avg_daily_conversion = sum(daily_conversions) / len(daily_conversions) if daily_conversions else 0

            return {
                "avg_daily_profit": round(Decimal(str(avg_daily_profit)), 2),
                "avg_daily_conversion": round(Decimal(str(avg_daily_conversion)), 2),
                "total_turnover_in": sum(stat["daily_turnover"] for stat in daily_stats if stat["daily_turnover"]) or 0,
            }

        except Exception as e:
            logger.error(f"Ошибка расчета дневных метрик: {e}")
            return {
                "avg_daily_profit": Decimal("0"),
                "avg_daily_conversion": Decimal("0"),
                "total_turnover_in": Decimal("0"),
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

        merchant_contract = MerchantContracts.objects.filter(merchant=obj.merchant, direction=obj.direction).first()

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

        calc = CalcCourse().get_all_fee(obj.direction, obj.incoming_amount, merchant_contract.stock_market, merchant_contract.fee, selected_range.fee)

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
        cache_keys = [key for key in cache._cache.keys() if isinstance(key, str) and key.startswith("dashboard_metrics_")]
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
        is_admin_only = UserGroup.Groups.ADMIN in user_groups or request.user.is_superuser

        if is_admin_only:
            try:
                # Получаем отфильтрованные данные через стандартный changelist
                cl = admin_instance.get_changelist_instance(request)
                filtered_qs = cl.get_queryset(request)

                # Рассчитываем метрики на основе отфильтрованных данных
                dashboard_data = DashboardCalculator.calculate_metrics(filtered_qs, user_groups)

                # Отладочная информация для проверки передаваемых данных
                logger.info(f"Передача в шаблон - conversion: {dashboard_data.get('conversion', 'MISSING')}")
                logger.info(f"Передача в шаблон - redis_stats: {dashboard_data.get('redis_stats', 'MISSING')}")
                logger.debug(f"Redis trader count: {len(dashboard_data.get('redis_stats', {}).get('trader_priorities', {}))}")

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
    

def test_redis_connection():
    """
    Тестирует подключение к Redis и показывает доступные данные
    Вызовите эту функцию для отладки Redis проблем
    """
    try:
        # Тест базового подключения
        redis_client.ping()
        logger.info("✅ Redis connection successful")
        
        # Получаем все ключи трейдеров
        trader_keys = redis_client.keys("trader:*")
        logger.info(f"📊 Found {len(trader_keys)} trader keys in Redis")
        
        # Показываем несколько примеров ключей
        for key in trader_keys[:5]:  # Первые 5 ключей
            key_str = key.decode('utf-8') if isinstance(key, bytes) else str(key)
            if ':success' in key_str or ':failure' in key_str:
                count = redis_client.zcard(key)
                logger.info(f"📈 Key: {key_str} -> Count: {count}")
        
        # Проверяем структуру данных для одного трейдера
        sample_traders = list(set([
            key.decode('utf-8').split(':')[1] 
            for key in trader_keys 
            if isinstance(key, bytes)
        ]))[:3]
        
        for trader_name in sample_traders:
            success_count = redis_client.zcard(f"trader:{trader_name}:success")
            failure_count = redis_client.zcard(f"trader:{trader_name}:failure")
            logger.info(f"🎯 Trader {trader_name}: success={success_count}, failure={failure_count}")
        
        return True
        
    except redis.ConnectionError as e:
        logger.error(f"❌ Redis connection failed: {e}")
        logger.error(f"📍 Redis config: host={REDIS_HOST}, port={REDIS_PORT}, db={REDIS_CASCADE_DB}")
        return False
    except Exception as e:
        logger.error(f"❌ Redis test error: {e}")
        return False


def create_sample_redis_data():
    """
    Создает тестовые данные в Redis для отладки
    ТОЛЬКО ДЛЯ РАЗРАБОТКИ!
    """
    try:
        import time
        
        sample_traders = ['TraderTest1', 'TraderTest2', 'TraderTest3']
        current_time = time.time()
        
        for i, trader in enumerate(sample_traders):
            # Добавляем успешные запросы
            success_count = 10 + i * 5
            for j in range(success_count):
                redis_client.zadd(f"trader:{trader}:success", {f"req_{j}": current_time - j * 60})
            
            # Добавляем неуспешные запросы
            failure_count = 3 + i * 2
            for j in range(failure_count):
                redis_client.zadd(f"trader:{trader}:failure", {f"req_{j}": current_time - j * 60})
            
            logger.info(f"📊 Created sample data for {trader}: {success_count} success, {failure_count} failure")
        
        logger.info("✅ Sample Redis data created successfully")
        return True
        
    except Exception as e:
        logger.error(f"❌ Error creating sample data: {e}")
        return False


class RedisHealthChecker:
    """
    Класс для проверки здоровья Redis соединения
    """
    
    @staticmethod
    def get_redis_health():
        """
        Возвращает статус здоровья Redis
        """
        try:
            start_time = time.time()
            redis_client.ping()
            response_time = (time.time() - start_time) * 1000  # в миллисекундах
            
            # Получаем информацию о Redis
            info = redis_client.info()
            
            return {
                'status': 'healthy',
                'response_time_ms': round(response_time, 2),
                'redis_version': info.get('redis_version', 'unknown'),
                'used_memory_human': info.get('used_memory_human', 'unknown'),
                'connected_clients': info.get('connected_clients', 0),
                'total_keys': len(redis_client.keys('*')),
                'trader_keys': len(redis_client.keys('trader:*'))
            }
            
        except redis.ConnectionError:
            return {
                'status': 'connection_error',
                'message': f'Cannot connect to Redis at {REDIS_HOST}:{REDIS_PORT}'
            }
        except Exception as e:
            return {
                'status': 'error',
                'message': str(e)
            }

# Добавьте эту функцию в ваш DashboardCalculator класс:
    
    @staticmethod
    def get_redis_diagnostics():
        """
        Получает диагностическую информацию о Redis для отладки
        """
        try:
            health = RedisHealthChecker.get_redis_health()
            
            if health['status'] == 'healthy':
                # Получаем список всех трейдеров в системе
                all_keys = redis_client.keys('trader:*')
                trader_names = set()
                
                for key in all_keys:
                    key_str = key.decode('utf-8') if isinstance(key, bytes) else str(key)
                    parts = key_str.split(':')
                    if len(parts) >= 2:
                        trader_names.add(parts[1])
                
                diagnostics = {
                    'redis_health': health,
                    'trader_names': list(trader_names),
                    'raw_keys_sample': [
                        key.decode('utf-8') if isinstance(key, bytes) else str(key) 
                        for key in all_keys[:10]
                    ]
                }
                
                logger.info(f"📊 Redis diagnostics: {len(trader_names)} unique traders found")
                return diagnostics
                
            else:
                logger.error(f"❌ Redis health check failed: {health}")
                return {'redis_health': health, 'trader_names': [], 'raw_keys_sample': []}
                
        except Exception as e:
            logger.error(f"❌ Redis diagnostics error: {e}")
            return {'error': str(e)}


# Использование в Django Management Command (создайте файл management/commands/test_redis.py):
"""
from django.core.management.base import BaseCommand
from utils.dashboard_admin_utils import test_redis_connection, create_sample_redis_data, RedisHealthChecker

class Command(BaseCommand):
    help = 'Test Redis connection and data'

    def add_arguments(self, parser):
        parser.add_argument('--create-sample', action='store_true', help='Create sample data')
        parser.add_argument('--health', action='store_true', help='Show Redis health')

    def handle(self, *args, **options):
        if options['health']:
            health = RedisHealthChecker.get_redis_health()
            self.stdout.write(f"Redis Health: {health}")
        
        if options['create_sample']:
            success = create_sample_redis_data()
            if success:
                self.stdout.write(self.style.SUCCESS('Sample data created'))
            else:
                self.stdout.write(self.style.ERROR('Failed to create sample data'))
        
        # Always test connection
        if test_redis_connection():
            self.stdout.write(self.style.SUCCESS('Redis connection test passed'))
        else:
            self.stdout.write(self.style.ERROR('Redis connection test failed'))
"""