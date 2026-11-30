from .base_page import BasePage


class LoginPage(BasePage):
    path = '/accounts/login/'

    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.username = page.locator('#id_username')
        self.password = page.locator('#id_password')
        self.submit = page.locator('form button[type=submit]')
        self.form = page.locator('form')

    def login(self, username, password):
        self.username.fill(username)
        self.password.fill(password)
        self.submit.click()
