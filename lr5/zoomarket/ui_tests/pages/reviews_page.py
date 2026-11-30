from .base_page import BasePage


class ReviewsPage(BasePage):
    path = '/reviews/'

    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.content = page.locator('.container')


class AddReviewPage(BasePage):
    path = '/reviews/add/'

    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.product = page.locator('#product')
        self.text = page.locator('textarea[name=text]')
        self.submit = page.locator('#review-form button[type=submit]')

    def add(self, product_name, text, rating=5):
        label = next(o for o in self.product.locator('option').all_inner_texts()
                     if product_name in o)
        self.product.select_option(label=label)
        self.page.locator(f'input[name=rating][value="{rating}"]').check()
        self.text.fill(text)
        self.submit.click()
