# shop/admin.py
from django.contrib import admin
from .models import (
    Category, Supplier, Product, Supply, Employee, Customer,
    Sale, PromoCode, PickupPoint, Review, Article, GlossaryTerm,
    Contact, Vacancy, CompanyInfo,Partner, Banner, CompanyHistory, Cart, CartItem, Order, OrderItem
)


class SupplyInline(admin.TabularInline):
    model = Supply
    extra = 1
    fields = ('supplier', 'quantity', 'price_at_supply', 'supply_date', 
              'price_change_notification_date', 'new_price')


class SaleInline(admin.TabularInline):
    model = Sale
    extra = 0
    readonly_fields = ('buyer', 'product', 'quantity', 'price_per_unit', 
                       'total_cost', 'sale_date', 'pickup_point', 'promo_code')
    can_delete = False
    fields = ('buyer', 'product', 'quantity', 'price_per_unit', 
              'total_cost', 'sale_date', 'employee', 'pickup_point')


class EmployeeInline(admin.TabularInline):
    """Для отображения сотрудников в карточке поставщика"""
    model = Supplier.employees.through
    extra = 1
    verbose_name = 'Сотрудник'
    verbose_name_plural = 'Сотрудники, работающие с поставщиком'


class SupplierInline(admin.TabularInline):
    """Для отображения поставщиков в карточке сотрудника"""
    model = Supplier.employees.through
    extra = 1
    verbose_name = 'Поставщик'
    verbose_name_plural = 'Поставщики, с которыми работает сотрудник'


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'description', 'additional_services')
    search_fields = ('name',)


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ('name', 'phone', 'email', 'address', 'created_at')
    search_fields = ('name', 'phone')
    list_filter = ('created_at',)
    inlines = [EmployeeInline]


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('article', 'name', 'base_price', 'current_price', 'stock', 'category')
    list_filter = ('category', 'suppliers')
    search_fields = ('article', 'name')
    inlines = [SupplyInline, SaleInline]


@admin.register(Supply)
class SupplyAdmin(admin.ModelAdmin):
    list_display = ('product', 'supplier', 'quantity', 'price_at_supply', 
                   'supply_date', 'new_price')
    list_filter = ('supply_date', 'supplier')
    search_fields = ('product__name', 'supplier__name')
    date_hierarchy = 'supply_date'


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ('user', 'position', 'phone', 'birth_date', 'hire_date', 'is_active')
    search_fields = ('user__username', 'user__last_name', 'phone')
    list_filter = ('is_active', 'position')
    inlines = [SupplierInline]


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone', 'is_regular', 'registered_at')
    search_fields = ('user__username', 'phone')
    list_filter = ('is_regular', 'registered_at')
    filter_horizontal = ('favorite_categories',)  # Это работает, т.к. поле в модели Customer


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ('id', 'buyer', 'product', 'quantity', 'price_per_unit', 
                   'total_cost', 'sale_date', 'employee')
    readonly_fields = ('total_cost',)
    list_filter = ('sale_date', 'employee', 'pickup_point')
    search_fields = ('product__name', 'buyer__username')


@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    list_display = ('code', 'discount_percent', 'valid_from', 'valid_to', 
                   'is_active', 'usage_count', 'max_usage')
    list_filter = ('is_active', 'valid_to', 'for_regular_customers_only')
    search_fields = ('code',)
    filter_horizontal = ('categories',)  # Это работает, т.к. поле в модели PromoCode


@admin.register(PickupPoint)
class PickupPointAdmin(admin.ModelAdmin):
    list_display = ('name', 'address', 'phone', 'working_hours', 'is_active')


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('author', 'product', 'rating', 'created_at', 'is_moderated')
    list_filter = ('rating', 'created_at', 'is_moderated')
    search_fields = ('author__username', 'product__name')


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ('title', 'published_at', 'is_published', 'related_category')
    list_filter = ('is_published', 'published_at', 'related_category')
    search_fields = ('title', 'summary')


@admin.register(GlossaryTerm)
class GlossaryTermAdmin(admin.ModelAdmin):
    list_display = ('term', 'category', 'added_at', 'is_frequent')
    list_filter = ('is_frequent', 'category')
    search_fields = ('term',)


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ('name', 'position', 'phone', 'email', 'order')


@admin.register(Vacancy)
class VacancyAdmin(admin.ModelAdmin):
    list_display = ('title', 'salary', 'employment_type', 'created_at', 'is_active')
    list_filter = ('is_active', 'employment_type')
    search_fields = ('title',)


@admin.register(CompanyInfo)
class CompanyInfoAdmin(admin.ModelAdmin):
    list_display = ('name', 'founded_year', 'certificate_number', 'certificate_expiry_date')
    fieldsets = (
        ('Основная информация', {
            'fields': ('name', 'description', 'logo', 'video_url', 'founded_year')
        }),
        ('История', {
            'fields': ('history',)
        }),
        ('Реквизиты', {
            'fields': ('requisites',)
        }),
        ('Сертификат', {
            'fields': ('certificate_text', 'certificate_number', 
                      'certificate_issued_date', 'certificate_expiry_date')
        }),
    )

    def has_add_permission(self, request):
        return not CompanyInfo.objects.exists()
    # ───────────────────────────────────────────
# НОВЫЕ МОДЕЛИ ДЛЯ ЛР1
# ───────────────────────────────────────────

class CartItemInline(admin.TabularInline):
    """Товары в корзине"""
    model = CartItem
    extra = 0
    fields = ('product', 'quantity', 'added_at')
    can_delete = False


class OrderItemInline(admin.TabularInline):
    """Товары в заказе"""
    model = OrderItem
    extra = 0
    readonly_fields = ('product_name', 'price', 'quantity')
    can_delete = False


@admin.register(Partner)
class PartnerAdmin(admin.ModelAdmin):
    list_display = ('name', 'website_url', 'is_active', 'order')
    list_filter = ('is_active',)
    search_fields = ('name', 'description')
    list_editable = ('is_active', 'order')


@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
    list_display = ('title', 'is_active', 'order')
    list_filter = ('is_active',)
    search_fields = ('title',)
    list_editable = ('is_active', 'order')


@admin.register(CompanyHistory)
class CompanyHistoryAdmin(admin.ModelAdmin):
    list_display = ('year', 'title', 'description')
    search_fields = ('year', 'title', 'description')
    list_filter = ('year',)


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ('user', 'total_items_display', 'total_cost_display', 'updated_at')
    search_fields = ('user__username',)
    inlines = [CartItemInline]
    
    def total_items_display(self, obj):
        return obj.total_items()
    total_items_display.short_description = 'Товаров'
    
    def total_cost_display(self, obj):
        return f'{obj.total_cost()} BYN'
    total_cost_display.short_description = 'Сумма'


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'status', 'total_amount', 'created_at', 'paid_at')
    list_filter = ('status', 'created_at', 'pickup_point')
    search_fields = ('user__username', 'customer_name', 'customer_phone')
    readonly_fields = ('total_amount', 'created_at', 'paid_at')
    inlines = [OrderItemInline]
    date_hierarchy = 'created_at'