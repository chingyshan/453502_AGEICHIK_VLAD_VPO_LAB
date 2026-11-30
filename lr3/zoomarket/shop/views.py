# shop/views.py
import base64
import calendar
import io
import logging
from datetime import datetime
from decimal import Decimal, InvalidOperation

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import requests
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Avg, Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import CustomerRegistrationForm, ReviewForm, SaleForm
from .models import (
    Banner, Cart, CartItem, Category, CompanyHistory, CompanyInfo, Contact,
    Customer, GlossaryTerm, Order, OrderItem, Partner, PickupPoint,
    Product, PromoCode, Review, Sale, Article, Supply, Vacancy,
)

# Таймаут запросов к внешним API, секунды
EXTERNAL_API_TIMEOUT = 5

MONTH_NAMES_RU = [
    '', 'Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь',
    'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь',
]

logger = logging.getLogger('shop')

def is_employee(user):
    """Проверка, является ли пользователь сотрудником"""
    try:
        return hasattr(user, 'employee') and user.employee.is_active
    except:
        return False


def is_customer(user):
    """Проверка, является ли пользователь покупателем"""
    try:
        return hasattr(user, 'customer')
    except:
        return False


@login_required
def redirect_to_dashboard(request):
    """Перенаправляет пользователя в нужный личный кабинет"""
    if hasattr(request.user, 'employee'):
        return redirect('employee_dashboard')
    elif hasattr(request.user, 'customer'):
        return redirect('customer_dashboard')
    return redirect('index')

# 
# О КОМПАНИИ
# 
def about(request):
    """Информация о компании"""
    company_info = CompanyInfo.objects.first()
    
    # Запрашиваем историю компании из базы данных и сортируем по году
    company_history = CompanyHistory.objects.all().order_by('year')
    
    context = {
        'company': company_info,
        'company_history': company_history,  # <-- Передаем историю в контекст
    }
    return render(request, 'shop/about.html', context)

# 
# КАТАЛОГ ТОВАРОВ
# 
def _parse_decimal(value):
    """Число из строки запроса или None, если значение пустое/некорректное"""
    try:
        number = Decimal(value) if value else None
    except InvalidOperation:
        return None
    if number is not None and not (number.is_finite() and abs(number) < Decimal(10) ** 8):
        return None
    return number


def catalog(request):
    """Каталог товаров с фильтрацией по цене и категории"""
    products = Product.objects.all()
    
    # Фильтрация по категории
    category_id = request.GET.get('category', '')
    if category_id.isdigit():
        products = products.filter(category_id=int(category_id))
    else:
        category_id = ''
    
    # Фильтрация по цене (нечисловые значения игнорируются)
    min_price = _parse_decimal(request.GET.get('min_price'))
    max_price = _parse_decimal(request.GET.get('max_price'))
    if min_price is not None:
        products = products.filter(current_price__gte=min_price)
    if max_price is not None:
        products = products.filter(current_price__lte=max_price)
    
    # Поиск по названию или артикулу
    search_query = request.GET.get('search')
    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) | 
            Q(article__icontains=search_query)
        )
    
    # Сортировка
    sort_by = request.GET.get('sort', 'name')
    if sort_by == 'price_asc':
        products = products.order_by('current_price')
    elif sort_by == 'price_desc':
        products = products.order_by('-current_price')
    else:
        products = products.order_by('name')
    
    categories = Category.objects.all()
    
    context = {
        'products': products,
        'categories': categories,
        'selected_category': category_id,
        'min_price': request.GET.get('min_price', '') if min_price is not None else '',
        'max_price': request.GET.get('max_price', '') if max_price is not None else '',
        'search_query': search_query or '',
        'sort_by': sort_by,
    }
    return render(request, 'shop/catalog.html', context)


# 
# ПРОСМОТР ОДНОГО ТОВАРА
# 
def product_detail(request, product_id):
    """Детальная информация о товаре"""
    product = get_object_or_404(Product, pk=product_id)
    reviews = product.reviews.filter(is_moderated=True)
    
    # Последние поставки этого товара
    supplies = Supply.objects.filter(product=product).order_by('-supply_date')[:5]
    
    context = {
        'product': product,
        'reviews': reviews,
        'supplies': supplies,
    }
    return render(request, 'shop/product_detail.html', context)


