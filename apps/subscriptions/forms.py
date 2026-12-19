from django import forms

MAX_SIZE = 10 * 1024 * 1024  # 10 MB (Telegram ham shundan kattasini qabul qilmaydi)


class PaymentForm(forms.Form):
    screenshot = forms.ImageField(
        label='Chek rasmi',
        error_messages={
            'required': 'Iltimos, chek rasmini yuklang.',
            'invalid_image': 'Bu fayl rasm emas. Iltimos, chekning skrinshotini yuklang.',
        },
    )

    def clean_screenshot(self):
        f = self.cleaned_data['screenshot']
        if f.size > MAX_SIZE:
            raise forms.ValidationError('Rasm hajmi 10 MB dan oshmasin.')
        return f
