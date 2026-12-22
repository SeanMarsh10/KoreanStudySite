import csv
import io

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import GRAMMAR_PAIRS, Card, Deck, GoalState, GrammarAttempt, GrammarQuestion, JournalEntry, Mistake, Playlist
from .serializers import (
    CardSerializer, DeckSerializer, GrammarAttemptSerializer, GrammarQuestionSerializer, JournalEntrySerializer, MistakeSerializer, PlaylistSerializer,
)


CSV_FIELDS = ["deck", "korean", "english", "romanization", "example", "notes"]


class DeckViewSet(viewsets.ModelViewSet):
    serializer_class = DeckSerializer

    def get_queryset(self):
        return Deck.objects.filter(owner=self.request.user).order_by("name")

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @action(detail=True)
    def study(self, request, pk=None):
        """Cards that are due now, in random order."""
        cards = self.get_object().cards.filter(due__lte=timezone.now()).order_by("?")
        return Response(CardSerializer(cards, many=True, context={"request": request}).data)


class PlaylistViewSet(viewsets.ModelViewSet):
    serializer_class = PlaylistSerializer

    def get_queryset(self):
        return Playlist.objects.filter(owner=self.request.user).prefetch_related("decks").order_by("name")

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @action(detail=True)
    def study(self, request, pk=None):
        """Due cards from every deck in the playlist."""
        decks = self.get_object().decks.all()
        cards = Card.objects.filter(deck__in=decks, due__lte=timezone.now()).order_by("?")
        return Response(CardSerializer(cards, many=True, context={"request": request}).data)


class JournalViewSet(viewsets.ModelViewSet):
    serializer_class = JournalEntrySerializer

    def get_queryset(self):
        return JournalEntry.objects.filter(owner=self.request.user).order_by("-date")

    def create(self, request, *args, **kwargs):
        """One entry per day: saving a date that already has an entry updates it."""
        s = self.get_serializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        entry, _ = JournalEntry.objects.update_or_create(
            owner=request.user, date=d["date"], defaults={"body": d["body"], "note": d.get("note", "")}
        )
        return Response(self.get_serializer(entry).data)


