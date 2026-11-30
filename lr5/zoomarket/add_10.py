import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'zoomarket.settings')
django.setup()

# Импорты моделей возможны только после django.setup()
from datetime import date  # noqa: E402

from django.contrib.auth.models import User  # noqa: E402

from shop.models import (  # noqa: E402
    Article, Category, Contact, Customer, Employee, GlossaryTerm, PickupPoint, Product,
    PromoCode, Sale, Supplier, Vacancy,
)

# ============================================
# СОТРУДНИКИ (добавляем до 10)
# ============================================
for i in range(2, 11):
    username = f'employee{i}'
    if not User.objects.filter(username=username).exists():
        u = User.objects.create_user(username, f'emp{i}@mail.ru', 'pass123')
        Employee.objects.create(
            user=u, position='Сотрудник',
            phone='+375 (29) 123-45-67', email=f'emp{i}@mail.ru',
            birth_date=date(1990, 1, 1), hire_date=date(2020, 1, 1)
        )
print(f"✅ Сотрудники: {Employee.objects.count()}")

# ============================================
# КЛИЕНТЫ (добавляем до 10)
# ============================================
for i in range(2, 11):
    username = f'customer{i}'
    if not User.objects.filter(username=username).exists():
        u = User.objects.create_user(username, f'cust{i}@mail.ru', 'pass123')
        Customer.objects.create(
            user=u, phone='+375 (29) 123-45-67',
            address='г. Минск, ул. Тестовая',
            birth_date=date(1990, 1, 1)
        )
print(f"✅ Клиенты: {Customer.objects.count()}")

# ============================================
# ПРОДАЖИ (добавляем до 10)
# ============================================
p = Product.objects.first()
buyer = User.objects.get(username='customer1')
for _ in range(8 - Sale.objects.count() + 2):
    Sale.objects.create(
        buyer=buyer, product=p,
        quantity=1, price_per_unit=p.current_price
    )
print(f"✅ Продажи: {Sale.objects.count()}")

# ============================================
# КОНТАКТЫ (добавляем до 10)
# ============================================
existing = Contact.objects.count()
for i in range(existing + 1, 11):
    Contact.objects.create(
        name=f'Сотрудник {i}', position='Менеджер',
        phone='+375 (29) 123-45-67', email=f'contact{i}@mail.ru',
        order=i
    )
print(f"✅ Контакты: {Contact.objects.count()}")

# ============================================
# ВАКАНСИИ (добавляем до 10)
# ============================================
existing = Vacancy.objects.count()
for i in range(existing + 1, 11):
    Vacancy.objects.create(
        title=f'Вакансия {i}', description='Описание вакансии',
        salary='1500 BYN', employment_type='full', is_active=True
    )
print(f"✅ Вакансии: {Vacancy.objects.count()}")

# ============================================
# НОВОСТИ (добавляем до 10)
# ============================================
existing = Article.objects.count()
for i in range(existing + 1, 11):
    Article.objects.create(
        title=f'Новость {i}',
        summary=f'Краткое содержание новости {i}',
        content=f'Полный текст новости номер {i}. Здесь много интересного.',
        is_published=True
    )
print(f"✅ Новости: {Article.objects.count()}")

# ============================================
# FAQ (добавляем до 10)
# ============================================
existing = GlossaryTerm.objects.count()
for i in range(existing + 1, 11):
    GlossaryTerm.objects.create(
        term=f'Вопрос {i}',
        definition=f'Ответ на вопрос {i}. Подробное описание.',
        is_frequent=True
    )
print(f"✅ FAQ: {GlossaryTerm.objects.count()}")

# ============================================
# ПРОМОКОДЫ (добавляем до 10)
# ============================================
promo_codes = ['SALE10', 'SALE20', 'BONUS15', 'ZOOMARKET', 'PETLOVE',
               'DOG25', 'CAT30', 'BIRD5', 'FISH10', 'SMALLPET']
for code in promo_codes:
    if not PromoCode.objects.filter(code=code).exists():
        PromoCode.objects.create(
            code=code, discount_percent=10,
            valid_from=date(2026, 1, 1), valid_to=date(2026, 12, 31),
            is_active=True, max_usage=100
        )
print(f"✅ Промокоды: {PromoCode.objects.count()}")

# ============================================
# ТОЧКИ САМОВЫВОЗА (добавляем до 10)
# ============================================
points = [
    ('ТЦ "Столица"', 'пл. Независимости'),
    ('ТЦ "Галерея"', 'пр. Победителей, 9'),
    ('ТЦ "Европа"', 'ул. Сурганова, 57'),
    ('ТЦ "Замок"', 'пр. Победителей, 65'),
    ('ТЦ "Дана Молл"', 'ул. Мстиславца, 11'),
    ('ТЦ "Арена"', 'пр. Победителей, 84'),
    ('ТЦ "Скала"', 'ул. Глебки, 5'),
    ('ТЦ "Корона"', 'ул. Кальварийская, 24'),
    ('ТЦ "Гиппо"', 'ул. Горецкого, 2'),
    ('ТЦ "Грин"', 'ул. Притыцкого, 156'),
]
for name, address in points:
    if not PickupPoint.objects.filter(name=name).exists():
        PickupPoint.objects.create(
            name=name, address=f'г. Минск, {address}',
            working_hours='9:00 - 22:00', phone='+375 (29) 999-88-77'
        )
print(f"✅ Точки самовывоза: {PickupPoint.objects.count()}")

# ============================================
# ИТОГ
# ============================================
print("\n" + "=" * 50)
print("📊 ИТОГОВОЕ КОЛИЧЕСТВО ЗАПИСЕЙ:")
print(f"  Товары:         {Product.objects.count()}")
print(f"  Категории:      {Category.objects.count()}")
print(f"  Поставщики:     {Supplier.objects.count()}")
print(f"  Сотрудники:     {Employee.objects.count()}")
print(f"  Клиенты:        {Customer.objects.count()}")
print(f"  Продажи:        {Sale.objects.count()}")
print(f"  Промокоды:      {PromoCode.objects.count()}")
print(f"  Точки самовывоза:{PickupPoint.objects.count()}")
print(f"  Новости:        {Article.objects.count()}")
print(f"  FAQ:            {GlossaryTerm.objects.count()}")
print(f"  Контакты:       {Contact.objects.count()}")
print(f"  Вакансии:       {Vacancy.objects.count()}")
print("=" * 50)
print("✅ Готово! Теперь везде 10+ записей")
