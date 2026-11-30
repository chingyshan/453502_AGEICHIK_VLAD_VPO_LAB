from .base_page import BasePage


class RegisterPage(BasePage):
    path = '/accounts/register/'

    FIELDS = ('username', 'email', 'password1', 'password2', 'phone', 'address', 'birth_date')

    def register(self, **data):
        for name in self.FIELDS:
            self.page.locator(f'#id_{name}').fill(str(data[name]))
        self.page.locator('form button[type=submit]').click()
