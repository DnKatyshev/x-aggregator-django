# File: management/commands/test_redis_dashboard.py

from django.core.management.base import BaseCommand
from django.utils import timezone
from FinanceApp.utils.dashboard_admin_utils import (
    test_redis_connection,
    create_sample_redis_data,
    RedisHealthChecker,
    DashboardCalculator,
    redis_client,
)
from FinanceApp.models import Orders
import time
import json


class Command(BaseCommand):
    help = "Test Redis connection and dashboard functionality"

    def add_arguments(self, parser):
        parser.add_argument("--test-connection", action="store_true", help="Test Redis connection")
        parser.add_argument("--create-sample", action="store_true", help="Create sample Redis data for testing")
        parser.add_argument("--health", action="store_true", help="Show Redis health information")
        parser.add_argument("--test-dashboard", action="store_true", help="Test dashboard calculation with current data")
        parser.add_argument("--clear-test-data", action="store_true", help="Clear test data from Redis")
        parser.add_argument("--show-traders", action="store_true", help="Show all traders from database")

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS("🚀 Starting Redis Dashboard Tests"))

        if options["health"]:
            self._show_redis_health()

        if options["test_connection"]:
            self._test_connection()

        if options["show_traders"]:
            self._show_database_traders()

        if options["create_sample"]:
            self._create_sample_data()

        if options["test_dashboard"]:
            self._test_dashboard_calculation()

        if options["clear_test_data"]:
            self._clear_test_data()

        self.stdout.write(self.style.SUCCESS("✅ All tests completed"))

    def _show_redis_health(self):
        self.stdout.write(self.style.WARNING("📊 Redis Health Check"))
        health = RedisHealthChecker.get_redis_health()
        self.stdout.write(json.dumps(health, indent=2))

    def _test_connection(self):
        self.stdout.write(self.style.WARNING("🔌 Testing Redis Connection"))
        if test_redis_connection():
            self.stdout.write(self.style.SUCCESS("✅ Redis connection successful"))
        else:
            self.stdout.write(self.style.ERROR("❌ Redis connection failed"))

    def _show_database_traders(self):
        self.stdout.write(self.style.WARNING("👥 Database Traders"))
        try:
            # Get traders from Orders
            trader_names = Orders.objects.values_list("trader__title", flat=True).distinct()
            trader_names = [name for name in trader_names if name]  # Remove None values

            self.stdout.write(f"Found {len(trader_names)} traders in database:")
            for i, name in enumerate(trader_names[:10], 1):  # Show first 10
                self.stdout.write(f"  {i}. {name}")

            if len(trader_names) > 10:
                self.stdout.write(f"  ... and {len(trader_names) - 10} more")

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error getting traders: {e}"))

    def _create_sample_data(self):
        self.stdout.write(self.style.WARNING("📊 Creating Sample Redis Data"))

        try:
            # Get real trader names from database
            real_traders = list(Orders.objects.values_list("trader__title", flat=True).distinct())
            real_traders = [name for name in real_traders if name][:5]  # First 5 real traders

            if not real_traders:
                self.stdout.write(self.style.WARNING("No traders found in database, using test names"))
                real_traders = ["TestTrader1", "TestTrader2", "TestTrader3"]

            current_time = time.time()

            for i, trader in enumerate(real_traders):
                # Create varying success/failure patterns
                success_count = 15 - i * 2  # 15, 13, 11, etc.
                failure_count = 2 + i * 1  # 2, 3, 4, etc.

                # Add success events
                for j in range(success_count):
                    event_time = current_time - (j * 120)  # Every 2 minutes
                    redis_client.zadd(f"trader:{trader}:success", {f"success_{j}": event_time})

                # Add failure events
                for j in range(failure_count):
                    event_time = current_time - (j * 180)  # Every 3 minutes
                    redis_client.zadd(f"trader:{trader}:failure", {f"failure_{j}": event_time})

                priority = ((success_count / (success_count + failure_count)) * 100) - 0.1

                self.stdout.write(f"✅ {trader}: {success_count} success, {failure_count} failure (priority: {priority:.1f}%)")

            self.stdout.write(self.style.SUCCESS(f"Created sample data for {len(real_traders)} traders"))

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error creating sample data: {e}"))

    def _test_dashboard_calculation(self):
        self.stdout.write(self.style.WARNING("🧮 Testing Dashboard Calculation"))

        try:
            # Get a sample queryset
            queryset = Orders.objects.all()
            user_groups = {"Admin"}  # Mock admin user

            # Calculate dashboard metrics
            dashboard_data = DashboardCalculator.calculate_metrics(queryset, user_groups)

            self.stdout.write("📊 Dashboard Data:")
            self.stdout.write(f"  Total Orders: {dashboard_data.get('total_orders', 0)}")
            self.stdout.write(f"  Completed Orders: {dashboard_data.get('completed_orders', 0)}")
            self.stdout.write(f"  Conversion: {dashboard_data.get('conversion', 0)}%")

            # Redis stats
            redis_stats = dashboard_data.get("redis_stats", {})
            if redis_stats:
                self.stdout.write("🎯 Redis Stats:")
                self.stdout.write(f"  Total Requests: {redis_stats.get('total_requests', 0)}")
                self.stdout.write(f"  Success: {redis_stats.get('total_success', 0)}")
                self.stdout.write(f"  Failure: {redis_stats.get('total_failure', 0)}")
                self.stdout.write(f"  Avg Priority: {redis_stats.get('avg_priority', 0)}")

                trader_priorities = redis_stats.get("trader_priorities", {})
                self.stdout.write(f"  Traders: {len(trader_priorities)}")

                for trader_name, data in list(trader_priorities.items())[:3]:
                    self.stdout.write(f"    {trader_name}: priority={data['priority']}%, success={data['success']}, failure={data['failure']}")
            else:
                self.stdout.write(self.style.WARNING("⚠️ No Redis stats found"))

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error testing dashboard: {e}"))
            import traceback

            self.stdout.write(traceback.format_exc())

    def _clear_test_data(self):
        self.stdout.write(self.style.WARNING("🧹 Clearing Test Data"))

        try:
            # Get all trader keys
            keys = redis_client.keys("trader:*test*")  # Only test keys
            test_keys = redis_client.keys("trader:Test*")  # TestTrader keys
            all_keys = keys + test_keys

            if all_keys:
                deleted = redis_client.delete(*all_keys)
                self.stdout.write(self.style.SUCCESS(f"Deleted {deleted} test keys"))
            else:
                self.stdout.write("No test keys found to delete")

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error clearing test data: {e}"))


