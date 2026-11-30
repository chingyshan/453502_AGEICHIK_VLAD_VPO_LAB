# shop/tests.py
from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.urls import reverse
from datetime import date
from decimal import Decimal
from ..models import (
    Category, Supplier, Product, Sale, Employee, Customer,
    PromoCode, PickupPoint, Review, Article, GlossaryTerm,
    Contact, Vacancy, CompanyInfo, Supply, CartItem
)
from ..forms import ReviewForm, SaleForm, CustomerRegistrationForm


# ============================================================
# ТЕСТЫ МОДЕЛЕЙ
# ============================================================
class ModelTests(TestCase):
    """Тесты создания и методов моделей"""
    
    def setUp(self):
        self.category = Category.objects.create(
            name='Тестовая категория',
            description='Описание',
            additional_services='Консультация'
        )
        self.supplier = Supplier.objects.create(
            name='Тестовый поставщик',
            address='Тестовый адрес',
            phone='+375 (29) 123-45-67',
            email='supplier@test.com'
        )
        self.product = Product.objects.create(
            article='TEST-001',
            name='Тестовый товар',
            base_price=Decimal('10.00'),
            current_price=Decimal('10.00'),
            category=self.category,
            stock=50,
            description='Тестовое описание'
        )
        self.user = User.objects.create_user('testuser', 'test@test.com', 'testpass123')
        self.customer = Customer.objects.create(
            user=self.user,
            phone='+375 (29) 987-65-43',
            address='Тестовый адрес',
            birth_date=date(1990, 1, 1),
            is_regular=True
        )
    
    # --- Тесты Category ---
    def test_category_creation(self):
        """Тест создания категории"""
        self.assertEqual(self.category.name, 'Тестовая категория')
        self.assertEqual(str(self.category), 'Тестовая категория')
        self.assertEqual(self.category.additional_services, 'Консультация')
    
    def test_category_meta(self):
        """Тест Meta-класса категории"""
        self.assertEqual(Category._meta.verbose_name, 'Категория')
        self.assertEqual(Category._meta.verbose_name_plural, 'Категории')
        self.assertEqual(Category._meta.ordering, ['name'])
    
    # --- Тесты Supplier ---
    def test_supplier_creation(self):
        """Тест создания поставщика"""
        self.assertEqual(self.supplier.name, 'Тестовый поставщик')
        self.assertEqual(str(self.supplier), 'Тестовый поставщик')
        self.assertIsNotNone(self.supplier.created_at)
    
    def test_supplier_email_optional(self):
        """Тест: email опциональный"""
        supplier = Supplier.objects.create(
            name='Без email',
            address='Адрес',
            phone='+375 (29) 111-22-33'
        )
        self.assertEqual(supplier.email, '')
    
    # --- Тесты Product ---
    def test_product_creation(self):
        """Тест создания товара"""
        self.assertEqual(self.product.article, 'TEST-001')
        self.assertEqual(self.product.current_price, Decimal('10.00'))
        self.assertEqual(self.product.stock, 50)
        self.assertEqual(str(self.product), 'TEST-001 — Тестовый товар')
    
    def test_product_price_validation(self):
        """Тест валидации отрицательной цены"""
        from django.core.exceptions import ValidationError
        product = Product(
            article='TEST-002',
            name='Тест',
            base_price=Decimal('-10.00'),  # Отрицательная!
            current_price=Decimal('10.00'),
            category=self.category,
            stock=10
        )
        with self.assertRaises(ValidationError):
            product.full_clean()
    
    def test_product_stock_default(self):
        """Тест: остаток по умолчанию = 0"""
        product = Product.objects.create(
            article='TEST-003',
            name='Тест 3',
            base_price=Decimal('5.00'),
            current_price=Decimal('5.00'),
            category=self.category
        )
        self.assertEqual(product.stock, 0)
    
    def test_product_unique_article(self):
        """Тест: артикул должен быть уникальным"""
        from django.db import IntegrityError
        with self.assertRaises(IntegrityError):
            Product.objects.create(
                article='TEST-001',  # Такой уже есть!
                name='Дубликат',
                base_price=Decimal('10.00'),
                current_price=Decimal('10.00'),
                category=self.category,
                stock=10
            )
    
    # --- Тесты Customer ---
    def test_customer_creation(self):
        """Тест создания покупателя"""
        self.assertEqual(self.customer.phone, '+375 (29) 987-65-43')
        self.assertTrue(self.customer.is_regular)
        self.assertTrue(hasattr(self.user, 'customer'))
    
    def test_customer_age_property(self):
        """Тест вычисления возраста"""
        age = self.customer.age
        self.assertGreaterEqual(age, 18)
    
    def test_customer_total_purchases(self):
        """Тест подсчёта суммы покупок"""
        self.assertEqual(self.customer.total_purchases, 0)
        
        # Создаём продажу
        Sale.objects.create(
            buyer=self.user,
            product=self.product,
            quantity=2,
            price_per_unit=Decimal('10.00')
        )
        self.assertEqual(self.customer.total_purchases, Decimal('20.00'))
    
    # --- Тесты Employee ---
    def test_employee_creation(self):
        """Тест создания сотрудника"""
        emp_user = User.objects.create_user('emp', 'emp@test.com', 'emppass123')
        employee = Employee.objects.create(
            user=emp_user,
            position='Менеджер',
            phone='+375 (29) 555-44-33',
            email='emp@test.com',
            birth_date=date(1990, 5, 15),
            hire_date=date(2020, 1, 10)
        )
        self.assertEqual(employee.position, 'Менеджер')
        self.assertTrue(employee.is_active)
        self.assertTrue(hasattr(emp_user, 'employee'))
    
    def test_employee_age_property(self):
        """Тест возраста сотрудника"""
        emp_user = User.objects.create_user('emp2', 'emp2@test.com', 'emppass123')
        employee = Employee.objects.create(
            user=emp_user,
            position='Продавец',
            phone='+375 (29) 111-22-33',
            email='emp2@test.com',
            birth_date=date(1990, 1, 1),
            hire_date=date(2020, 1, 1)
        )
        self.assertGreaterEqual(employee.age, 18)
    
    # --- Тесты Sale ---
    def test_sale_creation(self):
        """Тест создания продажи"""
        sale = Sale.objects.create(
            buyer=self.user,
            product=self.product,
            quantity=2,
            price_per_unit=Decimal('10.00')
        )
        self.assertEqual(sale.total_cost, Decimal('20.00'))
    
    def test_sale_with_promocode(self):
        """Тест продажи с промокодом"""
        promo = PromoCode.objects.create(
            code='TEST10',
            discount_percent=10,
            valid_from=date(2026, 1, 1),
            valid_to=date(2026, 12, 31),
            is_active=True,
            max_usage=100
        )
        sale = Sale.objects.create(
            buyer=self.user,
            product=self.product,
            quantity=2,
            price_per_unit=Decimal('10.00'),
            promo_code=promo
        )
        self.assertEqual(sale.total_cost, Decimal('18.00'))  # 20 - 10% = 18
    
    def test_sale_auto_date(self):
        """Тест автоматической даты продажи"""
        sale = Sale.objects.create(
            buyer=self.user,
            product=self.product,
            quantity=1,
            price_per_unit=Decimal('10.00')
        )
        self.assertIsNotNone(sale.sale_date)
    
    # --- Тесты PromoCode ---
    def test_promocode_creation(self):
        """Тест создания промокода"""
        promo = PromoCode.objects.create(
            code='TEST50',
            discount_percent=50,
            valid_from=date(2026, 1, 1),
            valid_to=date(2026, 12, 31),
            is_active=True
        )
        self.assertEqual(str(promo), 'TEST50 (50%)')
        self.assertTrue(promo.can_be_used())
    
    def test_promocode_expired(self):
        """Тест истёкшего промокода"""
        promo = PromoCode.objects.create(
            code='EXPIRED',
            discount_percent=20,
            valid_from=date(2025, 1, 1),
            valid_to=date(2025, 12, 31),  # Уже истёк
            is_active=True
        )
        self.assertFalse(promo.can_be_used())
    
    def test_promocode_usage_limit(self):
        """Тест лимита использований"""
        promo = PromoCode.objects.create(
            code='LIMITED',
            discount_percent=10,
            valid_from=date(2026, 1, 1),
            valid_to=date(2026, 12, 31),
            is_active=True,
            max_usage=0  # Нельзя использовать
        )
        self.assertFalse(promo.can_be_used())
    
    # --- Тесты Review ---
    def test_review_creation(self):
        """Тест создания отзыва"""
        review = Review.objects.create(
            author=self.user,
            product=self.product,
            rating=5,
            text='Отличный товар!'
        )
        self.assertEqual(review.rating, 5)
        self.assertFalse(review.is_moderated)  # По умолчанию не промодерирован
        self.assertIsNotNone(review.created_at)
    
    def test_review_str(self):
        """Тест строкового представления отзыва"""
        review = Review.objects.create(
            author=self.user,
            product=self.product,
            rating=4,
            text='Хорошо'
        )
        expected = f'Отзыв от {self.user.username} — 4★'
        self.assertEqual(str(review), expected)
    
    # --- Тесты PickupPoint ---
    def test_pickuppoint_creation(self):
        """Тест создания точки самовывоза"""
        point = PickupPoint.objects.create(
            name='Тестовая',
            address='Адрес',
            working_hours='9:00-21:00',
            phone='+375 (29) 999-88-77'
        )
        self.assertTrue(point.is_active)
        self.assertEqual(str(point), 'Тестовая — Адрес')
    
    # --- Тесты Article ---
    def test_article_creation(self):
        """Тест создания новости"""
        article = Article.objects.create(
            title='Тестовая новость',
            summary='Краткое',
            content='Полный текст',
            is_published=True
        )
        self.assertTrue(article.is_published)
        self.assertEqual(str(article), 'Тестовая новость')
    
    def test_article_unpublished(self):
        """Тест неопубликованной новости"""
        article = Article.objects.create(
            title='Черновик',
            summary='...',
            content='...',
            is_published=False
        )
        published = Article.objects.filter(is_published=True)
        self.assertNotIn(article, published)
    
    # --- Тесты GlossaryTerm ---
    def test_glossary_creation(self):
        """Тест создания FAQ"""
        term = GlossaryTerm.objects.create(
            term='Вопрос',
            definition='Ответ',
            is_frequent=True
        )
        self.assertTrue(term.is_frequent)
        self.assertIsNotNone(term.added_at)
    
    # --- Тесты Contact ---
    def test_contact_creation(self):
        """Тест создания контакта"""
        contact = Contact.objects.create(
            name='Иван',
            position='Менеджер',
            phone='+375 (29) 777-88-99',
            email='ivan@test.com',
            order=1
        )
        self.assertEqual(str(contact), 'Иван — Менеджер')
    
    # --- Тесты Vacancy ---
    def test_vacancy_creation(self):
        """Тест создания вакансии"""
        vacancy = Vacancy.objects.create(
            title='Продавец',
            description='Описание',
            salary='1500 BYN',
            employment_type='full',
            is_active=True
        )
        self.assertEqual(vacancy.employment_type, 'full')
        self.assertEqual(vacancy.get_employment_type_display(), 'Полная занятость')
    
    # --- Тесты CompanyInfo ---
    def test_company_info(self):
        """Тест информации о компании"""
        company = CompanyInfo.objects.create(
            name='ZOOMARKET',
            description='Описание',
            founded_year=2015
        )
        self.assertEqual(str(company), 'ZOOMARKET')
    
    
    def test_phone_validation_invalid(self):
        """Тест неправильного номера"""
        from django.core.exceptions import ValidationError
        from ..models import phone_validator
        for bad in ('+375 (28) 123-45-67', '+375 (99) 123-45-67', '375291234567'):
            with self.assertRaises(ValidationError):
                phone_validator(bad)
        for good in ('+375 (25) 123-45-67', '+375 (29) 123-45-67',
                     '+375 (33) 123-45-67', '+375 (44) 123-45-67'):
            phone_validator(good)  # не должно бросать исключение
    
    # --- Тест связи Supplier-Employee (ManyToMany) ---
    def test_supplier_employee_relation(self):
        """Тест связи поставщик-сотрудник"""
        emp_user = User.objects.create_user('emp_m2m', 'emp@test.com', 'pass123')
        employee = Employee.objects.create(
            user=emp_user,
            position='Тест',
            phone='+375 (29) 123-45-67',
            email='emp@test.com',
            birth_date=date(1990, 1, 1),
            hire_date=date(2020, 1, 1)
        )
        self.supplier.employees.add(employee)
        
        self.assertIn(employee, self.supplier.employees.all())
        self.assertIn(self.supplier, employee.suppliers_managed.all())
    
    # --- Тест Supply ---
    def test_supply_creation(self):
        """Тест создания поставки"""
        supply = Supply.objects.create(
            product=self.product,
            supplier=self.supplier,
            quantity=100,
            price_at_supply=Decimal('8.00'),
            supply_date=date(2026, 5, 1)
        )
        self.assertEqual(supply.quantity, 100)
        self.assertIsNotNone(supply.created_at)


