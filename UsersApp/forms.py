from django import forms
from UsersApp.models import UserAccounts, UserGroup
from MainApp.models import Assets, Directions, StockMarkets, Way

class AdminRegistrationForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput(attrs={"class": "wide-input"}), label="Пароль")
    group = forms.ModelChoiceField(
        queryset=UserGroup.objects.all(),
        required=False,
        widget=forms.Select(attrs={"class": "wide-input"}),
        label="Группа",
    )

    class Meta:
        model = UserAccounts
        fields = ["username", "email", "password", "group"]
        widgets = {
            "username": forms.TextInput(attrs={"class": "wide-input"}),
            "email": forms.EmailInput(attrs={"class": "wide-input"}),
        }

    def clean_username(self):
        username = self.cleaned_data["username"]
        if UserAccounts.objects.filter(username=username).exists():
            raise forms.ValidationError("Пользователь с таким именем уже существует.")
        return username

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        print(self.cleaned_data)
        if self.cleaned_data.get("group"):
            print([self.cleaned_data["group"]])
            user.groups.set([self.cleaned_data["group"]])
        return user


class AgentUrlGenerationForm(forms.Form):
    TYPE_CHOICES = [
        ("merchant", "Мерчант"),
        ("trader", "Платежка/Трейдер"),
    ]

    type = forms.ChoiceField(
        label="Выберите тип",
        choices=TYPE_CHOICES,
        widget=forms.RadioSelect, 
    )
    title = forms.CharField(max_length=255, label="Название")
    fee = forms.FloatField(label="Комиссия", required=False,)
    stock_market = forms.ModelChoiceField(
        label="Биржа",
        queryset=StockMarkets.objects.all(),
        empty_label="Выберите систему",
        required=False,
    )
    asset = forms.ModelChoiceField(
        label="Актив",
        queryset=Assets.objects.all(),
        empty_label="Выберите актив",
        required=False,
    )
    ways = forms.ModelMultipleChoiceField(
        queryset=Way.objects.all(),
        widget=forms.CheckboxSelectMultiple,
        label="Выберите способы перевода",
        required=False,
    )
    direction = forms.ModelChoiceField(
        label="Направление",
        queryset=Directions.objects.all(),
        empty_label="Выберите направление",
        required=False,
    )
    min_amount = forms.FloatField(default=0.00, verbose_name="Минимальная сумма")
    max_amount = forms.FloatField(default=0.00, verbose_name="Максимальная сумма")
