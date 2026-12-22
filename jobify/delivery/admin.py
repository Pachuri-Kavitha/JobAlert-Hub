from django.contrib import admin

from .models import Customer, JobNotification

# Register your models here.
admin.site.register(Customer)
admin.site.register(JobNotification)