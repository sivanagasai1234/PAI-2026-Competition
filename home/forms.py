from django import forms
from django.core.exceptions import ValidationError
from home.models import User, State
from home.utils import validate_phone_number, validate_strong_password, validate_audition_image

class RegistrationForm(forms.ModelForm):
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control rounded-pill',
            'placeholder': 'Password (min 6 characters)',
        }),
        validators=[validate_strong_password],
        help_text="Password must be at least 6 characters."
    )
    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control rounded-pill',
            'placeholder': 'Confirm your password',
        })
    )
    door_no = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control rounded-pill', 'placeholder': 'Door / Flat No'})
    )
    apartment_lane = forms.CharField(
        max_length=255,
        widget=forms.TextInput(attrs={'class': 'form-control rounded-pill', 'placeholder': 'Apartment / Lane'})
    )
    honours = forms.CharField(
        max_length=255,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control rounded-pill',
            'placeholder': 'Honours (separated by commas, e.g. FIIPC, ARPS, AFIP)',
        })
    )
    location = forms.CharField(
        max_length=255,
        required=True,
        error_messages={'required': 'Location field is required.'},
        widget=forms.TextInput(attrs={'class': 'form-control rounded-pill', 'placeholder': 'Location'})
    )
    state = forms.ModelChoiceField(
        queryset=State.objects.all(),
        empty_label="Select State",
        widget=forms.Select(attrs={'class': 'form-select rounded-pill'})
    )

    class Meta:
        model = User
        fields = ['full_name', 'honours', 'email', 'phone', 'city', 'pincode']
        widgets = {
            'full_name': forms.TextInput(attrs={'class': 'form-control rounded-pill', 'placeholder': 'Full Name'}),
            'email': forms.EmailInput(attrs={'class': 'form-control rounded-pill', 'placeholder': 'Email Address'}),
            'phone': forms.TextInput(attrs={'class': 'form-control rounded-pill', 'placeholder': 'Phone Number (e.g. +919876543210)'}),
            'city': forms.TextInput(attrs={'class': 'form-control rounded-pill', 'placeholder': 'City'}),
            'pincode': forms.TextInput(attrs={'class': 'form-control rounded-pill', 'placeholder': 'Pincode'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from home.models import Utilities
        util = Utilities.objects.order_by("-id").first()
        limit = util.max_honours if util else 3
        number_words = {1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six', 7: 'seven', 8: 'eight', 9: 'nine', 10: 'ten'}
        limit_word = number_words.get(limit, str(limit))
        self.fields['honours'].widget.attrs['placeholder'] = f"Please enter {limit_word} honours (separated by commas, e.g. FIIPC, ARPS, AFIP)"

    def clean_email(self):
        email = self.cleaned_data.get('email').strip().lower()
        if '@' not in email or '.' not in email:
            raise ValidationError("Please enter a valid email address.")
        if User.objects.filter(email=email, statuscode=1).exists():
            raise ValidationError(f"User already exist with this same {email}")
        return email

    def clean_phone(self):
        phone = self.cleaned_data.get('phone').strip()
        if not phone.isdigit() or len(phone) != 10:
            raise ValidationError("Mobile number must be exactly 10 digits.")
        if User.objects.filter(phone=phone, statuscode=1).exists():
            raise ValidationError(f"User already exist with this same {phone}")
        return phone

    def clean_pincode(self):
        pincode = self.cleaned_data.get('pincode').strip()
        if not pincode.isdigit() or len(pincode) != 6:
            raise ValidationError("Pincode must be exactly 6 digits.")
        return pincode

    def clean_honours(self):
        honours = self.cleaned_data.get('honours', '').strip()
        if not honours:
            raise ValidationError("Honours field is required.")
        
        # Split by comma and filter out empty strings
        parts = [p.strip() for p in honours.split(',') if p.strip()]
        
        from home.models import Utilities
        util = Utilities.objects.order_by("-id").first()
        limit = util.max_honours if util else 3
        
        if len(parts) != limit:
            raise ValidationError(f"Please enter exactly {limit} honours (separated by commas, e.g. FIIPC, ARPS, AFIP).")
        
        return ", ".join(parts).upper()

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        confirm_password = cleaned_data.get("confirm_password")

        if password and confirm_password and password != confirm_password:
            self.add_error('confirm_password', "Passwords do not match.")
        
        # Uppercase all string fields except email
        for key, value in list(cleaned_data.items()):
            if isinstance(value, str) and key not in ('password', 'confirm_password'):
                if key == 'email':
                    cleaned_data[key] = value.lower()
                else:
                    cleaned_data[key] = value.upper()
        
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        door = self.cleaned_data.get('door_no', '').strip().upper()
        lane = self.cleaned_data.get('apartment_lane', '').strip().upper()
        location = self.cleaned_data.get('location', '').strip().upper()
        state_obj = self.cleaned_data.get('state')
        state_name = state_obj.name.upper() if state_obj else ''
        city = self.cleaned_data.get('city', '').strip().upper()
        pincode = self.cleaned_data.get('pincode', '').strip().upper()

        user.state = state_name

        address_parts = [door, lane, location, city, state_name, pincode]
        filtered_parts = [p for p in address_parts if p]
        user.address = ", ".join(filtered_parts).upper()
        
        user.full_name = user.full_name.upper()
        user.email = user.email.lower()
        user.city = user.city.upper()
        user.pincode = user.pincode.upper()

        if commit:
            user.save()
        return user


class LoginForm(forms.Form):
    email = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'form-control rounded-pill',
            'placeholder': 'Email Address or Username',
        })
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control rounded-pill',
            'placeholder': 'Password',
        })
    )

    def clean_password(self):
        password = self.cleaned_data.get('password')
        if len(password) < 6:
            raise ValidationError("Password must be at least 6 characters.")
        return password


