from playwright.sync_api import Page, expect


class BasePage:
    """Общее для всех страниц: открытие по пути, сообщения, шапка."""
    path = '/'

    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url
        self.messages = page.locator('ul.messages li')
        self.user_info = page.locator('.user-info')

    def open(self, path=None):
        self.page.goto(self.base_url + (path or self.path))
        return self

    def expect_message(self, text):
        """Явное ожидание сообщения (вместо паузы)."""
        expect(self.messages.filter(has_text=text)).to_be_visible()

    def expect_path(self, path):
        expect(self.page).to_have_url(self.base_url + path)
