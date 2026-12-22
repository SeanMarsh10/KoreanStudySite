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


# Pair ids for grammar attempts. The first group is auto-generated from nouns (PAIRS in frontend/src/korean.js);
# the second is for authored meaning-based questions (MEANING_PAIRS in frontend/src/Grammar.vue).
GRAMMAR_PAIRS = [
    "topic", "subject", "object", "with-formal", "with-spoken", "copula", "by-means",
    "e-eseo", "eun-i", "do", "eul-i", "ege-e", "buteo-kkaji", "ro", "time-e",
]


class GrammarAttempt(models.Model):
    """One answer in a grammar drill, saved in a batch at the end of each session."""
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="grammar_attempts")
    pair = models.CharField(max_length=30, choices=[(p, p) for p in GRAMMAR_PAIRS])
    correct = models.BooleanField()
    at = models.DateTimeField(auto_now_add=True)


class GrammarQuestion(models.Model):
    """An authored question where the right particle depends on meaning, not sound. Imported from CSV."""
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="grammar_questions")
    topic = models.CharField(max_length=30)
    pair = models.CharField(max_length=30, choices=[(p, p) for p in GRAMMAR_PAIRS])
    level = models.PositiveSmallIntegerField(default=1)
    context = models.CharField(max_length=255, blank=True)  # optional line shown above the sentence
    sentence = models.CharField(max_length=255)             # exactly one ___ blank
    choices = models.CharField(max_length=100)              # two options separated by |, e.g. "에|에서"; "(none)" = no particle
    answer = models.CharField(max_length=50)
    english = models.CharField(max_length=255)
    explanation = models.TextField(blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["owner", "sentence", "english"], name="one_question_per_sentence")]
