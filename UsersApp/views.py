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
        if form.is_valid():
            form.save()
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
        if form.is_valid():
            data = form.cleaned_data.get("stock_market")
            encoded = base64.b64encode(data.encode("utf-8")).decode("utf-8")
            return self.render_to_response(self.get_context_data(form=form, encoded=encoded))
        else:
            return self.render_to_response(self.get_context_data(form=form))