class CardViewSet(viewsets.ModelViewSet):
    serializer_class = CardSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        qs = Card.objects.filter(deck__owner=self.request.user).order_by("-id")
        deck, q = self.request.query_params.get("deck"), self.request.query_params.get("q")
        if deck:
            qs = qs.filter(deck_id=deck)
        if q:
            qs = qs.filter(Q(korean__icontains=q) | Q(english__icontains=q) | Q(romanization__icontains=q))
        return qs

    @action(detail=False)
    def study(self, request):
        """Due cards from every deck (the 'All cards' list)."""
        cards = self.get_queryset().filter(due__lte=timezone.now()).order_by("?")
        return Response(CardSerializer(cards, many=True, context={"request": request}).data)

    @action(detail=False)
    def export(self, request):
        """CSV of the cards in view (one deck with ?deck=ID, otherwise all). Pictures are not included."""
        resp = HttpResponse(content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = 'attachment; filename="hangul-cards.csv"'
        resp.write("\ufeff")  # BOM so Excel reads Hangul correctly
        w = csv.writer(resp)
        w.writerow(CSV_FIELDS)
        for c in self.get_queryset().select_related("deck").order_by("deck__name", "id"):
            w.writerow([c.deck.name, c.korean, c.english, c.romanization, c.example, c.notes])
        return resp

    @action(detail=False, methods=["post"], url_path="import")
    def import_csv(self, request):
        """Needs 'korean' and 'english' columns. A 'deck' column sends each row to that deck (created if new);
        rows without one go to the deck chosen in the request. Duplicates are skipped."""
        upload = request.FILES.get("file")
        if not upload:
            return Response({"detail": "Choose a CSV file."}, status=status.HTTP_400_BAD_REQUEST)
        raw = upload.read()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp949", errors="replace")  # Korean Excel often saves CSV this way
        reader = csv.DictReader(io.StringIO(text))
        reader.fieldnames = [(h or "").strip().lower() for h in (reader.fieldnames or [])]
        if not {"korean", "english"} <= set(reader.fieldnames):
            return Response({"detail": "The file needs 'korean' and 'english' columns."}, status=status.HTTP_400_BAD_REQUEST)

        decks = {d.name: d for d in Deck.objects.filter(owner=request.user)}
        target = Deck.objects.filter(owner=request.user, pk=request.data.get("deck") or 0).first()
        seen = {(k.lower(), e.lower()) for k, e in Card.objects.filter(deck__owner=request.user).values_list("korean", "english")}
        created = skipped = invalid = 0
        with transaction.atomic():
            for row in reader:
                get = lambda k: (row.get(k) or "").strip()
                ko, en, rom, name = get("korean"), get("english"), get("romanization"), get("deck")
                deck = decks.get(name) if name else target
                if name and deck is None:
                    deck = decks[name] = Deck.objects.create(owner=request.user, name=name[:100])
                if not ko or not en or deck is None or max(len(ko), len(en), len(rom)) > 200:
                    invalid += 1
                    continue
                if (ko.lower(), en.lower()) in seen:
                    skipped += 1
                    continue
                seen.add((ko.lower(), en.lower()))
                Card.objects.create(deck=deck, korean=ko, english=en, romanization=rom, example=get("example"), notes=get("notes"))
                created += 1
        return Response({"created": created, "skipped": skipped, "invalid": invalid})

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        card = self.get_object()
        card.record_review(bool(request.data.get("correct")))
        return Response(CardSerializer(card, context={"request": request}).data)


@api_view(["POST"])
@permission_classes([AllowAny])
def register(request):
    username = (request.data.get("username") or "").strip()
    password = request.data.get("password") or ""
    if not username or User.objects.filter(username=username).exists():
        return Response({"detail": "Choose a different username."}, status=status.HTTP_400_BAD_REQUEST)
    try:
        validate_password(password)
    except ValidationError as e:
        return Response({"detail": " ".join(e.messages)}, status=status.HTTP_400_BAD_REQUEST)
    user = User.objects.create_user(username=username, password=password)
    return Response({"token": Token.objects.create(user=user).key}, status=status.HTTP_201_CREATED)


class MistakeViewSet(viewsets.ModelViewSet):
    serializer_class = MistakeSerializer

    def get_queryset(self):
        return Mistake.objects.filter(owner=self.request.user).order_by("-count", "pattern")

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @action(detail=True, methods=["post"])
    def bump(self, request, pk=None):
        """It happened again: add one to the tally."""
        m = self.get_object()
        m.count += 1
        m.save()
        return Response(self.get_serializer(m).data)


@api_view(["GET", "PATCH"])
def goals(request):
    """Plan progress: start date, ticked checklist items, and card counts. Created on first visit."""
    cards = Card.objects.filter(deck__owner=request.user)
    state, _ = GoalState.objects.get_or_create(owner=request.user, defaults={"start_words": cards.count()})
    if request.method == "PATCH":
        done = request.data.get("done")
        if isinstance(done, list) and len(done) <= 200 and all(isinstance(x, str) and len(x) <= 60 for x in done):
            state.done = done
        if request.data.get("start_date"):
            state.start_date = serializers.DateField().to_internal_value(request.data["start_date"])
        state.save()
    return Response({
        "start_date": state.start_date, "start_words": state.start_words, "done": state.done,
        "total": cards.count(),
        "learned": cards.filter(box__gte=3).count(),  # answered correctly at least twice in a row
        "due": cards.filter(due__lte=timezone.now()).count(),
    })


MAX_ATTEMPTS = 100


@api_view(["POST"])
def grammar_attempts(request):
    """Save one drill session's answers: a list of {pair, correct}, at most 100 items."""
    data = request.data
    if not isinstance(data, list) or not data:
        return Response({"detail": "Send a list of answers."}, status=status.HTTP_400_BAD_REQUEST)
    if len(data) > MAX_ATTEMPTS:
        return Response({"detail": f"Send at most {MAX_ATTEMPTS} answers at a time."}, status=status.HTTP_400_BAD_REQUEST)
    s = GrammarAttemptSerializer(data=data, many=True)
    s.is_valid(raise_exception=True)
    GrammarAttempt.objects.bulk_create(GrammarAttempt(owner=request.user, **d) for d in s.validated_data)
    return Response({"saved": len(s.validated_data)}, status=status.HTTP_201_CREATED)


@api_view(["GET"])
def grammar_stats(request):
    """All-time {total, correct} per particle pair for this user (pairs never tried show zeros)."""
    stats = {p: {"total": 0, "correct": 0} for p in GRAMMAR_PAIRS}
    rows = (GrammarAttempt.objects.filter(owner=request.user).values("pair")
            .annotate(total=Count("id"), correct=Count("id", filter=Q(correct=True))))
    for r in rows:
        if r["pair"] in stats:
            stats[r["pair"]] = {"total": r["total"], "correct": r["correct"]}
    return Response(stats)


QUESTION_FIELDS = ["topic", "pair", "level", "context", "sentence", "choices", "answer", "english", "explanation"]
QUESTION_LIMITS = {f.name: f.max_length for f in GrammarQuestion._meta.fields if getattr(f, "max_length", None)}


def parse_question_row(row):
    """Clean one CSV row into GrammarQuestion fields, or return None if it is not a usable question."""
    d = {k: (row.get(k) or "").strip() for k in QUESTION_FIELDS}
    if not all(d[k] for k in ["topic", "pair", "sentence", "choices", "answer", "english"]):
        return None
    if d["pair"] not in GRAMMAR_PAIRS:
        return None
    if any(len(d[k]) > n for k, n in QUESTION_LIMITS.items() if k in d):
        return None
    choices = [c.strip() for c in d["choices"].split("|")]
    if len(choices) != 2 or not all(choices) or choices[0] == choices[1] or d["answer"] not in choices:
        return None
    if d["sentence"].count("___") != 1 or "____" in d["sentence"]:  # exactly one blank of three underscores
        return None
    try:
        d["level"] = int(d["level"] or 1)
    except ValueError:
        return None
    if not 0 <= d["level"] <= 32767:
        return None
    d["choices"] = "|".join(choices)
    return d


class GrammarQuestionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = GrammarQuestionSerializer

    def get_queryset(self):
        qs = GrammarQuestion.objects.filter(owner=self.request.user).order_by("level", "pair", "id")
        pair = self.request.query_params.get("pair")
        return qs.filter(pair=pair) if pair else qs

    @action(detail=False, methods=["post"], url_path="import", parser_classes=[MultiPartParser, FormParser])
    def import_csv(self, request):
        """CSV columns: topic,pair,level,context,sentence,choices,answer,english,explanation (UTF-8, BOM optional).
        Duplicates (same sentence and English) are skipped; rows that fail parse_question_row are counted invalid."""
        upload = request.FILES.get("file")
        if not upload:
            return Response({"detail": "Choose a CSV file."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            text = upload.read().decode("utf-8-sig")
        except UnicodeDecodeError:
            return Response({"detail": "Save the file as UTF-8 and try again."}, status=status.HTTP_400_BAD_REQUEST)
        reader = csv.DictReader(io.StringIO(text))
        reader.fieldnames = [(h or "").strip().lower() for h in (reader.fieldnames or [])]
        missing = [k for k in QUESTION_FIELDS if k not in reader.fieldnames]
        if missing:
            return Response({"detail": f"The file is missing these columns: {', '.join(missing)}."}, status=status.HTTP_400_BAD_REQUEST)

        key = lambda s, e: (s.lower(), e.lower())  # MySQL compares case-insensitively, so match that here
        seen = {key(s, e) for s, e in GrammarQuestion.objects.filter(owner=request.user).values_list("sentence", "english")}
        created = skipped = invalid = 0
        with transaction.atomic():
            for row in reader:
                d = parse_question_row(row)
                if d is None:
                    invalid += 1
                elif key(d["sentence"], d["english"]) in seen:
                    skipped += 1
                else:
                    seen.add(key(d["sentence"], d["english"]))
                    GrammarQuestion.objects.create(owner=request.user, **d)
                    created += 1
        return Response({"created": created, "skipped": skipped, "invalid": invalid})
