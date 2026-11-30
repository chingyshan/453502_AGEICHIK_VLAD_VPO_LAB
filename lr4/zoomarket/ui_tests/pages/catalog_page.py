from decimal import Decimal

from .base_page import BasePage


class CatalogPage(BasePage):
    path = '/catalog/'

    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.search_input = page.locator('input[name=search]')
        self.sort_select = page.locator('select[name=sort]')
        self.find_button = page.locator('form button[type=submit]')
        self.rows = page.locator('tbody tr')

    def search(self, text, sort=None):
        self.search_input.fill(text)
        if sort:
            self.sort_select.select_option(sort)
        self.find_button.click()
        self.page.wait_for_url('**/catalog/?*')

    def row(self, article):
        return self.rows.filter(has_text=article)

    def add_to_cart(self, article):
        self.row(article).get_by_role('link', name='В корзину').click()

    def prices(self):
        cells = self.page.locator('tbody tr td:nth-child(4)').all_inner_texts()
        return [Decimal(c.split()[0].replace(',', '.')) for c in cells]
