from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Review, Sale, Customer, phone_validator
from datetime import date


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ['product', 'rating', 'text']
        widgets = {
            'rating': forms.RadioSelect(),
            'text': forms.Textarea(attrs={'rows': 4}),
        }


class SaleForm(forms.ModelForm):
    promo_code = forms.CharField(
        max_length=50, 
        required=False,
        label='Промокод (если есть)'
    )
    
    class Meta:
        model = Sale
        fields = ['quantity', 'pickup_point']
    
    def __init__(self, *args, **kwargs):
        self.product = kwargs.pop('product', None)
        super().__init__(*args, **kwargs)
        if self.product:
            self.fields['quantity'].widget.attrs.update({
                'min': 1,
                'max': self.product.stock
            })
    
    def clean_quantity(self):
        quantity = self.cleaned_data['quantity']
        if quantity < 1:
            raise forms.ValidationError('Количество должно быть не меньше 1.')
        if self.product and quantity > self.product.stock:
            raise forms.ValidationError('Недостаточно товара на складе!')
        return quantity


class CustomerRegistrationForm(UserCreationForm):
    phone = forms.CharField(
        max_length=20, 
        validators=[phone_validator],
        label='Телефон'
    )
    address = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 3}),
        label='Адрес доставки'
    )
    birth_date = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date'}),
        label='Дата рождения'
    )
    
    class Meta:
        model = User
        fields = ('username', 'email', 'password1', 'password2')
        # Убрали phone, address, birth_date — они не поля User!
    
    def clean_birth_date(self):
        birth_date = self.cleaned_data['birth_date']
        today = date.today()
        age = today.year - birth_date.year - (
            (today.month, today.day) < (birth_date.month, birth_date.day)
        )
        if age < 18:
            raise forms.ValidationError('Вам должно быть 18 лет или больше!')
        return birth_date