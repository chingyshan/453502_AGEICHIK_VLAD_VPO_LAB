"""REST API ZOOMARKET (ЛР4): вход по токену, каталог, корзина, заказы, статистика.

Авторизация: заголовок `Authorization: Token <ключ>`; ключ выдаёт POST /api/auth/login/.
"""
from decimal import Decimal

from django.contrib.auth import authenticate
from django.db import transaction
from django.db.models import Avg, Count, F, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from shop.models import (
    Cart, CartItem, Category, Order, OrderItem, PickupPoint, Product, PromoCode, Sale,
)
from shop.views import _parse_decimal

from .permissions import IsAdmin, IsCustomer, IsStaffOrAdmin
from .serializers import (
    CartItemCreateSerializer, CartItemSerializer, CartItemUpdateSerializer,
    OrderCreateSerializer, OrderSerializer, OrderStatusSerializer, ProductDetailSerializer,
    ProductSerializer,
)

# Допустимые переходы жизненного цикла заказа (docs/order-lifecycle.md)
ALLOWED_TRANSITIONS = {
    'pending': {'paid', 'cancelled'},
    'paid': {'completed', 'cancelled'},
    'completed': set(),
    'cancelled': set(),
}


def _role(user):
    if user.is_superuser:
        return 'admin'
    if hasattr(user, 'employee'):
        return 'employee'
    if hasattr(user, 'customer'):
        return 'customer'
    return 'user'


@api_view(['POST'])
@permission_classes([AllowAny])
def login(request):
    user = authenticate(username=request.data.get('username'),
                        password=request.data.get('password'))
    if user is None:
        return Response({'detail': 'Неверный логин или пароль.'},
                        status=status.HTTP_400_BAD_REQUEST)
    token, _ = Token.objects.get_or_create(user=user)
    return Response({'token': token.key,
                     'user': {'id': user.id, 'username': user.username, 'role': _role(user)}})


@api_view(['POST'])
def logout(request):
    Token.objects.filter(user=request.user).delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET'])
@permission_classes([AllowAny])
def product_list(request):
    products = Product.objects.select_related('category')
    search = request.query_params.get('search')
    if search:
        products = products.filter(name__icontains=search) | products.filter(
            article__icontains=search)
    category = request.query_params.get('category', '')
    if category.isdigit():
        products = products.filter(category_id=int(category))
    min_price = _parse_decimal(request.query_params.get('min_price'))
    max_price = _parse_decimal(request.query_params.get('max_price'))
    if min_price is not None:
        products = products.filter(current_price__gte=min_price)
    if max_price is not None:
        products = products.filter(current_price__lte=max_price)
    order = {'price_asc': 'current_price', 'price_desc': '-current_price'}
    products = products.order_by(order.get(request.query_params.get('sort'), 'name'))
    return Response(ProductSerializer(products, many=True).data)