# 
# НОВОСТИ
# 
def news_list(request):
    """Список новостей"""
    articles = Article.objects.filter(is_published=True)
    context = {'articles': articles}
    return render(request, 'shop/news_list.html', context)


def news_detail(request, article_id):
    """Детальная новость"""
    article = get_object_or_404(Article, pk=article_id, is_published=True)
    context = {'article': article}
    return render(request, 'shop/news_detail.html', context)


# 
# FAQ / СЛОВАРЬ ТЕРМИНОВ
# 
def faq(request):
    """Часто задаваемые вопросы"""
    terms = GlossaryTerm.objects.all()
    context = {'terms': terms}
    return render(request, 'shop/faq.html', context)


# 
# КОНТАКТЫ
# 
def contacts(request):
    """Контакты сотрудников"""
    contact_list = Contact.objects.all()
    pickup_points = PickupPoint.objects.filter(is_active=True)
    context = {
        'contacts': contact_list,
        'pickup_points': pickup_points,
    }
    return render(request, 'shop/contacts.html', context)


# 
# ВАКАНСИИ
# 
def vacancies(request):
    """Список вакансий"""
    vacancy_list = Vacancy.objects.filter(is_active=True)
    context = {'vacancies': vacancy_list}
    return render(request, 'shop/vacancies.html', context)


# 
# ОТЗЫВЫ
# 
def reviews(request):
    """Список отзывов"""
    review_list = Review.objects.filter(is_moderated=True)
    context = {'reviews': review_list}
    return render(request, 'shop/reviews.html', context)


@login_required
def add_review(request):
    """Добавление отзыва"""
    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.author = request.user
            review.save()
            messages.success(request, 'Отзыв добавлен и будет опубликован после модерации!')
            return redirect('reviews')
    else:
        form = ReviewForm()
    context = {'form': form}
    return render(request, 'shop/add_review.html', context)


# 
# ПРОМОКОДЫ
# 
def promo_codes(request):
    """Список доступных промокодов"""
    today = timezone.now().date()
    codes = PromoCode.objects.filter(
        is_active=True,
        valid_from__lte=today,
        valid_to__gte=today
    )
    context = {'promo_codes': codes}
    return render(request, 'shop/promo_codes.html', context)


# 
# ЛИЧНЫЙ КАБИНЕТ СОТРУДНИКА
# 
@login_required
@user_passes_test(is_employee)
def employee_dashboard(request):
    """Личный кабинет сотрудника"""
    employee = request.user.employee
    
    # Поставщики, с которыми работает сотрудник
    managed_suppliers = employee.suppliers_managed.all()
    
    # Продажи, оформленные сотрудником
    sales = Sale.objects.filter(employee=employee).order_by('-sale_date')[:10]
    
    # Статистика продаж сотрудника
    total_sales = Sale.objects.filter(employee=employee).count()
    total_revenue = Sale.objects.filter(employee=employee).aggregate(
        total=Sum('total_cost')
    )['total'] or 0
    
    # Последние поставки от поставщиков сотрудника
    recent_supplies = Supply.objects.filter(
        supplier__in=managed_suppliers
    ).order_by('-supply_date')[:10]
    
    context = {
        'employee': employee,
        'managed_suppliers': managed_suppliers,
        'sales': sales,
        'total_sales': total_sales,
        'total_revenue': total_revenue,
        'recent_supplies': recent_supplies,
    }
    return render(request, 'shop/employee_dashboard.html', context)


# 
# ЛИЧНЫЙ КАБИНЕТ ПОКУПАТЕЛЯ
# 
@login_required
@user_passes_test(is_customer)
def customer_dashboard(request):
    """Личный кабинет покупателя"""
    customer = request.user.customer
    
    # История покупок
    purchases = Sale.objects.filter(buyer=request.user).order_by('-sale_date')
    
    # Общая сумма покупок
    total_spent = customer.total_purchases
    
    # Точки самовывоза
    pickup_points = PickupPoint.objects.filter(is_active=True)
    
    # Доступные промокоды для постоянных клиентов
    today = timezone.now().date()
    promos = PromoCode.objects.filter(
        is_active=True,
        valid_from__lte=today,
        valid_to__gte=today
    )
    if customer.is_regular:
        promos = promos.filter(for_regular_customers_only=True) | PromoCode.objects.filter(
            for_regular_customers_only=False
        )
    else:
        promos = promos.filter(for_regular_customers_only=False)
    
    context = {
        'customer': customer,
        'purchases': purchases,
        'total_spent': total_spent,
        'pickup_points': pickup_points,
        'promos': promos,
    }
    return render(request, 'shop/customer_dashboard.html', context)