class GalleryUploadForm(forms.Form):
    image_one = forms.ImageField(
        widget=forms.ClearableFileInput(attrs={
            'class': 'form-control rounded-3',
            'accept': 'image/jpeg'
        })
    )
    description_one = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control rounded-3',
            'rows': 3,
            'maxlength': '50',
            'placeholder': 'Enter description for image one (max 50 chars)...'
        })
    )
    image_two = forms.ImageField(
        widget=forms.ClearableFileInput(attrs={
            'class': 'form-control rounded-3',
            'accept': 'image/jpeg'
        }),
        required=False
    )
    description_two = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control rounded-3',
            'rows': 3,
            'maxlength': '50',
            'placeholder': 'Enter description for image two (max 50 chars)...'
        }),
        required=False
    )

    def clean_image_one(self):
        img = self.cleaned_data.get('image_one')
        if not img:
            raise forms.ValidationError("First image is required.")
        validate_audition_image(img)
        return img

    def clean_image_two(self):
        img = self.cleaned_data.get('image_two')
        if img:
            validate_audition_image(img)
        return img

    def clean_description_one(self):
        desc = self.cleaned_data.get('description_one', '').strip()
        if not desc:
            raise forms.ValidationError("Description for first image is required.")
        if len(desc) > 50:
            raise forms.ValidationError("Description must not exceed 50 characters.")
        return desc

    def clean_description_two(self):
        desc = self.cleaned_data.get('description_two', '').strip()
        if desc and len(desc) > 50:
            raise forms.ValidationError("Description must not exceed 50 characters.")
        return desc

    def clean(self):
        cleaned_data = super().clean()
        img2 = cleaned_data.get('image_two')
        desc2 = cleaned_data.get('description_two', '').strip()

        if img2 and not desc2:
            self.add_error('description_two', "Description for second image is required when uploading two images.")
        if desc2 and not img2:
            self.add_error('image_two', "Second image is required when providing its description.")
        return cleaned_data