@api_view(['GET'])
@permission_classes([AllowAny])
def product_detail(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    return Response(ProductDetailSerializer(product).data)


def _cart_payload(cart):
    items = cart.items.select_related('product')
    return {'items': CartItemSerializer(items, many=True).data,
            'total_items': cart.total_items(), 'total_cost': f'{cart.total_cost():.2f}'}


@api_view(['GET'])
@permission_classes([IsCustomer])
def cart_detail(request):
    cart, _ = Cart.objects.get_or_create(user=request.user)
    return Response(_cart_payload(cart))


@api_view(['POST'])
@permission_classes([IsCustomer])
def cart_add(request):
    data = CartItemCreateSerializer(data=request.data)
    data.is_valid(raise_exception=True)
    product = get_object_or_404(Product, pk=data.validated_data['product_id'])
    if product.stock < 1:
        return Response({'detail': 'Товара нет в наличии.'}, status=status.HTTP_400_BAD_REQUEST)
    cart, _ = Cart.objects.get_or_create(user=request.user)
    item = cart.items.filter(product=product).first()
    quantity = data.validated_data['quantity'] + (item.quantity if item else 0)
    if quantity > product.stock:
        return Response({'detail': 'Недостаточно товара на складе.', 'stock': product.stock},
                        status=status.HTTP_400_BAD_REQUEST)
    if item:
        item.quantity = quantity
        item.save()
    else:
        item = CartItem.objects.create(cart=cart, product=product, quantity=quantity)
    return Response(CartItemSerializer(item).data, status=status.HTTP_201_CREATED)


@api_view(['PATCH', 'DELETE'])
@permission_classes([IsCustomer])
def cart_item(request, item_id):
    # Чужая позиция ищется только в своей корзине -> 404 (защита от IDOR)
    item = get_object_or_404(CartItem, pk=item_id, cart__user=request.user)
    if request.method == 'DELETE':
        item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    data = CartItemUpdateSerializer(data=request.data)
    data.is_valid(raise_exception=True)
    if data.validated_data['quantity'] > item.product.stock:
        return Response({'detail': 'Недостаточно товара на складе.', 'stock': item.product.stock},
                        status=status.HTTP_400_BAD_REQUEST)
    item.quantity = data.validated_data['quantity']
    item.save()
    return Response(CartItemSerializer(item).data)


@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def orders(request):
    if request.method == 'GET':
        own = Order.objects.filter(user=request.user).prefetch_related('items')
        return Response(OrderSerializer(own, many=True).data)
    if not hasattr(request.user, 'customer'):
        return Response({'detail': 'Доступно только покупателям.'},
                        status=status.HTTP_403_FORBIDDEN)
    return _create_order(request)


def _create_order(request):
    form = OrderCreateSerializer(data=request.data)
    form.is_valid(raise_exception=True)
    data = form.validated_data
    pickup = None
    if data.get('pickup_point_id'):
        pickup = PickupPoint.objects.filter(pk=data['pickup_point_id'], is_active=True).first()
        if pickup is None:
            return Response({'pickup_point_id': ['Точка самовывоза не найдена.']},
                            status=status.HTTP_400_BAD_REQUEST)
    cart = Cart.objects.filter(user=request.user).first()
    items = list(cart.items.select_related('product')) if cart else []
    if not items:
        return Response({'detail': 'Корзина пуста.'}, status=status.HTTP_400_BAD_REQUEST)
    shortage = [i.product.name for i in items if i.quantity > i.product.stock]
    if shortage:
        return Response({'detail': 'Недостаточно товара на складе.', 'products': shortage},
                        status=status.HTTP_400_BAD_REQUEST)

    warnings = []
    with transaction.atomic():
        total = sum((i.total_cost() for i in items), Decimal('0'))
        order = Order.objects.create(
            user=request.user, total_amount=total, pickup_point=pickup,
            customer_name=data['customer_name'], customer_phone=data['customer_phone'],
            customer_email=data.get('customer_email', ''), comment=data.get('comment', ''),
            status='pending')
        code = data.get('promo_code')
        if code:
            promo = PromoCode.objects.filter(code=code).first()
            if promo and promo.can_be_used():
                order.promo_code = promo
                order.total_amount -= total * Decimal(promo.discount_percent) / Decimal('100')
                PromoCode.objects.filter(pk=promo.pk).update(usage_count=F('usage_count') + 1)
            else:
                warnings.append('Промокод не найден или недействителен.')
        for i in items:
            OrderItem.objects.create(order=order, product=i.product, product_name=i.product.name,
                                     price=i.product.current_price, quantity=i.quantity)
            Product.objects.filter(pk=i.product.pk).update(stock=F('stock') - i.quantity)
        cart.items.all().delete()
        order.status = 'paid'        # оплата имитируется, как и в веб-интерфейсе
        order.paid_at = timezone.now()
        order.save()
    body = OrderSerializer(order).data
    body['warnings'] = warnings
    return Response(body, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_detail(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    if order.user != request.user and not IsStaffOrAdmin().has_permission(request, None):
        # Не раскрываем существование чужого заказа (защита от IDOR)
        return Response({'detail': 'Не найдено.'}, status=status.HTTP_404_NOT_FOUND)
    return Response(OrderSerializer(order).data)


@api_view(['PATCH'])
@permission_classes([IsAdmin])
def order_status(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    data = OrderStatusSerializer(data=request.data)
    data.is_valid(raise_exception=True)
    new = data.validated_data['status']
    if new not in ALLOWED_TRANSITIONS[order.status]:
        return Response({'detail': f'Недопустимый переход: {order.status} → {new}.'},
                        status=status.HTTP_400_BAD_REQUEST)
    with transaction.atomic():
        if new == 'cancelled':
            for item in order.items.exclude(product=None):
                Product.objects.filter(pk=item.product_id).update(stock=F('stock') + item.quantity)
            if order.promo_code_id:
                PromoCode.objects.filter(pk=order.promo_code_id, usage_count__gt=0).update(
                    usage_count=F('usage_count') - 1)
        if new == 'paid':
            order.paid_at = timezone.now()
        order.status = new
        order.save()
    return Response(OrderSerializer(order).data)


@api_view(['GET'])
@permission_classes([IsStaffOrAdmin])
def statistics(request):
    stats = Sale.objects.aggregate(revenue=Sum('total_cost'), avg=Avg('total_cost'),
                                   count=Count('id'))
    top = Product.objects.annotate(sales_count=Count('sale')).order_by('-sales_count')[:5]
    by_category = Category.objects.annotate(product_count=Count('products')).values(
        'name', 'product_count')
    return Response({
        'total_revenue': f"{stats['revenue'] or 0:.2f}",
        'sales_count': stats['count'],
        'average_check': f"{stats['avg'] or 0:.2f}",
        'top_products': [{'id': p.id, 'name': p.name, 'sales_count': p.sales_count} for p in top],
        'products_by_category': list(by_category),
    })


@api_view(['GET', 'POST', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([AllowAny])
def not_found(request, rest=None):
    return Response({'detail': 'Ресурс API не найден.'}, status=status.HTTP_404_NOT_FOUND)