# 
# ОФОРМЛЕНИЕ ПОКУПКИ
# 
@login_required
@user_passes_test(is_customer)
def make_purchase(request, product_id):
    """Оформление покупки товара"""
    product = get_object_or_404(Product, pk=product_id)
    
    if request.method == 'POST':
        form = SaleForm(request.POST, product=product)
        if form.is_valid():
            sale = form.save(commit=False)
            sale.buyer = request.user
            sale.product = product
            sale.price_per_unit = product.current_price
            
            # Применяем промокод, если указан
            promo_code_str = form.cleaned_data.get('promo_code')
            if promo_code_str:
                try:
                    # Ищем промокод в БД по строке
                    promo = PromoCode.objects.get(code=promo_code_str)
                    if promo.can_be_used():
                        sale.promo_code = promo
                        promo.usage_count += 1
                        promo.save()
                    else:
                        messages.warning(request, 'Промокод недействителен или истёк!')
                except PromoCode.DoesNotExist:
                    messages.warning(request, 'Промокод не найден!')
            
            sale.save()
            
            # Уменьшаем остаток на складе
            product.stock -= sale.quantity
            product.save()
            
            messages.success(request, f'Покупка оформлена! Стоимость: {sale.total_cost} BYN')
            return redirect('customer_dashboard')
    else:
        form = SaleForm(product=product)
    
    context = {
        'form': form,
        'product': product,
    }
    return render(request, 'shop/make_purchase.html', context)

# 
# СТАТИСТИКА
# 
@login_required
def statistics(request):
    """Страница со статистикой и графиками"""
    
    # 1. Общая сумма продаж
    total_revenue = Sale.objects.aggregate(total=Sum('total_cost'))['total'] or 0
    
    # 2. Товары по категориям
    products_by_category = Category.objects.annotate(
        product_count=Count('products')
    ).values('name', 'product_count')
    
    # 3. Самые популярные товары
    popular_products = Product.objects.annotate(
        sales_count=Count('sale')
    ).order_by('-sales_count')[:5]
    
    # 4. Статистика по продажам
    sales_stats = Sale.objects.aggregate(
        avg_amount=Avg('total_cost'),
        total_count=Count('id')
    )
    
    # 5. Клиенты в алфавитном порядке
    customers_sales = Customer.objects.annotate(
        total_sales=Sum('user__sales__total_cost')
    ).order_by('user__last_name')
    
    # 6. ГРАФИК 1: Распределение товаров по категориям (круговая)
    categories_names = [c['name'] for c in products_by_category]
    categories_counts = [c['product_count'] for c in products_by_category]
    
    fig1, ax1 = plt.subplots()
    ax1.pie(categories_counts, labels=categories_names, autopct='%1.1f%%', startangle=90)
    ax1.set_title('Распределение товаров по категориям')
    
    buffer1 = io.BytesIO()
    plt.savefig(buffer1, format='png', dpi=100)
    buffer1.seek(0)
    chart1 = base64.b64encode(buffer1.read()).decode()
    plt.close()
    
    # 7. ГРАФИК 2: Топ-5 товаров по продажам (столбчатая)
    product_names = [p.name[:20] for p in popular_products]
    product_sales = [p.sales_count for p in popular_products]
    
    fig2, ax2 = plt.subplots()
    ax2.barh(product_names, product_sales, color='#1abc9c')
    ax2.set_xlabel('Количество продаж')
    ax2.set_title('Топ-5 популярных товаров')
    ax2.invert_yaxis()
    
    buffer2 = io.BytesIO()
    plt.savefig(buffer2, format='png', dpi=100, bbox_inches='tight')
    buffer2.seek(0)
    chart2 = base64.b64encode(buffer2.read()).decode()
    plt.close()
    
    context = {
        'total_revenue': total_revenue,
        'products_by_category': products_by_category,
        'popular_products': popular_products,
        'sales_stats': sales_stats,
        'customers_sales': customers_sales,
        'chart1': chart1,
        'chart2': chart2,
    }
    return render(request, 'shop/statistics.html', context)

