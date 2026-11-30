# shop/models.py
from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, RegexValidator
from django.utils import timezone

# Единый валидатор белорусского номера: коды операторов 25, 29, 33, 44
phone_validator = RegexValidator(
    regex=r'^\+375 \((25|29|33|44)\) \d{3}-\d{2}-\d{2}$',
    message='Формат: +375 (29) XXX-XX-XX, код оператора 25, 29, 33 или 44'
)


#
# КАТЕГОРИЯ ТОВАРА
#
class Category(models.Model):
    """Категория товара: корма, игрушки, клетки и т.д."""
    name = models.CharField(max_length=100, verbose_name='Название')
    description = models.TextField(blank=True, verbose_name='Описание')
    # Доп. услуги категории (например, доставка, консультация)
    additional_services = models.TextField(blank=True, verbose_name='Дополнительные услуги')

    class Meta:
        verbose_name = 'Категория'
        verbose_name_plural = 'Категории'
        ordering = ['name']

    def __str__(self):
        return self.name


#
# ПОСТАВЩИК
#
class Supplier(models.Model):
    """Поставщик товаров в зоомагазин."""
    name = models.CharField(max_length=200, verbose_name='Название')
    address = models.TextField(verbose_name='Адрес')
    phone = models.CharField(
        max_length=20, validators=[phone_validator], verbose_name='Телефон'
    )
    email = models.EmailField(blank=True, verbose_name='Email')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата добавления')
    # поставщики -струдник
    employees = models.ManyToManyField(
        'Employee',
        blank=True,
        related_name='suppliers_managed',
        verbose_name='Ответственные сотрудники'
    )

    class Meta:
        verbose_name = 'Поставщик'
        verbose_name_plural = 'Поставщики'
        ordering = ['name']

    def __str__(self):
        return self.name


#
# ТОВАР
# ───────────────────────────────────────────
class Product(models.Model):
    """Товар в зоомагазине."""
    article = models.CharField(max_length=50, unique=True, verbose_name='Артикул')
    name = models.CharField(max_length=200, verbose_name='Название')
    base_price = models.DecimalField(
        max_digits=10, decimal_places=2,
        validators=[MinValueValidator(0)],
        verbose_name='Базовая цена'
    )
    current_price = models.DecimalField(
        max_digits=10, decimal_places=2,
        validators=[MinValueValidator(0)],
        verbose_name='Текущая цена'
    )
    description = models.TextField(blank=True, verbose_name='Описание')
    image = models.ImageField(upload_to='products/', blank=True, verbose_name='Фото')
    stock = models.PositiveIntegerField(default=0, verbose_name='Остаток на складе')

    # Связи
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True,
        related_name='products', verbose_name='Категория'
    )
    suppliers = models.ManyToManyField(
        Supplier, through='Supply',
        related_name='products', verbose_name='Поставщики'
    )

    class Meta:
        verbose_name = 'Товар'
        verbose_name_plural = 'Товары'
        ordering = ['name']

    def __str__(self):
        return f'{self.article} — {self.name}'


