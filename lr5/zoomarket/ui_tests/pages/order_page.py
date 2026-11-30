from .base_page import BasePage


class OrderPage(BasePage):
    """Страница подтверждения заказа /order/<id>/confirmation/."""

    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.heading = page.get_by_role('heading', name='Заказ успешно оформлен!')
        self.status = page.locator('p', has_text='Статус:')
        self.total = page.locator('tr', has_text='Итого:')
