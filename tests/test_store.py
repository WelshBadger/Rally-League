"""save_event against a tiny in-memory stand-in for Supabase."""
from datetime import date
from types import SimpleNamespace

import pytest

from scraper.base import EntryResult, EventResult, PersonRef
from scraper.store import Store


class Query:
    def __init__(self, db, name):
        self.db, self.name, self.rows, self.tests, self.op = db, name, db.data.setdefault(name, []), [], ("select",)

    def select(self, *_, **__): return self
    def limit(self, _): return self
    def eq(self, k, v): self.tests.append(lambda r: r.get(k) == v); return self
    def in_(self, k, v): self.tests.append(lambda r: r.get(k) in v); return self
    def gte(self, k, v): self.tests.append(lambda r: r[k] >= v); return self
    def lte(self, k, v): self.tests.append(lambda r: r[k] <= v); return self
    def is_(self, k, _): self.tests.append(lambda r: r.get(k) is None); return self
    def insert(self, v): self.op = ("insert", v); return self
    def upsert(self, v): self.op = ("upsert", v); return self
    def update(self, v): self.op = ("update", v); return self
    def delete(self): self.op = ("delete",); return self

    def execute(self):
        if self.name == self.db.fail_on and self.op[0] == "insert":
            raise RuntimeError("connection lost")
        hit = [r for r in self.rows if all(t(r) for t in self.tests)]
        if self.op[0] == "insert":
            self.rows += self.op[1] if isinstance(self.op[1], list) else [self.op[1]]
        elif self.op[0] == "upsert":
            v = self.op[1]
            self.rows[:] = [r for r in self.rows if (r["source_id"], r["source_ref"]) != (v["source_id"], v["source_ref"])] + [v]
        elif self.op[0] == "update":
            [r.update(self.op[1]) for r in hit]
        elif self.op[0] == "delete":
            gone = {r["id"] for r in hit}
            self.rows[:] = [r for r in self.rows if r["id"] not in gone]
            for t in ("entries", "event_source_refs"):   # cascade
                self.db.data[t] = [r for r in self.db.data.get(t, []) if r["event_id"] not in gone]
        return SimpleNamespace(data=[dict(r) for r in hit])


class FakeDB:
    fail_on = None

    def __init__(self): self.data = {"sources": [{"id": 1, "slug": "tynecomp"}, {"id": 2, "slug": "djames"}]}
    def table(self, name): return Query(self, name)


def person(n, nat=None): return PersonRef(n, "n:" + n, nat)


def event(ref="1", n=8, nat=None):
    return EventResult(ref, "u", "Rally", date(2024, 3, 9), "GB", entries=[
        EntryResult(person(f"d{i}"), person(f"c{i}", nat), overall_pos=i + 1) for i in range(n)])


def test_saves_everything_and_marks_done():
    db = FakeDB(); s = Store(db)
    _, created = s.save_event("djames", event())
    assert created and len(db.data["entries"]) == len(db.data["results"]) == 8
    assert len(db.data["people"]) == 16 and s.already_scraped("djames", "1")


def test_same_rally_on_second_site_is_linked_not_repeated():
    db = FakeDB(); s = Store(db)
    a, _ = s.save_event("tynecomp", event())
    b, created = s.save_event("djames", event("99"))
    assert a == b and not created and len(db.data["events"]) == 1 and len(db.data["people"]) == 16


def test_interrupted_save_is_not_done_and_is_redone_cleanly():
    db = FakeDB(); s = Store(db)
    db.fail_on = "results"
    with pytest.raises(RuntimeError):
        s.save_event("djames", event())
    assert not s.already_scraped("djames", "1")
    db.fail_on = None
    _, created = s.save_event("djames", event())
    assert created and len(db.data["events"]) == 1 and len(db.data["entries"]) == 8


def test_repeated_crew_is_stored_once():
    db = FakeDB(); ev = event(); ev.entries.append(ev.entries[0])
    Store(db).save_event("djames", ev)
    assert len(db.data["entries"]) == 8 and db.data["results"][0]["field_size"] == 8


def test_flag_fills_blank_nationality_only():
    db = FakeDB(); s = Store(db)
    s.person_ids("djames", [person("a"), person("b", "GB")])
    s.person_ids("djames", [person("a", "IE"), person("b", "IE")])
    assert {p["full_name"]: p["nationality"] for p in db.data["people"]} == {"a": "IE", "b": "GB"}
