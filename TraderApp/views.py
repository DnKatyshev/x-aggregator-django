from rest_framework.response import Response
from rest_framework.decorators import api_view
from .models import TraderDetails, TraderContract, Directions
from rest_framework.decorators import api_view
from rest_framework.response import Response
import requests
from .models import Trader

#Эндпоинт для передачи реквизитов по нужному направлению
@api_view(['GET'])
def get_active_trader_details(request):
    direction_id = request.GET.get("direction_id")
    if not direction_id:
        return Response({"error": "direction_id is required"}, status=400)

    try:
        direction = Directions.objects.get(id=direction_id)
    except Directions.DoesNotExist:
        return Response({"error": "Invalid direction_id"}, status=404)

    active_traders = TraderContract.objects.filter(direction=direction).values_list("trader", flat=True)
    active_details = TraderDetails.objects.filter(is_details_active=True, trader__id__in=active_traders)

    data = [
        {"fio": detail.fio, "card_number": detail.card_number, "phone_number": detail.phone_number}
        for detail in active_details
    ]

    return Response(data)


# передаём валюты
@api_view(["POST"])
def send_order_data(request):
    trader_id = request.data.get("trader_id")
    order_data = request.data.get("order_data")

    if not trader_id or not order_data:
        return Response({"error": "trader_id and order_data are required"}, status=400)

    try:
        trader = Trader.objects.get(id=trader_id)
        if not trader.address_sent:
            return Response({"error": "Trader has no address_sent callback"}, status=400)
    except Trader.DoesNotExist:
        return Response({"error": "Trader not found"}, status=404)

    response = requests.post(trader.address_sent, json=order_data)

    if response.status_code == 200:
        return Response({"message": "Order sent successfully"})
    return Response({"error": "Failed to send order"}, status=500)


