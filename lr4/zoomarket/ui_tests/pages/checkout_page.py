from .base_page import BasePage


class CheckoutPage(BasePage):
    path = '/checkout/'

    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.name = page.locator('#customer_name')
        self.phone = page.locator('#customer_phone')
        self.email = page.locator('#customer_email')
        self.promo = page.locator('#promo_code')
        self.submit = page.locator('#checkout-form button[type=submit]')

    def fill(self, name='', phone='', email='', promo=''):
        self.name.fill(name)
        self.phone.fill(phone)
        self.email.fill(email)
        self.promo.fill(promo)

    def place_order(self, **data):
        self.fill(**data)
        self.submit.click()
