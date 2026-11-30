"""Page Object: каждая страница — класс с локаторами и действиями пользователя.

Тесты обращаются к страницам только через эти методы, поэтому при изменении вёрстки
правится один класс, а не все тесты.
"""
from .base_page import BasePage
from .cart_page import CartPage
from .catalog_page import CatalogPage
from .checkout_page import CheckoutPage
from .login_page import LoginPage
from .order_page import OrderPage
from .register_page import RegisterPage
from .reviews_page import AddReviewPage, ReviewsPage

__all__ = ['BasePage', 'CartPage', 'CatalogPage', 'CheckoutPage', 'LoginPage', 'OrderPage',
           'RegisterPage', 'AddReviewPage', 'ReviewsPage']
