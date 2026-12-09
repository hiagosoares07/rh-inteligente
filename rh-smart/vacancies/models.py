from django.conf import settings
from django.db import models


class Vacancy(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Aberta"
        PAUSED = "paused", "Pausada"
        CLOSED = "closed", "Encerrada"

    title = models.CharField("título", max_length=200)
    description = models.TextField("descrição", blank=True)
    company = models.CharField("empresa ou área", max_length=200, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    keywords = models.TextField("palavras-chave", blank=True)
    requirements = models.TextField("requisitos", blank=True)
    responsible = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="responsável",
        on_delete=models.PROTECT,
        related_name="responsible_vacancies",
    )
    created_at = models.DateTimeField("data de criação", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "vaga"
        verbose_name_plural = "vagas"

    def __str__(self):
        return self.title


class Stage(models.Model):
    vacancy = models.ForeignKey(Vacancy, on_delete=models.CASCADE, related_name="stages")
    name = models.CharField("nome", max_length=100)
    order = models.PositiveIntegerField("ordem", default=0)

    class Meta:
        ordering = ["vacancy", "order"]
        verbose_name = "etapa"
        verbose_name_plural = "etapas"
        unique_together = ("vacancy", "order")

    def __str__(self):
        return f"{self.vacancy.title} - {self.name}"