# ============================================================
# ТЕСТЫ ПРЕДСТАВЛЕНИЙ (Views)
# ============================================================
class ViewTests(TestCase):
    """Тесты страниц сайта"""
    
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user('testuser', 'test@test.com', 'testpass123')
        self.customer = Customer.objects.create(
            user=self.user,
            phone='+375 (29) 987-65-43',
            address='Тестовый адрес',
            birth_date=date(1990, 1, 1)
        )
        self.category = Category.objects.create(name='Тест')
        self.product = Product.objects.create(
            article='TEST-001', name='Тест',
            base_price=Decimal('10.00'),
            current_price=Decimal('10.00'),
            category=self.category, stock=10
        )
    
    # --- Публичные страницы (доступны всем) ---
    def test_index_page(self):
        """Главная страница"""
        response = self.client.get(reverse('index'))
        self.assertEqual(response.status_code, 200)
    
    def test_about_page(self):
        """О компании"""
        response = self.client.get(reverse('about'))
        self.assertEqual(response.status_code, 200)
    
    def test_catalog_page(self):
        """Каталог"""
        response = self.client.get(reverse('catalog'))
        self.assertEqual(response.status_code, 200)
    
    def test_catalog_with_filters(self):
        """Каталог с фильтрами"""
        response = self.client.get(reverse('catalog') + '?category=1&min_price=5&max_price=100&sort=price_asc&search=тест')
        self.assertEqual(response.status_code, 200)
    
    def test_product_detail_page(self):
        """Детали товара"""
        response = self.client.get(reverse('product_detail', args=[self.product.id]))
        self.assertEqual(response.status_code, 200)
    
    def test_news_page(self):
        """Новости"""
        response = self.client.get(reverse('news'))
        self.assertEqual(response.status_code, 200)
    
    def test_faq_page(self):
        """FAQ"""
        response = self.client.get(reverse('faq'))
        self.assertEqual(response.status_code, 200)
    
    def test_contacts_page(self):
        """Контакты"""
        response = self.client.get(reverse('contacts'))
        self.assertEqual(response.status_code, 200)
    
    def test_vacancies_page(self):
        """Вакансии"""
        response = self.client.get(reverse('vacancies'))
        self.assertEqual(response.status_code, 200)
    
    def test_reviews_page(self):
        """Отзывы"""
        response = self.client.get(reverse('reviews'))
        self.assertEqual(response.status_code, 200)
    
    def test_promo_page(self):
        """Промокоды"""
        response = self.client.get(reverse('promo_codes'))
        self.assertEqual(response.status_code, 200)
    
    def test_privacy_page(self):
        """Политика"""
        response = self.client.get(reverse('privacy'))
        self.assertEqual(response.status_code, 200)
    
    def test_calendar_page(self):
        """Календарь"""
        response = self.client.get(reverse('calendar'))
        self.assertEqual(response.status_code, 200)
    


    def test_login_page(self):
        """Страница входа"""
        response = self.client.get(reverse('login'))
        self.assertEqual(response.status_code, 200)
    
    def test_register_page(self):
        """Страница регистрации"""
        response = self.client.get(reverse('register_customer'))
        self.assertEqual(response.status_code, 200)
    
    def test_catalog_ignores_non_numeric_filters(self):
        """Нечисловые параметры фильтра не приводят к HTTP 500"""
        for query in ('?category=abc', '?min_price=abc', '?max_price=NaN',
                      '?min_price=1e999'):
            response = self.client.get(reverse('catalog') + query)
            self.assertEqual(response.status_code, 200, query)

    def test_calendar_invalid_params(self):
        """Некорректные year/month заменяются текущим месяцем"""
        for query in ('?month=13', '?month=abc', '?year=0&month=1', '?year=x'):
            response = self.client.get(reverse('calendar') + query)
            self.assertEqual(response.status_code, 200, query)

    def test_unpublished_article_returns_404(self):
        """Неопубликованная новость недоступна по прямой ссылке"""
        article = Article.objects.create(
            title='Черновик', summary='...', content='...', is_published=False
        )
        response = self.client.get(reverse('news_detail', args=[article.id]))
        self.assertEqual(response.status_code, 404)

    def test_logout_get_not_allowed(self):
        """Выход выполняется только методом POST"""
        self.client.login(username='testuser', password='testpass123')
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)
        self.assertEqual(self.client.post(reverse('logout')).status_code, 302)

    def test_login_redirects_to_dashboard(self):
        """После входа покупатель попадает в личный кабинет"""
        response = self.client.post(
            reverse('login'), {'username': 'testuser', 'password': 'testpass123'},
            follow=True,
        )
        self.assertEqual(response.redirect_chain[-1][0], reverse('customer_dashboard'))

    def test_add_to_cart_out_of_stock(self):
        """Товар с нулевым остатком в корзину не добавляется"""
        self.product.stock = 0
        self.product.save()
        self.client.login(username='testuser', password='testpass123')
        self.client.get(reverse('add_to_cart', args=[self.product.id]))
        self.assertFalse(CartItem.objects.filter(product=self.product).exists())

    # --- Страницы, требующие авторизацию ---
    def test_statistics_requires_login(self):
        """Статистика требует логин"""
        response = self.client.get(reverse('statistics'))
        self.assertEqual(response.status_code, 302)  # Редирект
    
    def test_add_review_requires_login(self):
        """Добавление отзыва требует логин"""
        response = self.client.get(reverse('add_review'))
        self.assertEqual(response.status_code, 302)
    
    def test_purchase_requires_login(self):
        """Покупка требует логин"""
        response = self.client.get(reverse('make_purchase', args=[self.product.id]))
        self.assertEqual(response.status_code, 302)
    
    # --- После входа ---
    def test_login_success(self):
        """Успешный вход"""
        response = self.client.post(reverse('login'), {
            'username': 'testuser',
            'password': 'testpass123'
        })
        self.assertEqual(response.status_code, 302)
    
    def test_customer_dashboard(self):
        """Личный кабинет покупателя"""
        self.client.login(username='testuser', password='testpass123')
        response = self.client.get(reverse('customer_dashboard'))
        self.assertEqual(response.status_code, 200)
    
    def test_statistics_after_login(self):
        """Статистика после входа"""
        self.client.login(username='testuser', password='testpass123')
        response = self.client.get(reverse('statistics'))
        self.assertEqual(response.status_code, 200)
    
    def test_add_review_after_login(self):
        """Добавление отзыва после входа"""
        self.client.login(username='testuser', password='testpass123')
        response = self.client.get(reverse('add_review'))
        self.assertEqual(response.status_code, 200)
    
    # --- CRUD отзывов ---
    def test_create_review(self):
        """Создание отзыва"""
        self.client.login(username='testuser', password='testpass123')
        response = self.client.post(reverse('add_review'), {
            'product': self.product.id,
            'rating': 5,
            'text': 'Отличный товар!'
        })
        self.assertEqual(response.status_code, 302)  # Редирект после создания
        self.assertEqual(Review.objects.count(), 1)
    
    def test_edit_review(self):
        """Редактирование отзыва"""
        review = Review.objects.create(
            author=self.user,
            product=self.product,
            rating=4,
            text='Старый текст'
        )
        self.client.login(username='testuser', password='testpass123')
        response = self.client.post(
            reverse('edit_review', args=[review.id]),
            {'product': self.product.id, 'rating': 5, 'text': 'Новый текст'}
        )
        self.assertEqual(response.status_code, 302)
        review.refresh_from_db()
        self.assertEqual(review.text, 'Новый текст')
        self.assertEqual(review.rating, 5)
    
    def test_edit_review_returns_to_moderation(self):
        """Правка одобренного отзыва снова отправляет его на модерацию"""
        review = Review.objects.create(
            author=self.user, product=self.product, rating=4,
            text='Старый текст', is_moderated=True
        )
        self.client.login(username='testuser', password='testpass123')
        self.client.post(
            reverse('edit_review', args=[review.id]),
            {'product': self.product.id, 'rating': 1, 'text': 'Новый текст'}
        )
        review.refresh_from_db()
        self.assertFalse(review.is_moderated)

    def test_delete_review(self):
        """Удаление отзыва"""
        review = Review.objects.create(
            author=self.user,
            product=self.product,
            rating=3,
            text='Удалить'
        )
        self.client.login(username='testuser', password='testpass123')
        response = self.client.post(reverse('delete_review', args=[review.id]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Review.objects.count(), 0)
    
    def test_cannot_edit_others_review(self):
        """Нельзя редактировать чужой отзыв"""
        other_user = User.objects.create_user('other', 'other@test.com', 'other123')
        review = Review.objects.create(
            author=other_user,
            product=self.product,
            rating=3,
            text='Чужой'
        )
        self.client.login(username='testuser', password='testpass123')
        response = self.client.get(reverse('edit_review', args=[review.id]))
        self.assertEqual(response.status_code, 302)  # Редирект (нет прав)
    
    # --- Покупка ---
    def test_make_purchase(self):
        """Оформление покупки"""
        self.client.login(username='testuser', password='testpass123')
        pickup = PickupPoint.objects.create(
            name='Тест', address='Адрес', working_hours='9-21', phone='+375 (29) 999-88-77'
        )
        response = self.client.post(
            reverse('make_purchase', args=[self.product.id]),
            {'quantity': 2, 'pickup_point': pickup.id, 'promo_code': ''}
        )
        self.assertEqual(response.status_code, 302)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 8)  # 10 - 2 = 8
    
    def test_purchase_with_promocode(self):
        """Покупка с промокодом"""
        promo = PromoCode.objects.create(
            code='WELCOME10',
            discount_percent=10,
            valid_from=date(2026, 1, 1),
            valid_to=date(2026, 12, 31),
            is_active=True,
            max_usage=100
        )
        self.client.login(username='testuser', password='testpass123')
        pickup = PickupPoint.objects.create(
            name='Тест', address='Адрес', working_hours='9-21', phone='+375 (29) 999-88-77'
        )
        response = self.client.post(
            reverse('make_purchase', args=[self.product.id]),
            {'quantity': 2, 'pickup_point': pickup.id, 'promo_code': 'WELCOME10'}
        )
        self.assertEqual(response.status_code, 302)
        sale = Sale.objects.last()
        self.assertEqual(sale.total_cost, Decimal('18.00'))  # 20 - 10% = 18
    
    # --- Регистрация ---
    def test_register_customer(self):
        """Регистрация нового покупателя"""
        response = self.client.post(reverse('register_customer'), {
            'username': 'newuser',
            'email': 'new@test.com',
            'password1': 'ComplexPass123!',
            'password2': 'ComplexPass123!',
            'phone': '+375 (29) 123-45-67',
            'address': 'Новый адрес',
            'birth_date': '1995-05-15'
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(username='newuser').exists())
        self.assertTrue(Customer.objects.filter(user__username='newuser').exists())
    
    def test_register_underage(self):
        """Регистрация несовершеннолетнего"""
        response = self.client.post(reverse('register_customer'), {
            'username': 'young',
            'email': 'young@test.com',
            'password1': 'ComplexPass123!',
            'password2': 'ComplexPass123!',
            'phone': '+375 (29) 123-45-67',
            'address': 'Адрес',
            'birth_date': '2020-01-01'  # 6 лет
        })
        self.assertEqual(response.status_code, 200)  # Остаётся на странице
        self.assertFalse(User.objects.filter(username='young').exists())


# ============================================================
# ТЕСТЫ ПРАВ ДОСТУПА
# ============================================================
class AuthTests(TestCase):
    """Тесты авторизации и прав доступа"""
    
    def setUp(self):
        self.client = Client()
        
        # Покупатель
        self.cust_user = User.objects.create_user('customer', 'cust@test.com', 'cust123')
        self.customer = Customer.objects.create(
            user=self.cust_user,
            phone='+375 (29) 111-22-33',
            address='Адрес',
            birth_date=date(1990, 1, 1)
        )
        
        # Сотрудник
        self.emp_user = User.objects.create_user('employee', 'emp@test.com', 'emp123')
        self.employee = Employee.objects.create(
            user=self.emp_user,
            position='Менеджер',
            phone='+375 (29) 222-33-44',
            email='emp@test.com',
            birth_date=date(1990, 1, 1),
            hire_date=date(2020, 1, 1)
        )
        
        self.product = Product.objects.create(
            article='T-001', name='Товар',
            base_price=Decimal('10.00'),
            current_price=Decimal('10.00'),
            category=None, stock=10
        )
    
    def test_guest_cannot_purchase(self):
        """Гость не может купить"""
        response = self.client.get(reverse('make_purchase', args=[self.product.id]))
        self.assertEqual(response.status_code, 302)
    
    def test_customer_can_purchase(self):
        """Покупатель может купить"""
        self.client.login(username='customer', password='cust123')
        response = self.client.get(reverse('make_purchase', args=[self.product.id]))
        self.assertEqual(response.status_code, 200)
    
    def test_employee_cannot_purchase(self):
        """Сотрудник не может купить"""
        self.client.login(username='employee', password='emp123')
        response = self.client.get(reverse('make_purchase', args=[self.product.id]))
        self.assertNotEqual(response.status_code, 200)
    
    def test_employee_dashboard_access(self):
        """Сотрудник видит свой дашборд"""
        self.client.login(username='employee', password='emp123')
        response = self.client.get(reverse('employee_dashboard'))
        self.assertEqual(response.status_code, 200)
    
    def test_customer_cannot_see_employee_dashboard(self):
        """Покупатель не видит дашборд сотрудника"""
        self.client.login(username='customer', password='cust123')
        response = self.client.get(reverse('employee_dashboard'))
        self.assertNotEqual(response.status_code, 200)
    
    def test_guest_cannot_see_dashboards(self):
        """Гость не видит личные кабинеты"""
        response = self.client.get(reverse('customer_dashboard'))
        self.assertEqual(response.status_code, 302)
        response = self.client.get(reverse('employee_dashboard'))
        self.assertEqual(response.status_code, 302)


# ============================================================
# ТЕСТЫ ФОРМ
# ============================================================
class FormTests(TestCase):
    """Тесты форм"""
    
    def setUp(self):
        self.category = Category.objects.create(name='Тест')
        self.product = Product.objects.create(
            article='F-001', name='Товар',
            base_price=Decimal('10.00'),
            current_price=Decimal('10.00'),
            category=self.category, stock=10
        )
        self.pickup = PickupPoint.objects.create(
            name='Точка', address='Адрес', working_hours='9-21', phone='+375 (29) 999-88-77'
        )
    
    def test_review_form_valid(self):
        """Форма отзыва: валидные данные"""
        user = User.objects.create_user('formuser', 'f@test.com', 'pass123')
        form = ReviewForm({
            'product': self.product.id,
            'rating': 5,
            'text': 'Отличный товар!'
        })
        self.assertTrue(form.is_valid())
    
    def test_review_form_invalid_rating(self):
        """Форма отзыва: неверная оценка"""
        form = ReviewForm({
            'product': self.product.id,
            'rating': 10,  # Допустимо только 1-5!
            'text': 'Тест'
        })
        self.assertFalse(form.is_valid())
    
    def test_sale_form_valid(self):
        """Форма продажи: валидные данные"""
        form = SaleForm(
            {'quantity': 3, 'pickup_point': self.pickup.id, 'promo_code': ''},
            product=self.product
        )
        self.assertTrue(form.is_valid())
    
    def test_sale_form_zero_quantity(self):
        """Форма продажи: количество 0 отклоняется"""
        form = SaleForm(
            {'quantity': 0, 'pickup_point': self.pickup.id, 'promo_code': ''},
            product=self.product
        )
        self.assertFalse(form.is_valid())

    def test_sale_form_exceeds_stock(self):
        """Форма продажи: превышение остатка"""
        form = SaleForm(
            {'quantity': 100, 'pickup_point': self.pickup.id, 'promo_code': ''},
            product=self.product
        )
        self.assertFalse(form.is_valid())
    
    def test_registration_form_valid(self):
        """Форма регистрации: валидные данные"""
        form = CustomerRegistrationForm({
            'username': 'reguser',
            'email': 'reg@test.com',
            'password1': 'ComplexPass123!',
            'password2': 'ComplexPass123!',
            'phone': '+375 (29) 123-45-67',
            'address': 'Адрес',
            'birth_date': '1995-05-15'
        })
        self.assertTrue(form.is_valid())
    
    def test_registration_form_invalid_phone(self):
        """Форма регистрации: неверный телефон"""
        form = CustomerRegistrationForm({
            'username': 'reguser2',
            'email': 'reg2@test.com',
            'password1': 'ComplexPass123!',
            'password2': 'ComplexPass123!',
            'phone': '+375 (28) 123-45-67',  # Неверный код!
            'address': 'Адрес',
            'birth_date': '1995-05-15'
        })
        self.assertFalse(form.is_valid())
    
    def test_registration_form_underage(self):
        """Форма регистрации: несовершеннолетний"""
        form = CustomerRegistrationForm({
            'username': 'young2',
            'email': 'young2@test.com',
            'password1': 'ComplexPass123!',
            'password2': 'ComplexPass123!',
            'phone': '+375 (29) 123-45-67',
            'address': 'Адрес',
            'birth_date': '2020-01-01'  # 6 лет
        })
        self.assertFalse(form.is_valid())