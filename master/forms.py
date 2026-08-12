from django import forms
from django.core.exceptions import ValidationError
from home.models import Utilities, EventDuration

class MasterLoginForm(forms.Form):
    username = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'form-control rounded-pill',
            'placeholder': 'Enter master-admin username/email',
        })
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control rounded-pill',
            'placeholder': 'Enter master-admin password',
        })
    )


class UtilitiesForm(forms.ModelForm):
    reason = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control rounded-3',
            'placeholder': 'Specify reason for parameter adjustment...',
            'rows': 3
        }),
        required=True,
        help_text="Please document the business reason for audit records."
    )

    class Meta:
        model = Utilities
        fields = [
            'min_file_size',
            'max_file_size',
            'amount',
            'max_honours'
        ]
        widgets = {
            'min_file_size': forms.NumberInput(attrs={'class': 'form-control rounded-pill', 'placeholder': 'Min file size (MB)'}),
            'max_file_size': forms.NumberInput(attrs={'class': 'form-control rounded-pill', 'placeholder': 'Max file size (MB)'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control rounded-pill', 'placeholder': 'Audition fee (e.g. 1.00)'}),
            'max_honours': forms.NumberInput(attrs={'class': 'form-control rounded-pill', 'placeholder': 'Max Honours count'}),
        }

    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        if amount < 0:
            raise ValidationError("Entry amount cannot be negative.")
        return amount

    def clean_max_honours(self):
        max_honours = self.cleaned_data.get('max_honours')
        if max_honours is None or max_honours <= 0:
            raise ValidationError("Max honours count must be at least 1.")
        return max_honours

    def clean(self):
        cleaned_data = super().clean()
        min_file_size = cleaned_data.get('min_file_size')
        max_file_size = cleaned_data.get('max_file_size')

        if min_file_size is not None and min_file_size <= 0:
            self.add_error('min_file_size', "Min file size must be greater than zero.")
        if max_file_size is not None and max_file_size <= 0:
            self.add_error('max_file_size', "Max file size must be greater than zero.")

        if min_file_size is not None and max_file_size is not None and max_file_size < min_file_size:
            self.add_error('max_file_size', "Max file size cannot be less than min file size.")

        return cleaned_data


class EventDurationForm(forms.ModelForm):
    reason = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control rounded-3',
            'placeholder': 'Specify reason for date adjustment...',
            'rows': 3
        }),
        required=True,
        help_text="Please document the business reason for audit records."
    )

    class Meta:
        model = EventDuration
        fields = ['start_date', 'end_date']
        widgets = {
            'start_date': forms.DateTimeInput(attrs={'class': 'form-control rounded-pill', 'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
            'end_date': forms.DateTimeInput(attrs={'class': 'form-control rounded-pill', 'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
        }

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')

        if start_date and end_date and start_date >= end_date:
            raise ValidationError("Start date must be strictly before end date.")
        return cleaned_data