# 
# РЕГИСТРАЦИЯ ПОКУПАТЕЛЯ
# 
def register_customer(request):
    if request.method == 'POST':
        form = CustomerRegistrationForm(request.POST)
        if form.is_valid():
            # Шаг 1: Сохраняем User (только username, email, password)
            user = form.save()
            
            # Шаг 2: Явно создаём Customer с дополнительными полями
            Customer.objects.create(
                user=user,
                phone=form.cleaned_data['phone'],
                address=form.cleaned_data['address'],
                birth_date=form.cleaned_data['birth_date']
            )
            
            # Шаг 3: Входим
            login(request, user)
            messages.success(request, 'Регистрация успешна! Добро пожаловать!')
            return redirect('customer_dashboard')
        else:
            # Показываем ошибки формы
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'{field}: {error}')
    else:
        form = CustomerRegistrationForm()
    
    return render(request, 'shop/register_customer.html', {'form': form})


# ───────────────────────────────────────────
# ПОЛИТИКА КОНФИДЕНЦИАЛЬНОСТИ
# ───────────────────────────────────────────
def privacy_policy(request):
    """Политика конфиденциальности (заглушка)"""
    return render(request, 'shop/privacy.html')

# ───────────────────────────────────────────
# API 1: КУРСЫ ВАЛЮТ (НБ РБ)
# ───────────────────────────────────────────
def currency_rates(request):
    """Страница с курсами валют"""
    try:
        # API Национального банка РБ (бесплатный, без ключа)
        response = requests.get(
            'https://api.nbrb.by/exrates/rates?periodicity=0',
            timeout=EXTERNAL_API_TIMEOUT,
        )
        rates = response.json()
        
        # Оставляем только основные валюты
        main_currencies = ['USD', 'EUR', 'RUB']
        filtered_rates = [r for r in rates if r.get('Cur_Abbreviation') in main_currencies]
        
        context = {
            'rates': filtered_rates,
            'update_date': datetime.now().strftime('%d/%m/%Y %H:%M'),
        }
    except Exception as e:
        context = {
            'rates': [],
            'error': f'Не удалось загрузить курсы валют: {str(e)}',
            'update_date': datetime.now().strftime('%d/%m/%Y %H:%M'),
        }
    
    return render(request, 'shop/currency_rates.html', context)

# ───────────────────────────────────────────
# API 2: ПОГОДА (Open-Meteo — без ключа!)
# ───────────────────────────────────────────
def weather(request):
    """Страница с погодой (бесплатный API без ключа)"""
    city = request.GET.get('city', 'Minsk')
    
    # Координаты городов (можно расширить)
    cities = {
        'Minsk': (53.9, 27.57),
        'Moscow': (55.75, 37.62),
        'Warsaw': (52.23, 21.01),
        'Kiev': (50.45, 30.52),
        'Vilnius': (54.69, 25.28),
    }
    
    lat, lon = cities.get(city, (53.9, 27.57))
    
    try:
        # Open-Meteo API — полностью бесплатный, без ключа
        url = f'https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code&timezone=Europe/Minsk'
        response = requests.get(url, timeout=EXTERNAL_API_TIMEOUT)
        data = response.json()
        
        if response.status_code == 200 and 'current' in data:
            current = data['current']
            
            # Коды погоды в текст
            weather_codes = {
                0: 'Ясно ',
                1: 'Преимущественно ясно ',
                2: 'Переменная облачность ',
                3: 'Пасмурно ',
                45: 'Туман ',
                48: 'Изморозь ',
                51: 'Легкая морось ',
                53: 'Морось ',
                61: 'Небольшой дождь ',
                63: 'Дождь ',
                65: 'Сильный дождь ',
                71: 'Небольшой снег ',
                73: 'Снег ',
                75: 'Сильный снег ',
                80: 'Ливень ',
                95: 'Гроза ',
            }
            
            weather_code = current.get('weather_code', 0)
            
            context = {
                'weather': {
                    'city': city,
                    'temp': current['temperature_2m'],
                    'humidity': current['relative_humidity_2m'],
                    'wind_speed': current['wind_speed_10m'],
                    'description': weather_codes.get(weather_code, 'Неизвестно'),
                    'icon': weather_code,
                },
                'cities': cities.keys(),
                'update_date': datetime.now().strftime('%d/%m/%Y %H:%M'),
            }
        else:
            context = {
                'error': 'Не удалось загрузить погоду. Попробуйте позже.',
                'cities': cities.keys(),
                'update_date': datetime.now().strftime('%d/%m/%Y %H:%M'),
            }
    except Exception as e:
        context = {
            'error': f'Ошибка: {str(e)}',
            'cities': cities.keys(),
            'update_date': datetime.now().strftime('%d/%m/%Y %H:%M'),
        }
    
    return render(request, 'shop/weather.html', context)



