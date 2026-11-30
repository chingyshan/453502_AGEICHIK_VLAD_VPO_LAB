from django.shortcuts import redirect
from django.urls import reverse

class LoginRedirectMiddleware:
    """Перенаправляет пользователя в нужный личный кабинет после входа"""
    
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Если пользователь только что вошёл и запрашивает /accounts/profile/
        if request.path == '/accounts/profile/' and request.user.is_authenticated:
            # Проверяем, сотрудник или покупатель
            if hasattr(request.user, 'employee'):
                return redirect('employee_dashboard')
            elif hasattr(request.user, 'customer'):
                return redirect('customer_dashboard')
            else:
                return redirect('index')
        
        response = self.get_response(request)
        return response