#
# ПОСТАВКА (связь Товар -Поставщик)
#
class Supply(models.Model):
    """Факт поставки товара от поставщика."""
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name='Товар')
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE, verbose_name='Поставщик')
    quantity = models.PositiveIntegerField(verbose_name='Количество')
    price_at_supply = models.DecimalField(
        max_digits=10, decimal_places=2, verbose_name='Цена на момент поставки'
    )
    supply_date = models.DateField(verbose_name='Дата поставки')
    # Дата уведомления об изменении цены
    price_change_notification_date = models.DateField(
        null=True, blank=True,
        verbose_name='Дата уведомления об изменении цены'
    )
    new_price = models.DecimalField(
        max_digits=10, decimal_places=2,
        null=True, blank=True,
        verbose_name='Новая цена'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Поставка'
        verbose_name_plural = 'Поставки'
        ordering = ['-supply_date']

    def __str__(self):
        return f'{self.supplier} → {self.product} ({self.supply_date})'


#
# СОТРУДНИК
#
class Employee(models.Model):
    """Сотрудник фирмы."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, verbose_name='Пользователь')
    position = models.CharField(max_length=200, verbose_name='Должность')
    phone = models.CharField(
        max_length=20, validators=[phone_validator], verbose_name='Телефон'
    )
    email = models.EmailField(verbose_name='Email')
    photo = models.ImageField(upload_to='employees/', blank=True, verbose_name='Фото')
    birth_date = models.DateField(verbose_name='Дата рождения')
    hire_date = models.DateField(verbose_name='Дата приема на работу')
    is_active = models.BooleanField(default=True, verbose_name='Активен')

    class Meta:
        verbose_name = 'Сотрудник'
        verbose_name_plural = 'Сотрудники'
        ordering = ['user__last_name', 'user__first_name']

    def __str__(self):
        return f'{self.user.get_full_name()} — {self.position}'

    @property
    def age(self):
        """Проверка возрастного ограничения 18+"""
        today = timezone.now().date()
        return today.year - self.birth_date.year - (
            (today.month, today.day) < (self.birth_date.month, self.birth_date.day)
        )


#
# ПОСТОЯННЫЙ КЛИЕНТ (ПОКУПАТЕЛЬ)
#
class Customer(models.Model):
    """Постоянный клиент (покупатель)."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, verbose_name='Пользователь')
    phone = models.CharField(
        max_length=20, validators=[phone_validator], verbose_name='Телефон'
    )
    address = models.TextField(verbose_name='Адрес доставки')
    birth_date = models.DateField(verbose_name='Дата рождения')
    is_regular = models.BooleanField(default=False, verbose_name='Постоянный клиент')
    registered_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата регистрации')
    favorite_categories = models.ManyToManyField(
        Category, blank=True, verbose_name='Любимые категории'
    )

    class Meta:
        verbose_name = 'Клиент'
        verbose_name_plural = 'Клиенты'
        ordering = ['user__last_name', 'user__first_name']

    def __str__(self):
        return f'{self.user.get_full_name()} ({self.phone})'

    @property
    def age(self):
        """Проверка возрастного ограничения 18+"""
        today = timezone.now().date()
        return today.year - self.birth_date.year - (
            (today.month, today.day) < (self.birth_date.month, self.birth_date.day)
        )

    @property
    def total_purchases(self):
        """Общая сумма покупок клиента"""
        return sum(sale.total_cost for sale in self.user.sales.all())


#
# ПРОДАЖА
#
class Sale(models.Model):
    """Факт продажи товара покупателю."""
    buyer = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True,
        related_name='sales', verbose_name='Покупатель'
    )
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name='Товар')
    quantity = models.PositiveIntegerField(verbose_name='Количество')
    price_per_unit = models.DecimalField(
        max_digits=10, decimal_places=2, verbose_name='Цена за единицу'
    )
    total_cost = models.DecimalField(
        max_digits=10, decimal_places=2, verbose_name='Стоимость покупки', default=0
    )
    sale_date = models.DateTimeField(auto_now_add=True, verbose_name='Дата продажи')
    employee = models.ForeignKey(
        Employee, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='processed_sales', verbose_name='Сотрудник'
    )
    pickup_point = models.ForeignKey(
        'PickupPoint', on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='Точка самовывоза'
    )
    promo_code = models.ForeignKey(
        'PromoCode', on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='Промокод'
    )

    class Meta:
        verbose_name = 'Продажа'
        verbose_name_plural = 'Продажи'
        ordering = ['-sale_date']

    def save(self, *args, **kwargs):
        # Автоматически считаем стоимость
        self.total_cost = self.quantity * self.price_per_unit

        # Применяем скидку промокода, если есть
        if self.promo_code and self.promo_code.is_active:
            from decimal import Decimal
            percent = Decimal(str(self.promo_code.discount_percent))
            discount = self.total_cost * percent / Decimal('100')
            self.total_cost = self.total_cost - discount

        super().save(*args, **kwargs)

    def __str__(self):
        return f'Продажа #{self.pk} — {self.product.name} ({self.quantity} шт.)'