# ───────────────────────────────────────────
# КОРЗИНА
# ───────────────────────────────────────────

@login_required
def cart_detail(request):
    """Просмотр корзины пользователя"""
    cart, created = Cart.objects.get_or_create(user=request.user)
    
    context = {
        'cart': cart,
        'cart_items': cart.items.all(),
        'total_cost': cart.total_cost(),
        'total_items': cart.total_items(),
    }
    return render(request, 'shop/cart.html', context)


@login_required
def add_to_cart(request, product_id):
    """Добавление товара в корзину"""
    product = get_object_or_404(Product, pk=product_id)
    
    if not is_customer(request.user):
        messages.error(request, 'Корзина доступна только покупателям')
        return redirect('catalog')
    if product.stock < 1:
        messages.warning(request, f'Товара "{product.name}" нет в наличии')
        return redirect('catalog')
    
    cart, created = Cart.objects.get_or_create(user=request.user)
    
    # Проверяем, есть ли уже этот товар в корзине
    cart_item, created = CartItem.objects.get_or_create(
        cart=cart,
        product=product,
        defaults={'quantity': 1}
    )
    
    if not created:
        # Если товар уже есть — увеличиваем количество
        if cart_item.quantity < product.stock:
            cart_item.quantity += 1
            cart_item.save()
            messages.success(request, f'Количество товара "{product.name}" увеличено до {cart_item.quantity}')
        else:
            messages.warning(request, f'Достигнуто максимальное количество товара "{product.name}" на складе')
    else:
        messages.success(request, f'Товар "{product.name}" добавлен в корзину')
    
    return redirect('catalog')


@login_required
def remove_from_cart(request, cart_item_id):
    """Удаление товара из корзины"""
    cart_item = get_object_or_404(CartItem, pk=cart_item_id)
    
    # Проверяем, что корзина принадлежит текущему пользователю
    if cart_item.cart.user != request.user:
        messages.error(request, 'Вы можете удалять только из своей корзины!')
        return redirect('cart')
    
    product_name = cart_item.product.name
    cart_item.delete()
    messages.success(request, f'Товар "{product_name}" удален из корзины')
    
    return redirect('cart')


@login_required
def update_cart_quantity(request, cart_item_id, action):
    """Изменение количества товара в корзине"""
    cart_item = get_object_or_404(CartItem, pk=cart_item_id)
    
    # Проверяем права
    if cart_item.cart.user != request.user:
        messages.error(request, 'Вы можете изменять только свою корзину!')
        return redirect('cart')
    
    if action == 'increase':
        if cart_item.quantity < cart_item.product.stock:
            cart_item.quantity += 1
            cart_item.save()
            messages.success(request, f'Количество "{cart_item.product.name}" увеличено до {cart_item.quantity}')
        else:
            messages.warning(request, f'Достигнуто максимальное количество на складе')
    
    elif action == 'decrease':
        if cart_item.quantity > 1:
            cart_item.quantity -= 1
            cart_item.save()
            messages.success(request, f'Количество "{cart_item.product.name}" уменьшено до {cart_item.quantity}')
        else:
            cart_item.delete()
            messages.success(request, f'Товар "{cart_item.product.name}" удален из корзины')
    
    return redirect('cart')


