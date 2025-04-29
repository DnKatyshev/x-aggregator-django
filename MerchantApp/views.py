from django.shortcuts import render

def main_view(request):
    """
    Представление для главной страницы сайта.
    Рендерит шаблон templates/main/main_site.html
    и возвращает его в ответ на GET-запрос.
    """
    context = {
        'title': 'Главная',  
    }
    # Отдаём шаблон, внутри которого будет жить React
    return render(request, 'main/main_site.html', context)
