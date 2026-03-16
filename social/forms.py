from django import forms

from .models import Author, Entry


class AuthorProfileForm(forms.ModelForm):
    upload_image = forms.ImageField(required=False, label="Upload Profile Image")

    class Meta:
        model = Author
        fields = ["display_name", "description", "profile_image", "github"]


class EntryCreateForm(forms.ModelForm):
    attach_image = forms.ImageField(required=False, label="Attach Image")

    class Meta:
        model = Entry
        fields = ["title", "content", "content_type", "visibility"]


class ImageUploadForm(forms.ModelForm):
    class Meta:
        from .models import HostedImage
        model = HostedImage
        fields = ["file"]