# ───────────────────────────────────────────
# ОФОРМЛЕНИЕ ЗАКАЗА
# ───────────────────────────────────────────

@login_required
def checkout(request):
    """Страница оформления заказа (имитация оплаты)"""
    cart = Cart.objects.filter(user=request.user).first()
    
    if not cart or cart.items.count() == 0:
        messages.warning(request, 'Ваша корзина пуста!')
        return redirect('catalog')
    
    if request.method == 'POST':
        # Получаем данные из формы
        customer_name = request.POST.get('customer_name', '')
        customer_phone = request.POST.get('customer_phone', '')
        customer_email = request.POST.get('customer_email', '')
        comment = request.POST.get('comment', '')
        pickup_point_id = request.POST.get('pickup_point')
        promo_code_str = request.POST.get('promo_code', '')
        
        # Валидация
        if not customer_name or not customer_phone:
            messages.error(request, 'Заполните обязательные поля: имя и телефон')
            return redirect('checkout')
        
        # Создаем заказ
        order = Order.objects.create(
            user=request.user,
            total_amount=cart.total_cost(),
            customer_name=customer_name,
            customer_phone=customer_phone,
            customer_email=customer_email,
            comment=comment,
            status='pending'
        )
        
        # Применяем промокод
        if promo_code_str:
            try:
                promo = PromoCode.objects.get(code=promo_code_str)
                if promo.can_be_used():
                    order.promo_code = promo
                    # Пересчитываем сумму с учетом скидки
                    discount = order.total_amount * Decimal(promo.discount_percent) / Decimal('100')
                    order.total_amount -= discount
                    promo.usage_count += 1
                    promo.save()
                    messages.success(request, f'Промокод {promo.code} применен! Скидка {promo.discount_percent}%')
                else:
                    messages.warning(request, 'Промокод недействителен или истек')
            except PromoCode.DoesNotExist:
                messages.warning(request, 'Промокод не найден')
        
        # Привязываем точку самовывоза
        if pickup_point_id:
            try:
                pickup_point = PickupPoint.objects.get(pk=pickup_point_id)
                order.pickup_point = pickup_point
            except PickupPoint.DoesNotExist:
                pass
        
        order.save()
        
        # Переносим товары из корзины в заказ
        for cart_item in cart.items.all():
            OrderItem.objects.create(
                order=order,
                product=cart_item.product,
                product_name=cart_item.product.name,
                price=cart_item.product.current_price,
                quantity=cart_item.quantity
            )
            # Уменьшаем остаток на складе
            product = cart_item.product
            product.stock -= cart_item.quantity
            product.save()
        
        # Очищаем корзину
        cart.items.all().delete()
        
        # Имитация оплаты
        order.status = 'paid'
        order.paid_at = timezone.now()
        order.save()
        
        messages.success(request, f'Заказ #{order.pk} успешно оплачен! Сумма: {order.total_amount} BYN')
        return redirect('order_confirmation', order_id=order.pk)
    
    # GET запрос — показываем форму оформления
    pickup_points = PickupPoint.objects.filter(is_active=True)
    
    context = {
        'cart': cart,
        'cart_items': cart.items.all(),
        'total_cost': cart.total_cost(),
        'pickup_points': pickup_points,
    }
    return render(request, 'shop/checkout.html', context)


@login_required
def order_confirmation(request, order_id):
    """Подтверждение заказа"""
    order = get_object_or_404(Order, pk=order_id)
    
    # Проверяем, что заказ принадлежит пользователю
    if order.user != request.user and not request.user.is_superuser:
        messages.error(request, 'Вы не можете просматривать этот заказ!')
        return redirect('index')
    
    context = {
        'order': order,
        'order_items': order.items.all(),
    }
    return render(request, 'shop/order_confirmation.html', context)


# ───────────────────────────────────────────
# ОБНОВЛЕННАЯ ГЛАВНАЯ СТРАНИЦА
# ───────────────────────────────────────────