#
# ПРОМОКОД
#
class PromoCode(models.Model):
    """Промокоды и купоны."""
    code = models.CharField(max_length=50, unique=True, verbose_name='Код')
    discount_percent = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name='Скидка %'
    )
    valid_from = models.DateField(verbose_name='Действует с')
    valid_to = models.DateField(verbose_name='Действует до')
    is_active = models.BooleanField(default=True, verbose_name='Активен')
    # Минимальная сумма заказа
    min_order_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=0,
        verbose_name='Минимальная сумма заказа'
    )
    # Максимальная скидка в рублях
    max_discount = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        verbose_name='Максимальная скидка'
    )
    # Категории товаров, на которые действует промокод
    categories = models.ManyToManyField(
        Category, blank=True,
        related_name='promo_codes', verbose_name='Категории'
    )
    # Для кого предназначен (постоянные клиенты или все)
    for_regular_customers_only = models.BooleanField(
        default=False, verbose_name='Только для постоянных клиентов'
    )
    usage_count = models.PositiveIntegerField(default=0, verbose_name='Количество использований')
    max_usage = models.PositiveIntegerField(
        default=1, verbose_name='Максимальное количество использований')

    class Meta:
        verbose_name = 'Промокод'
        verbose_name_plural = 'Промокоды'
        ordering = ['-valid_to']

    def __str__(self):
        return f'{self.code} ({self.discount_percent}%)'

    def can_be_used(self):
        """Проверка, можно ли использовать промокод"""
        today = timezone.now().date()
        return (
            self.is_active and
            self.valid_from <= today <= self.valid_to and
            self.usage_count < self.max_usage
        )


#
# ТОЧКА САМОВЫВОЗА
#
class PickupPoint(models.Model):
    """Точки самовывоза."""
    name = models.CharField(max_length=200, default='Основной', verbose_name='Название')
    address = models.CharField(max_length=300, verbose_name='Адрес')
    working_hours = models.CharField(max_length=100, verbose_name='Часы работы')
    phone = models.CharField(max_length=20, verbose_name='Телефон')
    # Координаты для карты
    latitude = models.FloatField(null=True, blank=True, verbose_name='Широта')
    longitude = models.FloatField(null=True, blank=True, verbose_name='Долгота')
    is_active = models.BooleanField(default=True, verbose_name='Активна')

    class Meta:
        verbose_name = 'Точка самовывоза'
        verbose_name_plural = 'Точки самовывоза'

    def __str__(self):
        return f'{self.name} — {self.address}'


#
# ОТЗЫВ
#
class Review(models.Model):
    """Отзыв покупателя."""
    RATING_CHOICES = [(i, f'{i} ★') for i in range(1, 6)]
    author = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name='Автор')
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, null=True, blank=True,
        related_name='reviews', verbose_name='Товар'
    )
    rating = models.IntegerField(choices=RATING_CHOICES, verbose_name='Оценка')
    text = models.TextField(verbose_name='Текст отзыва')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата')
    is_moderated = models.BooleanField(default=False, verbose_name='Промодерирован')

    class Meta:
        verbose_name = 'Отзыв'
        verbose_name_plural = 'Отзывы'
        ordering = ['-created_at']

    def __str__(self):
        return f'Отзыв от {self.author.username} — {self.rating}★'


#
# СТРАНИЦЫ САЙТА (новости, о компании и т.д.)
#
class Article(models.Model):
    """Новостные статьи."""
    title = models.CharField(max_length=200, verbose_name='Заголовок')
    summary = models.TextField(verbose_name='Краткое содержание')
    content = models.TextField(verbose_name='Полный текст')
    image = models.ImageField(upload_to='articles/', blank=True, verbose_name='Картинка')
    published_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата публикации')
    is_published = models.BooleanField(default=True, verbose_name='Опубликовано')
    # Категория товаров, к которой относится новость
    related_category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='Связанная категория'
    )

    class Meta:
        verbose_name = 'Статья'
        verbose_name_plural = 'Статьи'
        ordering = ['-published_at']

    def __str__(self):
        return self.title


class GlossaryTerm(models.Model):
    """Словарь терминов (FAQ)."""
    term = models.CharField(max_length=200, verbose_name='Термин/Вопрос')
    definition = models.TextField(verbose_name='Определение/Ответ')
    added_at = models.DateField(auto_now_add=True, verbose_name='Дата добавления')
    # Категория вопроса
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='Категория'
    )
    is_frequent = models.BooleanField(default=False, verbose_name='Часто задаваемый')

    class Meta:
        verbose_name = 'Термин'
        verbose_name_plural = 'Словарь терминов'
        ordering = ['term']

    def __str__(self):
        return self.term


