from django import forms
from django.core.exceptions import ValidationError
from django.urls import reverse_lazy
from django.views.generic import FormView, TemplateView
from django.shortcuts import redirect
import base64
from .models import UserTwoFactorAuthData, UserAccounts
from .forms import AdminRegistrationForm, AgentUrlGenerationForm
from .otp import user_two_factor_auth_data_create
from django.contrib import messages
import json
from agents.models import Agent
from django.utils import timezone
import hashlib
from .utils import clean_and_decode_agent_code, create_merchant_with_agent_data, create_trader_with_agent_data
from MerchantApp.models import Merchant


class AdminSetupTwoFactorAuthView(TemplateView):
    template_name = "admin/setup_2fa.html"

    def post(self, request):
        context = {}
        user = request.user

        try:
            two_factor_auth_data = user_two_factor_auth_data_create(user=user)
            otp_secret = two_factor_auth_data.otp_secret

            context["otp_secret"] = otp_secret
            context["qr_code"] = two_factor_auth_data.generate_qr_code(name=user.email)
        except ValidationError as exc:
            context["form_errors"] = exc.messages

        return self.render_to_response(context)


class AdminConfirmTwoFactorAuthView(FormView):
    template_name = "admin/confirm_2fa.html"
    success_url = reverse_lazy("admin:index")

    class Form(forms.Form):
        otp = forms.CharField(required=True)

        def clean_otp(self):
            self.two_factor_auth_data = UserTwoFactorAuthData.objects.filter(user=self.user).first()

            if self.two_factor_auth_data is None:
                raise ValidationError("2FA not set up.")

            otp = self.cleaned_data.get("otp")

            if not self.two_factor_auth_data.validate_otp(otp):
                raise ValidationError("Invalid 2FA code.")

            return otp

    def get_form_class(self):
        return self.Form

    def get_form(self, *args, **kwargs):
        form = super().get_form(*args, **kwargs)

        form.user = self.request.user

        return form

    def form_valid(self, form):
        form.two_factor_auth_data.rotate_session_identifier()

        self.request.session["2fa_token"] = str(form.two_factor_auth_data.session_identifier)

        return super().form_valid(form)


class AdminRegistrationView(TemplateView):
    template_name = "admin/register.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = kwargs.get("form") or AdminRegistrationForm()
        return context

    def post(self, request, *args, **kwargs):
        form = AdminRegistrationForm(request.POST)
        agent_code = request.GET.get("agent")
        agent_data = clean_and_decode_agent_code(agent_code) if agent_code else {}
        agent = Agent.objects.filter(id=agent_data["agent"]).first()
        if agent is None:
            messages.success(request, "Данный агент не найден.")
            return redirect("custom_admin:login")
        signature_check = hashlib.sha256(f"{agent.id}:{agent.user_account.api_key}:{agent_data['timestamp']}".encode("utf-8")).hexdigest()
        if signature_check != agent_data["signature"]:
            messages.success(request, "Неверная сигнатура.")
            return redirect("custom_admin:login")
        if form.is_valid():
            user = form.save()
            if agent_data.get("type") == "merchant":
                create_merchant_with_agent_data(user, agent_data, agent)
            elif agent_data.get("type") == "trader":
                create_trader_with_agent_data(user, agent_data, agent)

            messages.success(request, "Пользователь успешно зарегистрирован.")
            return redirect("custom_admin:login")
        else:
            return self.render_to_response(self.get_context_data(form=form))


class AgentUrlGenerationsView(TemplateView):
    template_name = "admin/agent_url_generation.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = kwargs.get("form") or AgentUrlGenerationForm()
        return context

    def post(self, request, *args, **kwargs):
        form = AgentUrlGenerationForm(request.POST)
        agent = Agent.objects.filter(user_account=request.user).first()
        if agent is None:
            return redirect("custom_admin:login")

        if form.is_valid():
            data = form.cleaned_data
            data["agent"] = str(agent.id)
            data["stock_market"] = data["stock_market"].id if data["stock_market"] else None
            data["asset"] = data["asset"].id if data["asset"] else None
            data["ways"] = [way.id for way in data["ways"]] if data["ways"] else None
            data["direction"] = data["direction"].id if data["direction"] else None
            data["timestamp"] = str(int(timezone.now().timestamp()))
            data["signature"] = hashlib.sha256(
                f"{agent.id}:{request.user.api_key}:{str(int(timezone.now().timestamp()))}".encode("utf-8")
            ).hexdigest()
            json_data = json.dumps(data, ensure_ascii=False)
            encoded = base64.urlsafe_b64encode(json_data.encode("utf-8")).decode("utf-8")
            encoded = "https://goatx.me/admin/register/?agent=" + "RpdGxlI" + encoded + "MzAyNmR"
            return self.render_to_response(self.get_context_data(form=form, encoded=encoded))
        else:
            return self.render_to_response(self.get_context_data(form=form))
