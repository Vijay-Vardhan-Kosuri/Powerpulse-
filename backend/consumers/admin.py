from django.contrib import admin
from .models import BillingRecord, Consumer, ConsumptionRecord, ElectricityMeter, MeterReading, TariffConfiguration

admin.site.register([Consumer, ElectricityMeter, TariffConfiguration, ConsumptionRecord, MeterReading, BillingRecord])
