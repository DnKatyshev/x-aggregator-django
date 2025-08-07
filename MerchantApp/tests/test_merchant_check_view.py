# import hashlib
# import json
# import time
# import pytest
# from django.urls import reverse
# from django.utils import timezone
# from rest_framework.test import APIClient

# from MerchantApp.models import Merchant
# from django.contrib.auth import get_user_model

# URL_NAME = "check-signature"

# from MerchantApp.views import TIME_THRESHOLD


# @pytest.fixture
# def user_account(db):
#     """
#     Create a dummy user account with an `api_key` attribute.
#     """
#     User = get_user_model()
#     # assumes your User model has an `api_key` field; adapt as needed
#     return User.objects.create_user(username="testuser", password="password", api_key="topsecretkey123")


# @pytest.fixture
# def merchant(db, user_account):
#     """
#     Create a Merchant tied to our test user_account.
#     """
#     return Merchant.objects.create(
#         user_account=user_account,
#         is_active=True,
#     )


# @pytest.fixture
# def client():
#     return APIClient()


# def make_signature(sum_, invid, api_key, timestamp, merchant_id):
#     raw = f"{sum_}:{invid}:{api_key}:{timestamp}:{merchant_id}"
#     return hashlib.sha256(raw.encode()).hexdigest()


# class TestCheckSignatureView:
#     @pytest.fixture(autouse=True)
#     def setup(self, merchant, client):
#         self.merchant = merchant
#         self.client = client
#         self.url = reverse(URL_NAME)

#     def test_happy_path_returns_url(self):
#         now_ts = int(timezone.now().timestamp() * 1000)
#         sum_ = "1400.00"
#         invid = "test"
#         merchant_id = str(self.merchant.pk)
#         sig = make_signature(sum_, invid, self.merchant.user_account.api_key, now_ts, merchant_id)

#         resp = self.client.get(
#             self.url,
#             {
#                 "invid": invid,
#                 "sum": sum_,
#                 "merchant_id": merchant_id,
#                 "timestamp": now_ts,
#                 "signature": sig,
#             },
#         )

#         assert resp.status_code == 200, resp.content
#         data = resp.json()
#         assert data.get("ok") is True
#         assert "url" in data
#         # url should include your generated invid and same query params
#         assert f"sum={sum_}" in data["url"]
#         assert f"merchant_id={merchant_id}" in data["url"]

#     @pytest.mark.parametrize(
#         "params",
#         [
#             {},  # no params at all
#             {"invid": "x"},  # some but not all
#         ],
#     )
#     def test_missing_params_gives_400(self, params):
#         resp = self.client.get(self.url, params)
#         assert resp.status_code == 400

#     def test_expired_timestamp(self):
#         # timestamp older than threshold → 400
#         past_ts = int((timezone.now().timestamp() * 1000) - (TIME_THRESHOLD + 1))
#         sum_ = "100"
#         invid = "INV200"
#         merchant_id = str(self.merchant.pk)
#         sig = make_signature(sum_, invid, self.merchant.user_account.api_key, past_ts, merchant_id)

#         resp = self.client.get(
#             self.url,
#             {
#                 "invid": invid,
#                 "sum": sum_,
#                 "merchant_id": merchant_id,
#                 "timestamp": past_ts,
#                 "signature": sig,
#             },
#         )

#         assert resp.status_code == 400

#     def test_invalid_signature(self):
#         now_ts = int(timezone.now().timestamp() * 1000)
#         # compute a bad signature
#         bad_sig = "0" * 64

#         resp = self.client.get(
#             self.url,
#             {
#                 "invid": "INV300",
#                 "sum": "500",
#                 "merchant_id": str(self.merchant.pk),
#                 "timestamp": now_ts,
#                 "signature": bad_sig,
#             },
#         )

#         assert resp.status_code == 400
#         data = resp.json()
#         assert data.get("detail") == "Invalid signature"
