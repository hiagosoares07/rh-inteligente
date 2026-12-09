from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from vacancies.models import Stage, Vacancy


def _can_manage(user):
    return user.is_superuser or user.groups.filter(name__in=('Administrador', 'Recrutador')).exists()


@login_required
def vacancy_list(request):
    if not _can_manage(request.user):
        return render(request, '403.html', status=403)
    return render(request, 'vacancies/list.html', {'vacancies': Vacancy.objects.all()})


@login_required
@require_http_methods(['GET', 'POST'])
def vacancy_create(request):
    if not _can_manage(request.user):
        return render(request, '403.html', status=403)
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        if not title:
            messages.error(request, 'Informe o título da vaga.')
            return render(request, 'vacancies/form.html', status=400)
        vacancy = Vacancy.objects.create(
            title=title,
            description=request.POST.get('description', '').strip(),
            company=request.POST.get('company', '').strip(),
            status=request.POST.get('status', Vacancy.Status.OPEN),
            keywords=request.POST.get('keywords', '').strip(),
            requirements=request.POST.get('requirements', '').strip(),
            responsible=request.user,
        )
        for index, name in enumerate(('Triagem', 'Entrevista', 'Oferta'), start=1):
            Stage.objects.create(vacancy=vacancy, name=name, order=index)
        messages.success(request, 'Vaga cadastrada.')
        return redirect('vacancies:list')
    return render(request, 'vacancies/form.html')


@login_required
@require_http_methods(["GET", "POST"])
def vacancy_detail(request, pk):
    if not _can_manage(request.user):
        return render(request, "403.html", status=403)
    from django.shortcuts import get_object_or_404
    vacancy = get_object_or_404(Vacancy, pk=pk)
    if request.method == "POST":
        vacancy.title = request.POST.get("title", vacancy.title).strip() or vacancy.title
        vacancy.description = request.POST.get("description", vacancy.description).strip()
        vacancy.company = request.POST.get("company", vacancy.company).strip()
        vacancy.status = request.POST.get("status", vacancy.status)
        vacancy.keywords = request.POST.get("keywords", vacancy.keywords).strip()
        vacancy.requirements = request.POST.get("requirements", vacancy.requirements).strip()
        vacancy.save()
        messages.success(request, "Vaga atualizada.")
        return redirect("vacancies:list")
    return render(request, "vacancies/detail.html", {"vacancy": vacancy})