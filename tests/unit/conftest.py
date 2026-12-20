import copy
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace


REPO_ROOT = Path(__file__).resolve().parents[2]


def load_service_module(service_dir_name: str, module_alias: str):
    """Load services/<service_dir_name>/app.py under a unique module alias."""
    service_dir = REPO_ROOT / "services" / service_dir_name
    service_dir_str = str(service_dir)
    if service_dir_str not in sys.path:
        sys.path.insert(0, service_dir_str)

    spec = importlib.util.spec_from_file_location(
        module_alias, service_dir / "app.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


class FakeCollection:
    """Lightweight in-memory MongoDB collection for deterministic unit tests."""

    def __init__(self, fail_on_access: bool = False):
        self.docs = []
        self.fail_on_access = fail_on_access

    def _check_fail(self):
        if self.fail_on_access:
            raise RuntimeError("Simulated MongoDB outage")

    @staticmethod
    def _matches(doc, query):
        for key, value in (query or {}).items():
            if doc.get(key) != value:
                return False
        return True

    @staticmethod
    def _project(doc, projection):
        copied = copy.deepcopy(doc)
        if projection and projection.get("_id") == 0:
            copied.pop("_id", None)
        return copied

    def find(self, query=None, projection=None):
        self._check_fail()
        return [
            self._project(doc, projection)
            for doc in self.docs
            if self._matches(doc, query)
        ]

    def find_one(self, query=None, projection=None):
        self._check_fail()
        for doc in self.docs:
            if self._matches(doc, query):
                return self._project(doc, projection)
        return None

    def insert_one(self, document):
        self._check_fail()
        stored = copy.deepcopy(document)
        stored["_id"] = f"fake-id-{len(self.docs) + 1}"
        self.docs.append(stored)
        return SimpleNamespace(inserted_id=stored["_id"])

    def update_one(self, query, update):
        self._check_fail()
        for doc in self.docs:
            if self._matches(doc, query):
                if "$set" in update:
                    doc.update(copy.deepcopy(update["$set"]))
                return SimpleNamespace(matched_count=1, modified_count=1)
        return SimpleNamespace(matched_count=0, modified_count=0)

    def delete_one(self, query):
        self._check_fail()
        for idx, doc in enumerate(self.docs):
            if self._matches(doc, query):
                self.docs.pop(idx)
                return SimpleNamespace(deleted_count=1)
        return SimpleNamespace(deleted_count=0)


class FakeDatabase:
    def __init__(self, fail_on_access: bool = False):
        self.fail_on_access = fail_on_access
        self._collections = {}

    def __getitem__(self, name):
        if name not in self._collections:
            self._collections[name] = FakeCollection(
                fail_on_access=self.fail_on_access
            )
        return self._collections[name]


class FakeAdmin:
    def __init__(self, fail_ping: bool = False):
        self.fail_ping = fail_ping

    def command(self, name):
        if self.fail_ping:
            raise RuntimeError("Simulated MongoDB ping failure")
        return {"ok": 1}


class FakeMongoClient:
    def __init__(self, fail: bool = False):
        self.admin = FakeAdmin(fail_ping=fail)
        self.db = FakeDatabase(fail_on_access=fail)

    def __getitem__(self, _name):
        return self.db


SAMPLE_FOODS = [
    {
        "name": "Chicken Breast",
        "calories": 165.0,
        "protein": 31.0,
        "carbs": 0.0,
        "fat": 3.6,
        "price": 2.5,
    },
    {
        "name": "Brown Rice",
        "calories": 215.0,
        "protein": 5.0,
        "carbs": 45.0,
        "fat": 1.8,
        "price": 1.0,
    },
    {
        "name": "Oats",
        "calories": 300.0,
        "protein": 10.0,
        "carbs": 54.0,
        "fat": 5.0,
        "price": 0.8,
    },
    {
        "name": "Eggs",
        "calories": 155.0,
        "protein": 13.0,
        "carbs": 1.1,
        "fat": 11.0,
        "price": 1.2,
    },
    {
        "name": "Peanut Butter",
        "calories": 190.0,
        "protein": 8.0,
        "carbs": 6.0,
        "fat": 16.0,
        "price": 1.5,
    },
]
