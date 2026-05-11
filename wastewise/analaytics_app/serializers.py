from rest_framework import serializers
from .models import Barangay

class BarangayAnalyticsSerializer(serializers.ModelSerializer):
    total = serializers.FloatField()

    class Meta:
        model = Barangay
        fields = ['barangay_name', 'total']
        