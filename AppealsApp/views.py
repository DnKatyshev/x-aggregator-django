# views.py
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import Appeal
from .serializers import AppealSerializer

class AppealViewSet(viewsets.ModelViewSet):
    serializer_class = AppealSerializer
    queryset = Appeal.objects.all()
    
    def get_queryset(self):
        user = self.request.user
        # Для админа и саппорта – видны все заявки
        if user.is_staff or user.groups.filter(name__in=['support', 'admin']).exists():
            return Appeal.objects.all()
        # Для трейдера и мерчанта – только свои апелляции
        elif user.groups.filter(name__in=['trader', 'merchant']).exists():
            return Appeal.objects.filter(user=user)
        return Appeal.objects.none()

    def perform_create(self, serializer):
        # При создании апелляции пользователь привязывается автоматически
        serializer.save(user=self.request.user)

    @action(detail=True, methods=['post'])
    def confirm(self, request, pk=None):
        """
        Подтверждение апелляции с возможностью изменения суммы и (если нужно) срока действия.
        Доступно только для админа и саппорта.
        """
        appeal = self.get_object()
        if not (request.user.is_staff or request.user.groups.filter(name__in=['support', 'admin']).exists()):
            return Response({'detail': 'Not authorized.'}, status=status.HTTP_403_FORBIDDEN)
        new_sum = request.data.get('sum')
        expiration_date = request.data.get('expiration_date')  # если срок действия хранится в модели
        if new_sum is not None:
            appeal.sum = new_sum
        # Если требуется хранить срок действия – рекомендуется добавить поле (например, expiration_date)
        if expiration_date and hasattr(appeal, 'expiration_date'):
            appeal.expiration_date = expiration_date
        appeal.status = Appeal.Status.APPROVED
        appeal.save()
        serializer = self.get_serializer(appeal)
        return Response(serializer.data)

    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        """
        Отклонение апелляции.
        Доступно только для админа и саппорта.
        """
        appeal = self.get_object()
        if not (request.user.is_staff or request.user.groups.filter(name__in=['support', 'admin']).exists()):
            return Response({'detail': 'Not authorized.'}, status=status.HTTP_403_FORBIDDEN)
        appeal.status = Appeal.Status.CANCELLED
        appeal.save()
        serializer = self.get_serializer(appeal)
        return Response(serializer.data)
