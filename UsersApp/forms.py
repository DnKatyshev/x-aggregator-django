from django import forms
from UsersApp.models import UserAccounts, UserGroup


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
    data = forms.CharField(label="Input Data", widget=forms.Textarea)
