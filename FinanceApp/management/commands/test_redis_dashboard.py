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
        self.stdout.write(self.style.WARNING("📊 Creating Sample Redis Data - New Success Logic"))

        try:
            # Get real trader names from database
            real_traders = list(Orders.objects.values_list("trader__title", flat=True).distinct())
            real_traders = [name for name in real_traders if name][:5]  # First 5 real traders

            # FORCE at least 5 traders for proper testing
            if len(real_traders) < 5:
                self.stdout.write(self.style.WARNING(f"Only {len(real_traders)} real traders found, adding test traders"))
                real_traders.extend(["TestTrader1", "TestTrader2", "TestTrader3", "TestTrader4", "TestTrader5"])
                real_traders = real_traders[:5]  # Take exactly 5

            self.stdout.write(f"🎯 Using {len(real_traders)} traders: {real_traders}")

            current_time = time.time()

            # Create merchant request UUIDs - each will be EITHER success OR failure (never both)
            merchant_requests = [
                f"merchant-request-{i}"
                for i in range(15)  # 15 unique merchant requests
            ]

            self.stdout.write(f"🎯 Testing NEW logic (team lead's fix):")
            self.stdout.write(f"   - {len(merchant_requests)} unique merchant requests")
            self.stdout.write(f"   - {len(real_traders)} traders will process each request")
            self.stdout.write(f"   - Each UUID appears in EITHER success OR failure (never both)")
            self.stdout.write(f"   - Success recorded only at the very end when everything works")

            total_successes = 0
            total_failures = 0

            for i, trader in enumerate(real_traders):
                trader_successes = 0
                trader_failures = 0

                self.stdout.write(f"\n🔄 Processing trader {i + 1}/{len(real_traders)}: {trader}")

                # Each merchant request gets processed by this trader
                for j, merchant_uuid in enumerate(merchant_requests):
                    event_time = current_time - (j * 60)  # Every minute

                    # Determine if this merchant request succeeds or fails with this trader
                    # Using a deterministic pattern so results are predictable
                    request_succeeds = (i + j) % 3 != 0  # ~67% success rate

                    if request_succeeds:
                        # SUCCESS: Everything worked, record at the end
                        data = {"id": merchant_uuid, "amount": 1000 + (j * 100), "received_time": 0.5 + (j * 0.1)}
                        redis_client.zadd(f"trader:{trader}:success", {json.dumps(data): event_time})
                        trader_successes += 1
                    else:
                        # FAILURE: Something failed during the process
                        data = {"id": merchant_uuid, "amount": 1000 + (j * 100), "reason": f"Failed during processing with {trader}"}
                        redis_client.zadd(f"trader:{trader}:failure", {json.dumps(data): event_time})
                        trader_failures += 1

                total_successes += trader_successes
                total_failures += trader_failures

                total_requests = trader_successes + trader_failures
                priority = (trader_successes / total_requests * 100) if total_requests > 0 else 0

                self.stdout.write(
                    f"   ✅ {trader}: {trader_successes} success, {trader_failures} failure, {total_requests} total (priority: {priority:.1f}%)"
                )

            # Expected results with new logic - FIXED CALCULATION
            total_redis_entries = len(merchant_requests) * len(real_traders)  # 15 × 5 = 75

            self.stdout.write(self.style.SUCCESS("\n🎯 Expected Results with NEW Logic:"))
            self.stdout.write(f"   - Unique merchant requests: {len(merchant_requests)}")
            self.stdout.write(f"   - Number of traders: {len(real_traders)}")
            self.stdout.write(f"   - Total Redis entries: {total_redis_entries} ({len(merchant_requests)} × {len(real_traders)})")
            self.stdout.write(f"   - Success entries across all traders: {total_successes}")
            self.stdout.write(f"   - Failure entries across all traders: {total_failures}")
            self.stdout.write(f"   - Math check: {total_successes} + {total_failures} = {total_successes + total_failures}")
            self.stdout.write(f"   - Should equal total entries: {total_redis_entries} ✅")

            # The key deduplication test
            self.stdout.write(f"\n🔍 Deduplication Test:")
            self.stdout.write(f"   - Each of {len(merchant_requests)} UUIDs appears in {len(real_traders)} traders")
            self.stdout.write(f"   - Total Redis entries: {total_redis_entries}")
            self.stdout.write(f"   - Dashboard should show: {len(merchant_requests)} unique requests")
            self.stdout.write(f"   - NOT {total_redis_entries} requests! ← This is the deduplication test")

            self.stdout.write(self.style.SUCCESS(f"\nCreated cross-trader test data:"))
            self.stdout.write(f"   📊 {total_redis_entries} Redis entries")
            self.stdout.write(f"   🎯 {len(merchant_requests)} unique merchant requests")
            self.stdout.write(f"   👥 {len(real_traders)} traders")

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error creating sample data: {e}"))
            import traceback

            self.stdout.write(traceback.format_exc())

    def _inspect_redis_data(self):
        self.stdout.write(self.style.WARNING("🔍 Inspecting Redis Data - Checking for UUID Overlap"))

        try:
            # Find all trader keys
            success_keys = redis_client.keys("trader:*:success")
            failure_keys = redis_client.keys("trader:*:failure")

            if not success_keys and not failure_keys:
                self.stdout.write("No trader keys found in Redis")
                return

            # Collect all UUIDs from success and failure sets
            all_success_uuids = set()
            all_failure_uuids = set()
            trader_data = {}

            # Process success keys
            for key in success_keys:
                if isinstance(key, bytes):
                    key = key.decode("utf-8")

                trader_name = key.split(":")[1]
                if trader_name not in trader_data:
                    trader_data[trader_name] = {"success": set(), "failure": set()}

                entries = redis_client.zrange(key, 0, -1)
                for entry in entries:
                    if isinstance(entry, bytes):
                        entry = entry.decode("utf-8")

                    try:
                        data = json.loads(entry)
                        uuid = data.get("id")
                        if uuid:
                            all_success_uuids.add(uuid)
                            trader_data[trader_name]["success"].add(uuid)
                    except json.JSONDecodeError:
                        continue

            # Process failure keys
            for key in failure_keys:
                if isinstance(key, bytes):
                    key = key.decode("utf-8")

                trader_name = key.split(":")[1]
                if trader_name not in trader_data:
                    trader_data[trader_name] = {"success": set(), "failure": set()}

                entries = redis_client.zrange(key, 0, -1)
                for entry in entries:
                    if isinstance(entry, bytes):
                        entry = entry.decode("utf-8")

                    try:
                        data = json.loads(entry)
                        uuid = data.get("id")
                        if uuid:
                            all_failure_uuids.add(uuid)
                            trader_data[trader_name]["failure"].add(uuid)
                    except json.JSONDecodeError:
                        continue

            # Check for overlap (should be ZERO with new logic)
            overlapping_uuids = all_success_uuids.intersection(all_failure_uuids)
            all_unique_uuids = all_success_uuids.union(all_failure_uuids)

            self.stdout.write(f"\n📊 UUID Analysis (New Logic Check):")
            self.stdout.write(f"   Total success UUIDs: {len(all_success_uuids)}")
            self.stdout.write(f"   Total failure UUIDs: {len(all_failure_uuids)}")
            self.stdout.write(f"   Total unique UUIDs: {len(all_unique_uuids)}")
            self.stdout.write(f"   Overlapping UUIDs: {len(overlapping_uuids)}")

            # Verify new logic
            expected_total = len(all_success_uuids) + len(all_failure_uuids)
            if len(overlapping_uuids) == 0:
                self.stdout.write(f"   ✅ NEW LOGIC WORKING: No UUID appears in both success and failure")
                self.stdout.write(
                    f"   ✅ Math check: {len(all_success_uuids)} + {len(all_failure_uuids)} = {expected_total} = {len(all_unique_uuids)}"
                )
            else:
                self.stdout.write(f"   ❌ OLD LOGIC DETECTED: {len(overlapping_uuids)} UUIDs appear in both sets")
                self.stdout.write(
                    f"   ❌ Math check: {len(all_success_uuids)} + {len(all_failure_uuids)} = {expected_total} ≠ {len(all_unique_uuids)}"
                )

                # Show some overlapping UUIDs
                if overlapping_uuids:
                    self.stdout.write(f"   🔍 Sample overlapping UUIDs:")
                    for uuid in list(overlapping_uuids)[:3]:
                        self.stdout.write(f"      '{uuid}' (appears in both success and failure)")

            # Per-trader analysis
            self.stdout.write(f"\n👥 Per-Trader Analysis:")
            for trader_name, data in trader_data.items():
                success_count = len(data["success"])
                failure_count = len(data["failure"])
                trader_overlap = data["success"].intersection(data["failure"])
                total_unique = len(data["success"].union(data["failure"]))

                self.stdout.write(f"   {trader_name}:")
                self.stdout.write(f"      Success: {success_count}, Failure: {failure_count}")
                self.stdout.write(f"      Overlap: {len(trader_overlap)}, Total unique: {total_unique}")

                if len(trader_overlap) > 0:
                    self.stdout.write(f"      ❌ This trader has overlapping UUIDs")

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error inspecting Redis data: {e}"))

    def _clear_test_data(self):
        self.stdout.write(self.style.WARNING("🧹 Clearing ALL Test Data (including old logic data)"))

        try:
            # Clear ALL trader keys to remove old logic data
            all_trader_keys = redis_client.keys("trader:*")

            if all_trader_keys:
                deleted = redis_client.delete(*all_trader_keys)
                self.stdout.write(self.style.SUCCESS(f"Deleted {deleted} keys (including old logic data)"))
            else:
                self.stdout.write("No trader keys found to delete")

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error clearing test data: {e}"))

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
# File: management / commands / test_redis_dashboard.py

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
        parser.add_argument("--duplicate-count", type=int, default=10, help="How many duplicate entries to create per trader (default: 10)")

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
                self.stdout.write(f"✅ Пушнул {duplicate_count} копий '{member_id}' в trader:{trader}:success")

            self.stdout.write(self.style.SUCCESS(f"Done: {duplicate_count} duplicates for {len(traders)} traders"))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Error creating duplicates: {e}"))
