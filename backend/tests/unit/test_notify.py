"""Règles de `notify` sans HTTP ni base : pas de doublon, pas de `None`, l'auteur exclu, aucun commit."""

import uuid

from app.modules.notifications.service import notify


class FakeSession:
    def __init__(self):
        self.added = []
        self.commits = 0

    def add_all(self, objs):
        self.added.extend(objs)

    def commit(self):
        self.commits += 1


class FakeUser:
    def __init__(self):
        self.id = uuid.uuid4()


def test_notify_dedupes_skips_none_and_actor_and_never_commits():
    session = FakeSession()
    actor, a, b = FakeUser(), uuid.uuid4(), uuid.uuid4()
    created = notify(session, [a, a, None, b, actor.id], "x.happened", "Titre", "Message", "thing", uuid.uuid4(),
                     actor=actor)
    assert {n.recipient_id for n in created} == {a, b}
    assert len(session.added) == 2
    assert session.commits == 0  # le service appelant valide la transaction


def test_notify_with_no_recipient_creates_nothing():
    session = FakeSession()
    assert notify(session, [None], "x", "t", "m") == []
