import os
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'zoomarket.settings')
django.setup()

# Импорт моделей возможен только после django.setup()
from shop.models import Article, CompanyInfo, Contact, Employee  # noqa: E402

# Добавляем картинки всем новостям
for article in Article.objects.all():
    article.image = 'articles/default_news.jpg'
    article.save()
print(f"✅ Новости: {Article.objects.count()} шт. — картинки добавлены")

# Добавляем фото всем контактам
for contact in Contact.objects.all():
    contact.photo = 'contacts/default_contact.jpg'
    contact.save()
print(f"✅ Контакты: {Contact.objects.count()} шт. — фото добавлены")

# Добавляем логотип компании
company = CompanyInfo.objects.first()
if company:
    company.logo = 'company/default_logo.jpg'
    company.save()
    print("✅ Компания — логотип добавлен")

# Добавляем фото сотрудникам
for employee in Employee.objects.all():
    employee.photo = 'contacts/default_contact.jpg'
    employee.save()
print(f"✅ Сотрудники: {Employee.objects.count()} шт. — фото добавлены")

print("\n🎉 Готово! Все картинки привязаны.")
