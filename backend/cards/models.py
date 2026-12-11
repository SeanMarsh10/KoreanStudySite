from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

# Leitner boxes: days to wait before a card in that box is due again.
INTERVAL_DAYS = {1: 0, 2: 1, 3: 3, 4: 7, 5: 21}


class Deck(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="decks")
    name = models.CharField(max_length=100)
    created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Card(models.Model):
    deck = models.ForeignKey(Deck, on_delete=models.CASCADE, related_name="cards")
    korean = models.CharField(max_length=200)
    english = models.CharField(max_length=200)
    romanization = models.CharField(max_length=200, blank=True)
    example = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    image = models.ImageField(upload_to="cards/", blank=True, null=True)
    box = models.PositiveSmallIntegerField(default=1)
    due = models.DateTimeField(default=timezone.now)

    def record_review(self, correct):
        self.box = min(self.box + 1, 5) if correct else 1
        self.due = timezone.now() + timedelta(days=INTERVAL_DAYS[self.box])
        self.save()
        Review.objects.create(card=self, correct=correct)


class Review(models.Model):
    card = models.ForeignKey(Card, on_delete=models.CASCADE, related_name="reviews")
    correct = models.BooleanField()
    at = models.DateTimeField(auto_now_add=True)


class Playlist(models.Model):
    """A named study set made from two or more decks. Holds no cards of its own."""
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="playlists")
    name = models.CharField(max_length=100)
    decks = models.ManyToManyField(Deck, related_name="playlists")
    created = models.DateTimeField(auto_now_add=True)


class JournalEntry(models.Model):
    """One private journal entry per user per day."""
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="journal")
    date = models.DateField()
    body = models.TextField()
    note = models.TextField(blank=True)  # optional English note on what you meant to say
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["owner", "date"], name="one_entry_per_day")]


class GoalState(models.Model):
    """Per-user progress on the study plan (shown on the Goals page)."""
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="goals")
    start_date = models.DateField(default=timezone.localdate)
    start_words = models.PositiveIntegerField(default=0)  # cards you already had when the plan started
    done = models.JSONField(default=list, blank=True)     # ids of the checklist items you have ticked


class Mistake(models.Model):
    """A recurring mistake to watch for, with a tally of how often it comes back."""
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="mistakes")
    pattern = models.CharField(max_length=100)
    note = models.TextField(blank=True)
    count = models.PositiveIntegerField(default=1)
    updated = models.DateTimeField(auto_now=True)
