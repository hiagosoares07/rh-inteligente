from django.contrib import admin

from .models import Stage, Vacancy


class StageInline(admin.TabularInline):
    model = Stage
    extra = 1


@admin.register(Vacancy)
class VacancyAdmin(admin.ModelAdmin):
    list_display = ("title", "company", "status", "responsible", "created_at")
    list_filter = ("status",)
    search_fields = ("title", "company")
    inlines = [StageInline]
