# import pytest
# from django.test import Client
# from django.urls import reverse

# from MerchantApp.models import Merchant
# from UsersApp.models import UserAccounts


# @pytest.mark.django_db
# def test_merchant_model_has_return_url_field():
#     # Проверяем, что в модели Merchant есть атрибут return_url
#     assert hasattr(Merchant, "return_url"), "Модель Merchant должна иметь поле return_url"


# @pytest.mark.django_db
# def test_flow_redirects_to_return_url(monkeypatch):
#     # 1) Создаём тестового пользователя и мерчанта с заполненным return_url
#     user = UserAccounts.objects.create_user(username="testuser", password="pass")
#     merchant = Merchant.objects.create(user_account=user, name="GOATXtestMerch", return_url="http://127.0.0.1:8000/")

#     # 2) Подменяем ответ флоу‑логики, если нужно, или просто вызываем view
#     client = Client()
#     # Предположим, что у тебя есть URL с именем 'merchant-check-complete',
#     # который завершает flow и делает редирект:
#     url = reverse("merchant-check-complete", kwargs={"merchant_id": merchant.id})

#     # 3) Делаем запрос в view
#     response = client.get(url)

#     # 4) Проверяем, что происходит редирект (302) и Location совпадает с return_url
#     assert response.status_code == 302, "Ожидается редирект (302)"
#     assert response["Location"] == merchant.return_url, f"Пользователь должен перенаправляться на {merchant.return_url}"