def index(request):
    """Главная страница с баннерами, каталогом, новостями и партнерами"""
    logger.info('Запрос главной страницы')
    
    # Информация о компании
    company = CompanyInfo.objects.first()
    
    # Последняя опубликованная статья
    latest_article = Article.objects.filter(is_published=True).first()
    
    # Активные баннеры
    banners = Banner.objects.filter(is_active=True)[:5]
    
    # Популярные товары для каталога на главной
    featured_products = Product.objects.all()[:6]
    
    # Активные партнеры
    partners = Partner.objects.filter(is_active=True)
    
    # Статистика
    total_products = Product.objects.count()
    total_sales = Sale.objects.count()
    
    context = {
        'company': company,
        'latest_article': latest_article,
        'banners': banners,
        'featured_products': featured_products,
        'partners': partners,
        'total_products': total_products,
        'total_sales': total_sales,
    }
    return render(request, 'shop/index.html', context)

# ───────────────────────────────────────────
# УДАЛЕНИЕ ОТЗЫВА
# ───────────────────────────────────────────
@login_required
def delete_review(request, review_id):
    """Удаление своего отзыва"""
    review = get_object_or_404(Review, pk=review_id)
    
    # Проверяем, что отзыв принадлежит текущему пользователю
    if review.author != request.user and not request.user.is_superuser:
        messages.error(request, 'Вы можете удалять только свои отзывы!')
        return redirect('reviews')
    
    review.delete()
    messages.success(request, 'Отзыв удалён!')
    return redirect('reviews')


# ───────────────────────────────────────────
# РЕДАКТИРОВАНИЕ ОТЗЫВА (UPDATE)
# ───────────────────────────────────────────
@login_required
def edit_review(request, review_id):
    """Редактирование своего отзыва"""
    review = get_object_or_404(Review, pk=review_id)
    
    # Проверяем, что отзыв принадлежит текущему пользователю
    if review.author != request.user and not request.user.is_superuser:
        messages.error(request, 'Вы можете редактировать только свои отзывы!')
        return redirect('reviews')
    
    if request.method == 'POST':
        form = ReviewForm(request.POST, instance=review)  # ← instance = UPDATE
        if form.is_valid():
            review = form.save(commit=False)
            review.is_moderated = False  # изменённый текст снова проверяется
            review.save()
            messages.success(request, 'Отзыв обновлён и будет опубликован после повторной модерации!')
            return redirect('reviews')
    else:
        form = ReviewForm(instance=review)  # ← заполняем форму данными отзыва
    
    context = {
        'form': form,
        'review': review,
        'is_edit': True,  # ← флаг, что это редактирование
    }
    return render(request, 'shop/add_review.html', context)


# ───────────────────────────────────────────
# ТЕКСТОВЫЙ КАЛЕНДАРЬ
# ───────────────────────────────────────────
def calendar_view(request):
    """Текстовый календарь на текущий месяц"""
    now = timezone.now()          # ← DateTime (с временем)
    today = now.date()            # ← Date (только дата, для сравнения)
    
    # Некорректные параметры заменяются текущим годом/месяцем
    try:
        year = int(request.GET.get('year', now.year))
        month = int(request.GET.get('month', now.month))
    except ValueError:
        year, month = now.year, now.month
    if not (1 <= month <= 12 and 1 <= year <= 9999):
        year, month = now.year, now.month
    
    # Генерируем текстовый календарь
    cal = calendar.TextCalendar(calendar.MONDAY)  # Понедельник — первый день
    calendar_text = cal.formatmonth(year, month)
    
    # Предыдущий и следующий месяц
    prev_month = month - 1 if month > 1 else 12
    prev_year = year if month > 1 else year - 1
    next_month = month + 1 if month < 12 else 1
    next_year = year if month < 12 else year + 1
    
    # Название месяца
    month_name = MONTH_NAMES_RU[month]
    
    context = {
        'calendar_text': calendar_text,
        'year': year,
        'month': month,
        'month_name': month_name,
        'prev_year': prev_year,
        'prev_month': prev_month,
        'next_year': next_year,
        'next_month': next_month,
        'today': today,
        'now': timezone.localtime(now),
        'time_zone': timezone.get_current_timezone_name(),
    }
    return render(request, 'shop/calendar.html', context)