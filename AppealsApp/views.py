from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status, permissions, generics
from rest_framework.validators import ValidationError
from .models import Appeal
from .serializers import AppealSerializer, AppealStatusSerializer


class AppealViewSet(generics.ListCreateAPIView):
    serializer_class = AppealSerializer
    queryset = Appeal.objects.all()
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        request = self.request
        if request.user.groups.filter(name="Мерчант").exists():
            serializer.save()
        else:
            raise ValidationError("You must be a merchant to create appeals")

    @action(detail=True, methods=["get"])
    def check_status(self, request, pk=None):
        appeal = self.get_object()
        if appeal is None:
            raise ValidationError("Such appeal doesnt exist")

        if not (
            request.user.groups.filter(name="Мерчант").exists()
            or request.user.groups.filter(name="Трейдер").exists()
        ):
            raise ValidationError("Only merchants and traders can check appeal status")

        appeal_serializer = AppealStatusSerializer(appeal).data
        return Response(appeal_serializer, status=status.HTTP_200_OK)
