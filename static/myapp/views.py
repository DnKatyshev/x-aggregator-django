from django.shortcuts import render

def main_view(request):
    """
    Представление для главной страницы сайта.
    Рендерит шаблон templates/main/main_site.html
    и возвращает его в ответ на GET-запрос.
    """
    context = {
        'title': 'Главная',  # если вы используете {{ title }} в шаблоне
    }
    return render(request, 'main/main_site.html', context)
