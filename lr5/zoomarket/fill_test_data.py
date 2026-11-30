# fill_test_data.py
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'zoomarket.settings')
django.setup()

# Импорты моделей возможны только после django.setup()
from datetime import date  # noqa: E402

from django.contrib.auth.models import User  # noqa: E402

from shop.models import (  # noqa: E402
    Category, Supplier, Product, Supply, Employee, Customer,
    Sale, PromoCode, PickupPoint, Article, Contact, Vacancy,
    GlossaryTerm, CompanyInfo
)

print("🚀 Начинаем заполнение базы данных...\n")

# ОЧИСТКА ВСЕХ ТАБЛИЦ
print("🧹 Очистка старых данных...")
Sale.objects.all().delete()
Supply.objects.all().delete()
Product.objects.all().delete()
Employee.objects.all().delete()
Customer.objects.all().delete()
Supplier.objects.all().delete()
Category.objects.all().delete()
PromoCode.objects.all().delete()
PickupPoint.objects.all().delete()
Article.objects.all().delete()
GlossaryTerm.objects.all().delete()
Contact.objects.all().delete()
Vacancy.objects.all().delete()
CompanyInfo.objects.all().delete()
# Удаляем всех пользователей кроме суперпользователя
User.objects.filter(is_superuser=False).delete()
print("✅ Очистка завершена\n")

# 1. Категории
cat_food = Category.objects.create(
    name='Корма для животных',
    description='Корма для собак, кошек, грызунов и птиц',
    additional_services='Консультация по кормлению, подбор корма'
)
cat_toys = Category.objects.create(
    name='Игрушки и аксессуары',
    description='Игрушки, поводки, ошейники, миски',
    additional_services='Подбор игрушек по породе, гравировка на мисках'
)
cat_cages = Category.objects.create(
    name='Клетки и переноски',
    description='Клетки, переноски, лежаки, домики',
    additional_services='Доставка и сборка клеток'
)
print("✅ Категории созданы")

# 2. Поставщики
sup1 = Supplier.objects.create(
    name='ООО "ЗооМир"',
    address='г. Минск, ул. Пушкина, 15',
    phone='+375 (29) 111-22-33',
    email='zoomir@mail.ru'
)
sup2 = Supplier.objects.create(
    name='ИП "ЗооТовары"',
    address='г. Минск, ул. Ленина, 42',
    phone='+375 (29) 444-55-66',
    email='zootovary@mail.ru'
)
sup3 = Supplier.objects.create(
    name='ООО "ВетСнаб"',
    address='г. Минск, ул. Московская, 8',
    phone='+375 (29) 777-88-99',
    email='vetsnab@mail.ru'
)
print("✅ Поставщики созданы")

# 3. Товары (11 шт.)
products = [
    ('KRM-001', 'Корм для собак "Chappi"', 15.50, cat_food, 100),
    ('KRM-002', 'Корм для кошек "Whiskas"', 12.30, cat_food, 80),
    ('KRM-003', 'Корм для грызунов "Little One"', 8.90, cat_food, 50),
    ('KRM-004', 'Корм для попугаев "Rio"', 11.20, cat_food, 40),
    ('IGR-001', 'Мячик резиновый', 5.00, cat_toys, 200),
    ('IGR-002', 'Когтеточка "Барсик"', 25.00, cat_toys, 30),
    ('IGR-003', 'Поводок 3 метра', 18.50, cat_toys, 45),
    ('IGR-004', 'Миска керамическая', 12.00, cat_toys, 60),
    ('KLT-001', 'Переноска для кошек', 45.00, cat_cages, 15),
    ('KLT-002', 'Клетка для хомяка', 35.00, cat_cages, 10),
    ('KLT-003', 'Лежак для собак', 55.00, cat_cages, 8),
]

for article, name, price, category, stock in products:
    Product.objects.create(
        article=article,
        name=name,
        base_price=price,
        current_price=price,
        category=category,
        stock=stock
    )
print(f"✅ Товары созданы ({len(products)} шт.)")

# 4. Пользователи и профили
emp_user = User.objects.create_user('employee1', 'emp@mail.ru', 'employee123',
                                     first_name='Иван', last_name='Иванов')
employee = Employee.objects.create(
    user=emp_user, position='Менеджер по закупкам',
    phone='+375 (29) 555-44-33', email='emp@mail.ru',
    birth_date=date(1990, 5, 15), hire_date=date(2020, 1, 10)
)

cust_user = User.objects.create_user('customer1', 'cust@mail.ru', 'customer123',
                                      first_name='Петр', last_name='Петров')
