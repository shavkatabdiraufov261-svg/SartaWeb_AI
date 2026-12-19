from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Profile


class RegisterForm(UserCreationForm):
    username = forms.CharField(
        required=False,
        widget=forms.HiddenInput()
    )

    email = forms.EmailField(
        widget=forms.EmailInput(attrs={
            "class": "form-control",
            "placeholder": "Email"
        })
    )

    password1 = forms.CharField(
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Parol"
        })
    )

    password2 = forms.CharField(
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Parolni tasdiqlang"
        })
    )

    class Meta:
        model = User
        fields = ["username", "email", "password1", "password2"]

    def clean_email(self):
        email = self.cleaned_data["email"].strip()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Bu email bilan hisob allaqachon mavjud. Iltimos, “Kirish” orqali kiring.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)

        user.email = self.cleaned_data["email"]

        raw_username = self.cleaned_data["email"].split("@")[0]

        username = raw_username

        i = 1

        while User.objects.filter(username=username).exists():
            username = f"{raw_username}{i}"
            i += 1

        user.username = username

        if commit:
            user.save()

        return user


class LoginForm(forms.Form):
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={
            "class": "form-control",
            "placeholder": "Email"
        })
    )

    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Parol"
        })
    )

    error_messages = {
        "invalid_login": "Email yoki parol noto'g'ri.",
        "inactive": "Hisob faol emas."
    }

    def __init__(self, *args, **kwargs):
        self.user_cache = None
        super().__init__(*args, **kwargs)

    def clean(self):
        email = self.cleaned_data.get("email")
        password = self.cleaned_data.get("password")

        if email and password:
            UserModel = get_user_model()

            user = UserModel.objects.filter(email__iexact=email).first()

            if user is None:
                raise forms.ValidationError(
                    self.error_messages["invalid_login"]
                )

            self.user_cache = authenticate(
                username=user.username,
                password=password
            )

            if self.user_cache is None:
                raise forms.ValidationError(
                    self.error_messages["invalid_login"]
                )

        return self.cleaned_data

    def get_user(self):
        return self.user_cache


def _text(placeholder, **extra):
    return forms.TextInput(attrs={"class": "form-control", "placeholder": placeholder, **extra})


class LocationMixin(forms.Form):
    """Xaritadan tanlangan joy (koordinatalar)."""
    latitude = forms.FloatField(required=False, widget=forms.HiddenInput(attrs={"id": "id_latitude"}))
    longitude = forms.FloatField(required=False, widget=forms.HiddenInput(attrs={"id": "id_longitude"}))

    def clean(self):
        data = super().clean()
        lat, lng = data.get("latitude"), data.get("longitude")
        if (lat is None) != (lng is None):
            raise forms.ValidationError("Joylashuvni xaritadan qaytadan tanlang.")
        if lat is not None and not (-90 <= lat <= 90 and -180 <= lng <= 180):
            raise forms.ValidationError("Joylashuv noto‘g‘ri. Xaritadan qaytadan tanlang.")
        return data


class BarberRegisterForm(LocationMixin, RegisterForm):
    shop_name = forms.CharField(label="Sartaroshxona nomi", max_length=120, widget=_text("Masalan: Sarta Barber"))
    full_name = forms.CharField(label="Ism va familiya", max_length=120, widget=_text("Ism va familiyangiz"))
    phone = forms.CharField(label="Telefon raqami", max_length=30, widget=_text("+998 ..."))
    address = forms.CharField(label="Manzil", max_length=200, required=False, widget=_text("Shahar, ko‘cha"))
    photo = forms.ImageField(label="Profil rasmi", required=False)
    experience_years = forms.IntegerField(
        label="Ish tajribasi (yil)",
        required=False,
        min_value=0,
        max_value=80,
        widget=forms.NumberInput(attrs={"class": "form-control", "placeholder": "Masalan: 5", "min": 0, "max": 80}),
    )
    bio = forms.CharField(
        label="O‘zingiz haqingizda",
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 4, "placeholder": "Mutaxassisligingiz va tajribangiz"}),
    )
    diplomas = forms.CharField(
        label="Diplom va sertifikatlar",
        required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 4, "placeholder": "Har bir diplom yoki sertifikatni yangi qatordan yozing"}),
    )

    extra_order = ["shop_name", "full_name", "phone", "address", "photo", "experience_years", "bio", "diplomas"]
    role = Profile.ROLE_BARBER

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            Profile.objects.update_or_create(user=user, defaults={
                "role": self.role,
                "shop_name": self.cleaned_data["shop_name"],
                "full_name": self.cleaned_data["full_name"],
                "phone": self.cleaned_data["phone"],
                "address": self.cleaned_data.get("address", ""),
                "latitude": self.cleaned_data.get("latitude"),
                "longitude": self.cleaned_data.get("longitude"),
                "photo": self.cleaned_data.get("photo"),
                "experience_years": self.cleaned_data.get("experience_years"),
                "bio": self.cleaned_data.get("bio", ""),
                "diplomas": self.cleaned_data.get("diplomas", ""),
            })
        return user


class ClientRegisterForm(RegisterForm):
    full_name = forms.CharField(label="Ism va familiya", max_length=120, widget=_text("Ism va familiyangiz"))
    phone = forms.CharField(label="Telefon raqami", max_length=30, widget=_text("+998 ..."))

    extra_order = ["full_name", "phone"]
    role = Profile.ROLE_CLIENT

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            Profile.objects.update_or_create(user=user, defaults={
                "role": self.role,
                "full_name": self.cleaned_data["full_name"],
                "phone": self.cleaned_data["phone"],
            })
        return user
