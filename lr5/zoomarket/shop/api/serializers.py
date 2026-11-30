"""Сериализаторы REST API."""
from rest_framework import serializers

from shop.models import CartItem, Order, OrderItem, Product, Review, phone_validator


class ProductSerializer(serializers.ModelSerializer):
    category = serializers.CharField(source='category.name', default=None)
    price = serializers.DecimalField(source='current_price', max_digits=10, decimal_places=2)

    class Meta:
        model = Product
        fields = ['id', 'article', 'name', 'category', 'price', 'stock']


class ReviewSerializer(serializers.ModelSerializer):
    author = serializers.CharField(source='author.username')

    class Meta:
        model = Review
        fields = ['id', 'author', 'rating', 'text', 'created_at']


class ProductDetailSerializer(ProductSerializer):
    reviews = serializers.SerializerMethodField()

    class Meta(ProductSerializer.Meta):
        fields = ProductSerializer.Meta.fields + ['description', 'reviews']

    def get_reviews(self, product):
        approved = product.reviews.filter(is_moderated=True)
        return ReviewSerializer(approved, many=True).data


class CartItemSerializer(serializers.ModelSerializer):
    product_id = serializers.IntegerField(source='product.id')
    product_name = serializers.CharField(source='product.name')
    price = serializers.DecimalField(source='product.current_price', max_digits=10,
                                     decimal_places=2)
    total = serializers.DecimalField(source='total_cost', max_digits=12, decimal_places=2)

    class Meta:
        model = CartItem
        fields = ['id', 'product_id', 'product_name', 'price', 'quantity', 'total']


class CartItemCreateSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, default=1)


class CartItemUpdateSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1)


class OrderCreateSerializer(serializers.Serializer):
    customer_name = serializers.CharField(max_length=200)
    customer_phone = serializers.CharField(max_length=20, validators=[phone_validator])
    customer_email = serializers.EmailField(required=False, allow_blank=True)
    pickup_point_id = serializers.IntegerField(required=False, allow_null=True)
    promo_code = serializers.CharField(required=False, allow_blank=True, max_length=50)
    comment = serializers.CharField(required=False, allow_blank=True)


class OrderItemSerializer(serializers.ModelSerializer):
    product_id = serializers.IntegerField(source='product.id', default=None)
    total = serializers.DecimalField(source='total_cost', max_digits=12, decimal_places=2)

    class Meta:
        model = OrderItem
        fields = ['product_id', 'product_name', 'price', 'quantity', 'total']


class OrderSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display')
    promo_code = serializers.CharField(source='promo_code.code', default=None)
    pickup_point = serializers.CharField(source='pickup_point.name', default=None)
    items = OrderItemSerializer(many=True)

    class Meta:
        model = Order
        fields = ['id', 'status', 'status_display', 'total_amount', 'promo_code',
                  'pickup_point', 'customer_name', 'customer_phone', 'customer_email',
                  'comment', 'created_at', 'paid_at', 'items']


class OrderStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=[c for c, _ in Order.STATUS_CHOICES])
