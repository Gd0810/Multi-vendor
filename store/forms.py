from django import forms
from .models import Address, Feedback

class AddressForm(forms.ModelForm):
    class Meta:
        model = Address
        fields = ['name', 'mobile', 'locality', 'city', 'state', 'zipcode']  # Removed 'user'
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'id': 'id_name'}),
            'mobile': forms.TextInput(attrs={'class': 'form-control', 'id': 'id_mobile'}),
            'locality': forms.TextInput(attrs={'class': 'form-control', 'id': 'id_locality'}),
            'city': forms.TextInput(attrs={'class': 'form-control', 'id': 'id_city'}),
            'state': forms.TextInput(attrs={'class': 'form-control', 'id': 'id_state'}),
            'zipcode': forms.TextInput(attrs={'class': 'form-control', 'id': 'id_zipcode'}),
        }

class FeedbackForm(forms.ModelForm):
    class Meta:
        model = Feedback
        fields = ['rating', 'comment']
        
        
from django import forms
from .models import Product, ProductMedia

class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['type', 'category', 'name', 'actual_price', 'discounted_price', 'buying_price', 'image', 'stock_count','basic_description', 'description']
        widgets = {
            'basic_description': forms.Textarea(attrs={'class': 'tinymce'}),
            'description': forms.Textarea(attrs={'class': 'tinymce'}),
        }

    def clean_buying_price(self):
        buying_price = self.cleaned_data.get('buying_price')
        if buying_price < 0:
            raise forms.ValidationError('Buying price cannot be negative.')
        return buying_price

class ProductMediaForm(forms.ModelForm):
    class Meta:
        model = ProductMedia
        fields = ['file']
        
        
from django import forms
from .models import Product, ProductMedia
from tinymce.widgets import TinyMCE

class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['type', 'category', 'name', 'actual_price', 'discounted_price', 'buying_price', 'image', 'stock_count', 'basic_description', 'description']
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            # Apply base Tailwind classes based on field type or name
            if field_name in ['basic_description', 'description']:
                # Skip input_type check for TinyMCE fields
                field.widget.attrs.update({
                    'class': 'tinymce w-full px-4 py-4 border-2 border-gray-200 rounded-xl focus:ring-4 focus:ring-blue-200 focus:border-blue-400 transition-all duration-200 resize-none h-32'
                })
            elif field.widget.input_type == 'text' or field.widget.input_type == 'number':
                field.widget.attrs.update({
                    'class': 'w-full px-4 py-4 border-2 border-gray-200 rounded-xl focus:ring-4 focus:ring-blue-200 focus:border-blue-400 transition-all duration-200'
                })
            elif field.widget.input_type == 'file':
                field.widget.attrs.update({
                    'class': 'hidden'  # Hidden input for file upload, styled by label in template
                })
            elif field.widget.input_type == 'select':
                field.widget.attrs.update({
                    'class': 'w-full px-4 py-4 border-2 border-gray-200 rounded-xl focus:ring-4 focus:ring-blue-200 focus:border-blue-400 transition-all duration-200 bg-white'
                })

class ProductMediaForm(forms.ModelForm):
    class Meta:
        model = ProductMedia
        fields = ['file']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['file'].widget.attrs.update({
            'class': 'hidden'  # Hidden input for file upload, styled by label in template
        })