class Contact(models.Model):
    """Сотрудники для страницы контактов."""
    name = models.CharField(max_length=200, verbose_name='Имя')
    position = models.CharField(max_length=200, verbose_name='Должность')
    phone = models.CharField(max_length=20, verbose_name='Телефон')
    email = models.EmailField(verbose_name='Email')
    photo = models.ImageField(upload_to='contacts/', blank=True, verbose_name='Фото')
    order = models.PositiveIntegerField(default=0, verbose_name='Порядок отображения')

    class Meta:
        verbose_name = 'Контакт'
        verbose_name_plural = 'Контакты'
        ordering = ['order', 'name']

    def __str__(self):
        return f'{self.name} — {self.position}'


class Vacancy(models.Model):
    """Вакансии."""
    title = models.CharField(max_length=200, verbose_name='Должность')
    description = models.TextField(verbose_name='Описание')
    requirements = models.TextField(blank=True, verbose_name='Требования')
    salary = models.CharField(max_length=100, blank=True, verbose_name='Зарплата')
    created_at = models.DateField(auto_now_add=True, verbose_name='Дата размещения')
    is_active = models.BooleanField(default=True, verbose_name='Актуально')
    # Тип занятости
    EMPLOYMENT_TYPES = [
        ('full', 'Полная занятость'),
        ('part', 'Частичная занятость'),
        ('remote', 'Удаленная работа'),
    ]
    employment_type = models.CharField(
        max_length=20, choices=EMPLOYMENT_TYPES,
        default='full', verbose_name='Тип занятости'
    )

    class Meta:
        verbose_name = 'Вакансия'
        verbose_name_plural = 'Вакансии'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.title} ({self.get_employment_type_display()})'


class CompanyInfo(models.Model):
    """Информация о компании."""
    name = models.CharField(max_length=200, default='ZOOMARKET', verbose_name='Название')
    description = models.TextField(verbose_name='Описание компании')
    history = models.TextField(blank=True, verbose_name='История')
    requisites = models.TextField(blank=True, verbose_name='Реквизиты')
    logo = models.ImageField(upload_to='company/', blank=True, verbose_name='Логотип')
    video_url = models.URLField(blank=True, verbose_name='Ссылка на видео')
    founded_year = models.PositiveIntegerField(null=True, blank=True, verbose_name='Год основания')

    # НОВЫЕ ПОЛЯ ДЛЯ ЛР1:
    certificate_text = models.TextField(blank=True, verbose_name='Текст сертификата')
    certificate_number = models.CharField(
        max_length=100, blank=True, verbose_name='Номер сертификата')
    certificate_issued_date = models.DateField(
        null=True, blank=True, verbose_name='Дата выдачи сертификата')
    certificate_expiry_date = models.DateField(
        null=True, blank=True, verbose_name='Срок действия сертификата')

    class Meta:
        verbose_name = 'Информация о компании'
        verbose_name_plural = 'Информация о компании'

    def __str__(self):
        return self.name

# ───────────────────────────────────────────
# НОВЫЕ МОДЕЛИ ДЛЯ ЛР1 (HTML)
# ───────────────────────────────────────────


class Partner(models.Model):
    """Компании-партнеры для отображения на главной странице."""
    name = models.CharField(max_length=200, verbose_name='Название компании')
    logo = models.ImageField(upload_to='partners/', verbose_name='Логотип')
    website_url = models.URLField(verbose_name='Ссылка на сайт')
    description = models.TextField(blank=True, verbose_name='Описание')
    is_active = models.BooleanField(default=True, verbose_name='Активен')
    order = models.PositiveIntegerField(default=0, verbose_name='Порядок отображения')

    class Meta:
        verbose_name = 'Партнер'
        verbose_name_plural = 'Партнеры'
        ordering = ['order', 'name']

    def __str__(self):
        return self.name


class Banner(models.Model):
    """Рекламные баннеры для главной страницы."""
    title = models.CharField(max_length=200, verbose_name='Заголовок')
    image = models.ImageField(upload_to='banners/', verbose_name='Изображение')
    link = models.URLField(blank=True, verbose_name='Ссылка (если баннер кликабельный)')
    is_active = models.BooleanField(default=True, verbose_name='Активен')
    order = models.PositiveIntegerField(default=0, verbose_name='Порядок отображения')

    class Meta:
        verbose_name = 'Баннер'
        verbose_name_plural = 'Баннеры'
        ordering = ['order']

    def __str__(self):
        return self.title


