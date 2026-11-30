from .base_page import BasePage


class CartPage(BasePage):
    path = '/cart/'

    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.total = page.locator('tfoot')
        self.checkout_button = page.locator('a[href$="/checkout/"]').last

    def item(self, product_name):
        return self.page.locator('tbody tr').filter(has_text=product_name)

    def quantity(self, product_name):
        return self.item(product_name).locator('td[headers=quantity] span')

    def increase(self, product_name):
        self.item(product_name).get_by_label('Увеличить количество').click()

    def go_to_checkout(self):
        self.checkout_button.click()