# Usage examples:
# python manage.py test_redis_dashboard --health
# python manage.py test_redis_dashboard --test-connection
# python manage.py test_redis_dashboard --show-traders
# python manage.py test_redis_dashboard --create-sample
# python manage.py test_redis_dashboard --test-dashboard
# python manage.py test_redis_dashboard --clear-test-data
# python manage.py test_redis_dashboard --health --test-connection --create-sample --test-dashboard
File: management/commands/test_redis_dashboard.py

from django.core.management.base import BaseCommand
from django.utils import timezone
from FinanceApp.utils.dashboard_admin_utils import (
    test_redis_connection,
    create_sample_redis_data,
    RedisHealthChecker,
    DashboardCalculator,
    redis_client,
)
from FinanceApp.models import Orders
import time
import json


class Command(BaseCommand):
    help = "Test Redis connection and dashboard functionality"

    def add_arguments(self, parser):
        parser.add_argument("--test-connection", action="store_true", help="Test Redis connection")
        parser.add_argument("--create-sample", action="store_true", help="Create sample Redis data for testing")
        parser.add_argument("--health", action="store_true", help="Show Redis health information")
        parser.add_argument("--test-dashboard", action="store_true", help="Test dashboard calculation with current data")
        parser.add_argument("--clear-test-data", action="store_true", help="Clear test data from Redis")
        parser.add_argument("--show-traders", action="store_true", help="Show all traders from database")
        parser.add_argument("--create-duplicates", action="store_true", help="Create duplicate Redis entries with the same ID for testing")
        parser.add_argument(
            "--duplicate-count",
            type=int,
            default=10,
            help="How many duplicate entries to create per trader (default: 10)"
        )

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS("🚀 Starting Redis Dashboard Tests"))

        if options["health"]:
            self._show_redis_health()

        if options["test_connection"]:
            self._test_connection()

        if options["show_traders"]:
            self._show_database_traders()

        if options["create_sample"]:
            self._create_sample_data()

        if options["create_duplicates"]:
            self._create_duplicate_data(options["duplicate_count"])

        if options["test_dashboard"]:
            self._test_dashboard_calculation()

        if options["clear_test_data"]:
            self._clear_test_data()

        self.stdout.write(self.style.SUCCESS("✅ All tests completed"))

    # ... остальные методы (_show_redis_health, _test_connection, и т.д.) без изменений ...

    def _create_duplicate_data(self, duplicate_count=10):
        """
        Создаёт повторяющиеся события (одно и то же member_id) в Redis
        для каждого трейдера, чтобы протестировать логику подсчёта.
        """
        self.stdout.write(self.style.WARNING("📋 Creating duplicate Redis entries"))

        try:
            # Берём до 5 реальных трейдеров или используем тестовые имена
            traders = list(Orders.objects.values_list("trader__title", flat=True).distinct())
            traders = [t for t in traders if t][:5]
            if not traders:
                traders = ["TestTrader1", "TestTrader2", "TestTrader3"]

            for trader in traders:
                member_id = "duplicate_event_1"
                for i in range(duplicate_count):
                    ts = time.time() - (i * 30)  # смещаем время на 30 секунд
                    redis_client.zadd(f"trader:{trader}:success", {member_id: ts})
                self.stdout.write(
                    f"✅ Пушнул {duplicate_count} копий '{member_id}' в trader:{trader}:success"
                )

            self.stdout.write(self.style.SUCCESS(
                f"Done: {duplicate_count} duplicates for {len(traders)} traders"
            ))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error creating duplicates: {e}"))
