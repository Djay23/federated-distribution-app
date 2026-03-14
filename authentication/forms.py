from django import forms
from django.core.exceptions import ValidationError
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password

#cleaned_data is a dict of validated form values

#creates model form meaning its directly connected to db
class RegisterForm(forms.ModelForm):
    #basically telling django to expect a field named password and treat it as a hidden input
    password = forms.CharField(
        widget=forms.PasswordInput()
    )

    #confirms its the same password
    password_confirm = forms.CharField(
        widget=forms.PasswordInput()
    )

    class Meta:
        model = User #which db table the form is tied to
        fields = ('username', 'email', 'first_name', 'last_name') #defined password above for hashing security

    def clean_username(self):
        '''
        called automatically cause field name is "username"
        '''
        username = self.cleaned_data.get('username') 
        if User.objects.filter(username=username).exists():
            raise ValidationError(
                f'{username} is taken. Please try a different username!'
            )
        return username
    
    def clean_password(self):
        '''
        makes sure password is strong using djangos password rules
        '''
        password = self.cleaned_data.get('password')
        validate_password(password) #will automatically raise value error if weak
        return password


    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise ValidationError(
                f'{email} is taken. Please try a different email!'
            )
        return email 

    def clean(self):
        cleaned_data = super().clean() #makes sure everything in parent classes (model.modelform) is maintained (lives in django)
        password = cleaned_data.get("password")
        password_confirm = cleaned_data.get("password_confirm")

        if password and password_confirm and password != password_confirm:
            raise ValidationError("Passwords do not match.")

        return cleaned_data