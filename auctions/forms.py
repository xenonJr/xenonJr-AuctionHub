# auctions/forms.py

from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.utils import timezone
from .models import User, Item, Auction


# ==================== AUTH FORMS ====================

class UserRegistrationForm(forms.ModelForm):
    """Form for user registration with password confirmation."""

    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Password (min 8 characters)',
        }),
        min_length=8,
    )
    password_confirm = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Confirm Password',
        }),
        label='Confirm Password',
    )
    role = forms.ChoiceField(
        choices=[('bidder', 'Bidder'), ('seller', 'Seller')],
        widget=forms.Select(attrs={'class': 'form-select'}),
        initial='bidder',
    )

    class Meta:
        model = User
        fields = ['email', 'username', 'first_name', 'last_name', 'role']
        widgets = {
            'email':      forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Email address'}),
            'username':   forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Username'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First Name'}),
            'last_name':  forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last Name'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        pwd  = cleaned_data.get('password')
        pwd2 = cleaned_data.get('password_confirm')
        if pwd and pwd2 and pwd != pwd2:
            raise forms.ValidationError('Passwords do not match.')
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
        return user


class EmailAuthenticationForm(AuthenticationForm):
    """
    Login form that uses EMAIL as the username field.
    The User model sets USERNAME_FIELD = 'email', so Django's
    authenticate() call needs 'username' kwarg = the email value.
    """
    username = forms.EmailField(
        label='Email',
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'your@email.com',
            'autofocus': True,
        }),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Password',
        })
    )


# ==================== ITEM / AUCTION FORMS ====================

class ItemForm(forms.ModelForm):
    """Form for creating / editing an Item."""

    class Meta:
        model = Item
        fields = ['title', 'description', 'condition', 'image_url']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Item title',
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Describe the item…',
            }),
            'condition': forms.Select(attrs={'class': 'form-select'}),
            'image_url': forms.URLInput(attrs={
                'class': 'form-control',
                'placeholder': 'https://…  (optional)',
            }),
        }


class AuctionCreateForm(forms.ModelForm):
    """
    Form for creating a new Auction.
    The seller and item are set in the view, not here.
    """

    class Meta:
        model = Auction
        fields = [
            'start_time', 'end_time',
            'starting_price', 'reserve_price',
            'min_bid_increment', 'category',
        ]
        widgets = {
            'start_time': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local',
            }),
            'end_time': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local',
            }),
            'starting_price': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0.01',
                'placeholder': '0.00',
            }),
            'reserve_price': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0.01',
                'placeholder': '0.00 (optional)',
            }),
            'min_bid_increment': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0.01',
                'placeholder': '5.00',
            }),
            'category': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. Electronics',
            }),
        }

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get('start_time')
        end   = cleaned_data.get('end_time')
        if start and end:
            if start >= end:
                raise forms.ValidationError('End time must be after start time.')
            if start < timezone.now():
                raise forms.ValidationError('Start time cannot be in the past.')
        return cleaned_data


class BidForm(forms.Form):
    """Simple form for placing a bid."""
    amount = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        widget=forms.NumberInput(attrs={
            'class': 'form-control form-control-lg',
            'step': '0.01',
            'placeholder': 'Your bid amount',
        }),
    )


class ProfileUpdateForm(forms.ModelForm):
    """Form for updating user profile details."""

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'phone', 'address', 'bio']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name':  forms.TextInput(attrs={'class': 'form-control'}),
            'phone':   forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+1 555 …'}),
            'address': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'bio':     forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'maxlength': 500}),
        }