class CompanyHistory(models.Model):
    """История компании по годам."""
    year = models.PositiveIntegerField(verbose_name='Год')
    title = models.CharField(max_length=200, verbose_name='Заголовок события')
    description = models.TextField(verbose_name='Описание события')

    class Meta:
        verbose_name = 'История компании'
        verbose_name_plural = 'История компании'
        ordering = ['year']

    def __str__(self):
        return f'{self.year} — {self.title}'


class Cart(models.Model):
    """Корзина покупателя."""
    user = models.OneToOneField(
        User, on_delete=models.CASCADE,
        related_name='cart', verbose_name='Пользователь'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Дата обновления')

    class Meta:
        verbose_name = 'Корзина'
        verbose_name_plural = 'Корзины'

    def __str__(self):
        return f'Корзина {self.user.username}'

    def total_items(self):
        """Общее количество товаров в корзине"""
        return sum(item.quantity for item in self.items.all())

    def total_cost(self):
        """Общая стоимость корзины"""
        return sum(item.total_cost() for item in self.items.all())


class CartItem(models.Model):
    """Товар в корзине."""
    cart = models.ForeignKey(
        Cart, on_delete=models.CASCADE,
        related_name='items', verbose_name='Корзина'
    )
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, verbose_name='Товар'
    )
    quantity = models.PositiveIntegerField(default=1, verbose_name='Количество')
    added_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата добавления')

    class Meta:
        verbose_name = 'Товар в корзине'
        verbose_name_plural = 'Товары в корзине'
        unique_together = ('cart', 'product')  # Один товар = одна запись
        ordering = ['-added_at']

    def __str__(self):
        return f'{self.product.name} x {self.quantity}'

    def total_cost(self):
        """Стоимость позиции"""
        return self.product.current_price * self.quantity


class Order(models.Model):
    """Заказ (имитация оплаты)."""
    STATUS_CHOICES = [
        ('pending', 'Ожидает оплаты'),
        ('paid', 'Оплачен'),
        ('completed', 'Выполнен'),
        ('cancelled', 'Отменен'),
    ]

    user = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='orders', verbose_name='Пользователь'
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES,
        default='pending', verbose_name='Статус'
    )
    total_amount = models.DecimalField(
        max_digits=10, decimal_places=2, verbose_name='Сумма заказа'
    )
    pickup_point = models.ForeignKey(
        PickupPoint, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='Точка самовывоза'
    )
    promo_code = models.ForeignKey(
        PromoCode, on_delete=models.SET_NULL, null=True, blank=True,
        verbose_name='Промокод'
    )
    customer_name = models.CharField(max_length=200, blank=True, verbose_name='Имя покупателя')
    customer_phone = models.CharField(max_length=20, blank=True, verbose_name='Телефон')
    customer_email = models.EmailField(blank=True, verbose_name='Email')
    comment = models.TextField(blank=True, verbose_name='Комментарий к заказу')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')
    paid_at = models.DateTimeField(null=True, blank=True, verbose_name='Дата оплаты')

    class Meta:
        verbose_name = 'Заказ'
        verbose_name_plural = 'Заказы'
        ordering = ['-created_at']

    def __str__(self):
        return f'Заказ #{self.pk} — {self.total_amount} BYN'


class OrderItem(models.Model):
    """Товар в заказе."""
    order = models.ForeignKey(
        Order, on_delete=models.CASCADE,
        related_name='items', verbose_name='Заказ'
    )
    product = models.ForeignKey(
        Product, on_delete=models.SET_NULL, null=True, verbose_name='Товар'
    )
    product_name = models.CharField(max_length=200, verbose_name='Название товара')
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Цена')
    quantity = models.PositiveIntegerField(verbose_name='Количество')

    class Meta:
        verbose_name = 'Товар в заказе'
        verbose_name_plural = 'Товары в заказе'
        ordering = ['id']

    def __str__(self):
        return f'{self.product_name} x {self.quantity}'

    def total_cost(self):
        return self.price * self.quantity
