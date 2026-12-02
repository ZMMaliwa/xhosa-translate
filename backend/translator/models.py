from django.db import models


class GlossaryTerm(models.Model):
    """A curated isiXhosa <-> English term the translator must respect."""

    class Domain(models.TextChoices):
        GENERAL = "general", "General"
        GREETINGS = "greetings", "Greetings & phrases"
        FAMILY = "family", "Family & people"
        EDUCATION = "education", "Education"
        HEALTH = "health", "Health"
        WORK = "work", "Work & money"
        TECH = "tech", "Technology"

    xhosa = models.CharField(max_length=200)
    english = models.CharField(max_length=200)
    part_of_speech = models.CharField(max_length=30, blank=True)
    domain = models.CharField(max_length=20, choices=Domain.choices, default=Domain.GENERAL)
    notes = models.CharField(max_length=300, blank=True, help_text="Usage notes, e.g. singular vs plural")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["xhosa"]
        constraints = [
            models.UniqueConstraint(fields=["xhosa", "english"], name="unique_term_pair"),
        ]

    def __str__(self):
        return f"{self.xhosa} = {self.english}"


class Translation(models.Model):
    """A log of translations, used for the history panel."""

    class Direction(models.TextChoices):
        XH_EN = "xh-en", "isiXhosa → English"
        EN_XH = "en-xh", "English → isiXhosa"

    direction = models.CharField(max_length=5, choices=Direction.choices)
    source_text = models.TextField()
    translated_text = models.TextField()
    mode = models.CharField(max_length=20, help_text="ai, mt or glossary-only")
    terms_used = models.ManyToManyField(GlossaryTerm, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
