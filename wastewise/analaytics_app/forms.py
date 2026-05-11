from .models import Barangay, WasteType, WasteCollection, Landfill
from django import forms

class BarangayForm(forms.ModelForm):
    class Meta:
        model = Barangay
        fields = '__all__'

class WasteTypeForm(forms.ModelForm):
    class Meta:
        model = WasteType
        fields = '__all__'

class WasteCollectionForm(forms.ModelForm):
    class Meta:
        model = WasteCollection
        fields = '__all__'
        widgets = {
            'collection_date': forms.DateInput(attrs={'type': 'date'})
        }

class LandfillForm(forms.ModelForm):
    class Meta:
        model = Landfill
        fields = '__all__'