customer = Customer.objects.create(
    user=cust_user, phone='+375 (29) 123-45-67',
    address='г. Минск, ул. Советская, 10-15',
    birth_date=date(1988, 8, 20), is_regular=True
)
print("✅ Пользователи созданы")

# 5. Сотрудник ↔ Поставщики
sup1.employees.add(employee)
sup2.employees.add(employee)
print("✅ Сотрудник привязан к поставщикам")

# 6. Поставки
supplies_data = [
    ('KRM-001', sup1, 50, 14.00, date(2026, 4, 15)),
    ('KRM-002', sup1, 40, 11.00, date(2026, 4, 20)),
    ('IGR-003', sup1, 20, 16.00, date(2026, 5, 1)),
]
for art, sup, qty, price, sdate in supplies_data:
    Supply.objects.create(
        product=Product.objects.get(article=art),
        supplier=sup, quantity=qty,
        price_at_supply=price, supply_date=sdate
    )
print("✅ Поставки созданы")

# 7. Продажи
p1 = Product.objects.get(article='KRM-001')
Sale.objects.create(buyer=cust_user, product=p1, quantity=2,
                    price_per_unit=p1.current_price, employee=employee)

p2 = Product.objects.get(article='IGR-001')
Sale.objects.create(buyer=cust_user, product=p2, quantity=1,
                    price_per_unit=p2.current_price, employee=employee)
print("✅ Продажи созданы")

# 8. Промокоды
PromoCode.objects.create(
    code='WELCOME10', discount_percent=10,
    valid_from=date(2026, 1, 1), valid_to=date(2026, 12, 31),
    is_active=True, max_usage=100
)
PromoCode.objects.create(
    code='REGULAR20', discount_percent=20,
    valid_from=date(2026, 1, 1), valid_to=date(2026, 12, 31),
    is_active=True, for_regular_customers_only=True,
    max_usage=50, min_order_amount=30
)
print("✅ Промокоды созданы")

# 9. Точки самовывоза
PickupPoint.objects.create(
    name='ТЦ "Галерея"', address='г. Минск, пр. Победителей, 9',
    working_hours='10:00 - 22:00', phone='+375 (29) 999-88-77'
)
PickupPoint.objects.create(
    name='ТЦ "Столица"', address='г. Минск, пл. Независимости',
    working_hours='9:00 - 21:00', phone='+375 (29) 888-77-66'
)
print("✅ Точки самовывоза созданы")

# 10. Новости
Article.objects.create(
    title='Новое поступление кормов!',
    summary='В наш магазин поступила свежая партия кормов.',
    content='Рады сообщить, что в ZOOMARKET поступила новая партия кормов для всех видов животных!',
    is_published=True
)
Article.objects.create(
    title='Скидки на игрушки!',
    summary='С 15 по 30 мая скидка 20% на все игрушки для животных.',
    content='Только в мае скидки на игрушки. Успейте купить по выгодной цене!',
    is_published=True
)
print("✅ Новости созданы")

# 11. FAQ
GlossaryTerm.objects.create(
    term='Как выбрать корм для собаки?',
    definition=('Выбор корма зависит от породы, возраста и уровня активности. '
                'Обратитесь к консультанту.'),
    is_frequent=True
)
GlossaryTerm.objects.create(
    term='Какие документы нужны для возврата?',
    definition='Нужен чек и товар в ненарушенной упаковке. Возврат в течение 14 дней.',
    is_frequent=True
)
print("✅ FAQ создан")

# 12. Контакты
Contact.objects.create(
    name='Иванов Иван', position='Менеджер по продажам',
    phone='+375 (29) 777-88-99', email='ivanov@zoomarket.by', order=1
)
print("✅ Контакты созданы")

# 13. Вакансии
Vacancy.objects.create(
    title='Продавец-консультант',
    description='Консультирование покупателей, выкладка товара, работа с кассой.',
    salary='1500 BYN', employment_type='full', is_active=True
)
print("✅ Вакансии созданы")

# 14. Информация о компании
CompanyInfo.objects.create(
    name='ZOOMARKET',
    description='Крупнейшая сеть зоомагазинов в Минске. Более 10 лет на рынке.',
    history='Основана в 2015 году как небольшой магазин. Сегодня это 5 магазинов.',
    requisites='УНП 123456789, р/с BY00AAAA00000000000000000000',
    founded_year=2015
)
print("✅ Информация о компании создана")

print("\n" + "=" * 50)
print("🎉 БАЗА ДАННЫХ УСПЕШНО ЗАПОЛНЕНА!")
print("=" * 50)
print("Данные для входа на сайт:")
print("  👑 Админ:     admin")
print("  👨‍💼 Сотрудник:  employee1 / employee123")
print("  🛒 Покупатель: customer1 / customer123")
print("=" * 50)
