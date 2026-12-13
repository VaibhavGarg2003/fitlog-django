"""
Copying a shared plan is idempotent and capped (launch audit C17).

A double tap or a retried request used to create a second copy; now the
copy remembers its source link (workout_templates.source_share_slug, unique
per user) and a repeat returns the existing copy.
"""

import uuid

import pytest
from django.utils import timezone

from apps.sharing import views
from apps.sharing.models import WorkoutTemplate
from apps.sharing.tests.test_share_links import (  # noqa: F401 (fixtures)
    FRIEND_ID,
    friend_client,
    make_link,
    template,
)


@pytest.mark.django_db
def test_copying_twice_keeps_one_copy(friend_client, template):  # noqa: F811
    link = make_link()

    first = friend_client.post(f"/api/share-links/{link.slug}/copy")
    again = friend_client.post(f"/api/share-links/{link.slug}/copy")

    assert first.status_code == 201
    assert first.json()["alreadyCopied"] is False
    assert again.status_code == 200
    assert again.json()["alreadyCopied"] is True
    assert again.json()["templateId"] == first.json()["templateId"]
    assert WorkoutTemplate.objects.filter(user_id=FRIEND_ID).count() == 1


@pytest.mark.django_db
def test_two_different_links_are_two_copies(friend_client, template):  # noqa: F811
    friend_client.post(f"/api/share-links/{make_link().slug}/copy")
    friend_client.post(f"/api/share-links/{make_link().slug}/copy")
    assert WorkoutTemplate.objects.filter(user_id=FRIEND_ID).count() == 2


@pytest.mark.django_db
def test_copy_respects_the_template_cap(friend_client, template, monkeypatch):  # noqa: F811
    monkeypatch.setattr(views, "MAX_TEMPLATES_PER_USER", 1)
    now = timezone.now()
    WorkoutTemplate.objects.create(
        id=str(uuid.uuid4()),
        user_id=FRIEND_ID,
        name="Mine",
        exercises=[],
        created_at=now,
        updated_at=now,
    )
    res = friend_client.post(f"/api/share-links/{make_link().slug}/copy")
    assert res.status_code == 429
    assert WorkoutTemplate.objects.filter(user_id=FRIEND_ID).count() == 1


@pytest.mark.django_db
def test_database_refuses_a_second_copy_of_the_same_link(template):  # noqa: F811
    from django.db import IntegrityError, transaction

    now = timezone.now()
    fields = dict(
        user_id=FRIEND_ID, name="x", exercises=[], created_at=now, updated_at=now
    )
    WorkoutTemplate.objects.create(
        id=str(uuid.uuid4()), source_share_slug="abc12345678", **fields
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        WorkoutTemplate.objects.create(
            id=str(uuid.uuid4()), source_share_slug="abc12345678", **fields
        )
