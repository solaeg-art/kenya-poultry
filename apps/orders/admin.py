from django.contrib import admin

from apps.orders.models import Product


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "input_type", "product_class", "unit")
