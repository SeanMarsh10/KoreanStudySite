from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase

from .models import GrammarQuestion

HEADER = "topic,pair,level,context,sentence,choices,answer,english,explanation\n"
GOOD = [
    "particles,e-eseo,1,,도서관___ 공부해요.,에|에서,에서,I study at the library.,Actions happen 에서.",
    "particles,e-eseo,1,,학교___ 가요.,에|에서,에,I go to school.,Destination takes 에.",
    'particles,do,2,"A: 커피 좋아해요?",저___ 좋아해요.,도|(none),도,I like it too.,도 means also.',
]


def upload(text, bom=False):
    data = ("﻿" if bom else "") + text
    return SimpleUploadedFile("q.csv", data.encode("utf-8"), content_type="text/csv")


class GrammarQuestionImportTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user("a", password="x")
        self.client.force_authenticate(self.user)

    def post(self, text, bom=False):
        return self.client.post("/api/grammar/questions/import/", {"file": upload(text, bom)}, format="multipart")

    def test_imports_good_rows_with_bom(self):
        r = self.post(HEADER + "\n".join(GOOD) + "\n", bom=True)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json(), {"created": 3, "skipped": 0, "invalid": 0})
        q = GrammarQuestion.objects.get(pair="do")
        self.assertEqual((q.level, q.context, q.choices, q.answer), (2, "A: 커피 좋아해요?", "도|(none)", "도"))

    def test_rejects_bad_rows(self):
        bad = [
            "particles,e-eseo,1,,도서관___ 공부해요.,에|에서,을,Answer not a choice.,",
            "particles,e-eseo,1,,도서관 공부해요.,에|에서,에서,No blank.,",
            "particles,e-eseo,1,,___ 도서관___ 공부해요.,에|에서,에서,Two blanks.,",
            "particles,e-eseo,1,,도서관____ 공부해요.,에|에서,에서,Four underscores.,",
            "particles,e-eseo,1,,도서관___ 공부해요.,에|에서|에게,에서,Three choices.,",
            "particles,e-eseo,1,,도서관___ 공부해요.,에서|에서,에서,Same choice twice.,",
            "particles,nope,1,,도서관___ 공부해요.,에|에서,에서,Unknown pair.,",
            "particles,e-eseo,easy,,도서관___ 공부해요.,에|에서,에서,Level not a number.,",
            "particles,e-eseo,1,,도서관___ 공부해요.,에|에서,에서,,No English.",
        ]
        r = self.post(HEADER + "\n".join(bad + GOOD[:1]) + "\n")
        self.assertEqual(r.json(), {"created": 1, "skipped": 0, "invalid": len(bad)})
        self.assertEqual(GrammarQuestion.objects.count(), 1)

    def test_skips_duplicates_in_file_and_already_saved(self):
        self.post(HEADER + GOOD[0] + "\n")
        r = self.post(HEADER + "\n".join([GOOD[0], GOOD[0].replace("I study", "i study"), GOOD[1], GOOD[1]]) + "\n")
        self.assertEqual(r.json(), {"created": 1, "skipped": 3, "invalid": 0})

    def test_missing_columns_and_no_file(self):
        self.assertEqual(self.post("topic,pair,sentence\nx,e-eseo,a___\n").status_code, 400)
        self.assertEqual(self.client.post("/api/grammar/questions/import/", {}, format="multipart").status_code, 400)

    def test_list_filters_by_pair_and_owner(self):
        self.post(HEADER + "\n".join(GOOD) + "\n")
        other = User.objects.create_user("b", password="x")
        GrammarQuestion.objects.create(owner=other, topic="t", pair="do", sentence="x___", choices="도|는", answer="도", english="other")
        self.assertEqual(len(self.client.get("/api/grammar/questions/").json()), 3)
        self.assertEqual([q["pair"] for q in self.client.get("/api/grammar/questions/?pair=do").json()], ["do"])

    def test_new_pairs_accepted_for_attempts(self):
        r = self.client.post("/api/grammar/attempts/", [{"pair": "e-eseo", "correct": True}, {"pair": "time-e", "correct": False}], format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(self.client.get("/api/grammar/stats/").json()["time-e"], {"total": 1, "correct": 0})
