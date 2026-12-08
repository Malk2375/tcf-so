from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.core.management import CommandError, call_command

from bank.audio import expected_hash
from bank.constants import AMBIENCE_CATEGORIES
from bank.content import item_fields, length_check, within_tolerance
from bank.management.commands.reset_demo import (
    DEMO_EMAIL,
    DEMO_PASSWORD,
    populate,
    remove_demo_files,
)
from bank.models import AmbienceClip, AudioAsset, ExamFormat, Item, Test

pytestmark = pytest.mark.django_db


def test_make_dev_test_rapide(formats, demo_db):
    call_command("make_dev_test", "--mode", "rapide")
    test = Test.objects.get()
    assert test.status == Test.Status.PUBLISHED
    assert test.published_at is not None
    assert test.format.mode == "rapide"
    assert test.test_items.count() == 24
    assert Item.objects.filter(status=Item.Status.PUBLISHED).count() == 24

    co_items = Item.objects.filter(section="CO")
    assert co_items.count() == 9
    for item in co_items:
        asset = item.audio
        assert asset.engine == "fake"
        assert asset.file.name.startswith("audio/")
        assert asset.file.name.endswith(".mp3")
        assert default_storage.exists(asset.file.name)
        assert default_storage.open(asset.file.name).read(3) in (b"ID3", b"\xff\xfb", b"\xff\xf3")
        assert asset.duration_ms > 0
        assert asset.script_hash == expected_hash(item)
    assert AudioAsset.objects.count() == 9


def test_dev_test_items_have_right_length(formats, demo_db):
    call_command("make_dev_test", "--mode", "moyen")
    for item in Item.objects.all():
        value, low, high, _ = length_check(item_fields(item))
        assert within_tolerance(value, low, high), (item.section, item.level, value)


def test_make_dev_test_twice_gives_two_tests(formats, demo_db):
    call_command("make_dev_test", "--mode", "rapide")
    call_command("make_dev_test", "--mode", "rapide")
    assert sorted(Test.objects.values_list("number", flat=True)) == [1, 2]


def test_make_dev_test_fills_a_mode_up_to_a_total(formats, demo_db):
    """Grille de la démonstration (8.1 bis) : relancer ne crée rien de plus."""
    call_command("make_dev_test", "--mode", "rapide")
    call_command("make_dev_test", "--mode", "rapide", "--total", "3")
    call_command("make_dev_test", "--mode", "rapide", "--total", "3")
    assert Test.objects.filter(status=Test.Status.PUBLISHED).count() == 3


def test_make_dev_test_refused_in_production(formats, demo_db, settings):
    settings.DEBUG = False
    with pytest.raises(CommandError, match="développement"):
        call_command("make_dev_test", "--mode", "rapide")
    assert Test.objects.count() == 0


def test_make_dev_test_requires_formats(db, demo_db):
    with pytest.raises(CommandError, match="seed_formats"):
        call_command("make_dev_test", "--mode", "rapide")


def test_make_dev_test_refused_outside_demo_database(formats, settings):
    """La base de test n'est pas la base de démonstration : refus, rien n'est créé."""
    settings.DEBUG = True
    with pytest.raises(CommandError, match="base de démonstration"):
        call_command("make_dev_test", "--mode", "rapide")
    assert Test.objects.count() == 0


def test_make_dev_test_refused_with_real_providers(formats, demo_db, settings):
    settings.TTS_PROVIDER = "google"
    with pytest.raises(CommandError, match="factices"):
        call_command("make_dev_test", "--mode", "rapide")
    assert Test.objects.count() == 0


def test_reset_demo_refused_outside_demo_database(db, settings):
    settings.DEBUG = True
    with pytest.raises(CommandError, match="base de démonstration"):
        call_command("reset_demo")


def test_reset_demo_removes_database_and_media(tmp_path):
    db_path = tmp_path / "demo.sqlite3"
    for suffix in ("", "-wal", "-shm"):
        Path(f"{db_path}{suffix}").write_text("x")
    media = tmp_path / "demo-media" / "audio"
    media.mkdir(parents=True)
    (media / "a.mp3").write_bytes(b"ID3")
    remove_demo_files(db_path, tmp_path / "demo-media")
    assert list(tmp_path.iterdir()) == []


def test_reset_demo_creates_formats_and_admin(db):
    assert populate(with_tests=False) == []
    assert ExamFormat.objects.count() == 3
    admin = get_user_model().objects.get(email=DEMO_EMAIL)
    assert admin.is_superuser and admin.is_staff
    assert admin.check_password(DEMO_PASSWORD)


def test_reset_demo_creates_tests_to_pass_and_a_draft(db, monkeypatch):
    from bank import audio

    monkeypatch.setattr(audio, "encode_mp3", lambda pcm: b"MP3" + pcm[:64])
    created = populate()
    assert len(created) == 8
    published = Test.objects.filter(status=Test.Status.PUBLISHED)
    assert sorted(t.format.mode for t in published) == [
        "moyen",
        "moyen",
        "rapide",
        "rapide",
        "rapide",
        "reel",
    ]
    # Un bruit de fond factice par catégorie (7.5.4).
    assert AmbienceClip.objects.filter(is_fake=True).count() == len(AMBIENCE_CATEGORIES)
    draft = Test.objects.get(status=Test.Status.DRAFT)
    assert draft.import_batch.uploaded_by.email == DEMO_EMAIL  # corrections possibles


def test_reset_demo_candidate_has_passed_the_quick_tests_and_gets_msl_advice(db, monkeypatch):
    from advice import services as advice_services
    from bank import audio
    from bank.management.commands.reset_demo import CANDIDATE_EMAIL
    from exam import services as exam_services
    from exam.models import Attempt

    monkeypatch.setattr(audio, "encode_mp3", lambda pcm: b"MP3" + pcm[:64])
    populate()
    candidate = get_user_model().objects.get(email=CANDIDATE_EMAIL)
    assert candidate.check_password(DEMO_PASSWORD) and not candidate.is_staff
    rapide = ExamFormat.objects.get(mode="rapide")
    assert exam_services.proposed_test(candidate, rapide) is None  # tous passés
    last = Attempt.objects.filter(user=candidate).order_by("-finished_at").first()
    advice = advice_services.advice_for(last)  # à l'ouverture des résultats
    assert advice.source == "fallback"
    assert "msl_family:pronoms" in [f["id"] for f in advice.findings]
