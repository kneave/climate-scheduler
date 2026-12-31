"""Lovelace card resource reconciliation (issue #214).

The bundled card must end up registered exactly once, no matter how many
duplicate entries an install has accumulated. The previous implementation kept
only the last base-URL match, deleted it and created a replacement, so N
entries in produced N entries out and the count could never shrink.

Uses unittest.IsolatedAsyncioTestCase to match the rest of this suite: CI
installs pytest only, so pytest-asyncio is not available.
"""
import importlib.util
import unittest
from pathlib import Path

_MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "climate_scheduler"
    / "lovelace_resources.py"
)
_spec = importlib.util.spec_from_file_location("lovelace_resources", _MODULE_PATH)
lovelace_resources = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lovelace_resources)

CARD = lovelace_resources.CARD_RESOURCE_PATH
URL = f"{CARD}?v=1.15.2"
reconcile = lovelace_resources.async_reconcile_card_resource


class FakeResources:
    """Minimal stand-in for Home Assistant's Lovelace resources helper."""

    def __init__(self, items):
        self.items = [dict(item) for item in items]
        self._next_id = max((i["id"] for i in self.items), default=0) + 1
        self.deleted = []
        self.created = []
        self.updated = []

    def async_items(self):
        return list(self.items)

    async def async_delete_item(self, entry_id):
        self.deleted.append(entry_id)
        self.items = [i for i in self.items if i["id"] != entry_id]

    async def async_create_item(self, item):
        new = dict(item)
        new["id"] = self._next_id
        self._next_id += 1
        self.items.append(new)
        self.created.append(new)
        return new

    async def async_update_item(self, entry_id, changes):
        self.updated.append((entry_id, changes))
        for item in self.items:
            if item["id"] == entry_id:
                item.update(changes)


def card_items(count, version="1.15.1"):
    return [
        {"id": i + 1, "res_type": "module", "url": f"{CARD}?v={version}"}
        for i in range(count)
    ]


class ReconcileTests(unittest.IsolatedAsyncioTestCase):
    async def test_collapses_duplicates_to_one(self):
        for count in (1, 2, 3, 4):
            with self.subTest(count=count):
                resources = FakeResources(card_items(count))

                result = await reconcile(resources, URL)

                self.assertEqual(
                    len(resources.items), 1, f"{count} entries should collapse to 1"
                )
                self.assertEqual(resources.items[0]["url"], URL)
                self.assertEqual(resources.items[0]["res_type"], "module")
                self.assertEqual(len(result["removed"]), count - 1)

    async def test_survivor_is_updated_in_place_not_recreated(self):
        """Deleting and re-creating is what allowed the count to creep upward."""
        resources = FakeResources(card_items(2))

        result = await reconcile(resources, URL)

        self.assertTrue(result["updated"])
        self.assertFalse(result["created"])
        self.assertEqual(resources.created, [])

    async def test_is_idempotent_across_repeated_runs(self):
        """Restart, upgrade and reload all re-run registration."""
        resources = FakeResources(card_items(4))

        for _ in range(5):
            await reconcile(resources, URL)

        self.assertEqual(len(resources.items), 1)
        self.assertEqual(resources.items[0]["url"], URL)

    async def test_updates_stale_version_and_keeps_first_entry(self):
        resources = FakeResources(card_items(2, version="1.14.12"))
        first_id = resources.items[0]["id"]

        await reconcile(resources, URL)

        self.assertEqual(len(resources.items), 1)
        self.assertEqual(
            resources.items[0]["id"], first_id, "the first entry should survive"
        )
        self.assertEqual(resources.items[0]["url"], URL)

    async def test_creates_when_none_present(self):
        resources = FakeResources(
            [{"id": 1, "res_type": "module", "url": "/local/other.js"}]
        )

        result = await reconcile(resources, URL)

        self.assertTrue(result["created"])
        self.assertEqual([i["url"] for i in resources.items], ["/local/other.js", URL])

    async def test_removes_legacy_packaging_layouts(self):
        resources = FakeResources(
            [
                {
                    "id": 1,
                    "res_type": "module",
                    "url": "/hacsfiles/climate-scheduler/climate-scheduler-card.js",
                },
                {
                    "id": 2,
                    "res_type": "module",
                    "url": "/local/community/climate-scheduler/climate-scheduler-card.js?v=1.14.0",
                },
                {"id": 3, "res_type": "module", "url": "/local/other-card.js"},
            ]
        )

        result = await reconcile(resources, URL)

        urls = [i["url"] for i in resources.items]
        self.assertIn("/local/other-card.js", urls)
        self.assertIn(URL, urls)
        self.assertFalse(any("hacsfiles" in u or "/local/community/" in u for u in urls))
        self.assertEqual(len(result["removed"]), 2)

    async def test_keeps_unrelated_resources_untouched(self):
        resources = FakeResources(
            [{"id": 1, "res_type": "module", "url": "/local/other-card.js?v=1"}]
        )

        await reconcile(resources, URL)

        self.assertEqual(
            sorted(i["url"] for i in resources.items),
            sorted(["/local/other-card.js?v=1", URL]),
        )
        self.assertEqual(resources.deleted, [])

    async def test_survives_a_failing_delete(self):
        """A single failed delete must not abort setup."""

        class FlakyResources(FakeResources):
            async def async_delete_item(self, entry_id):
                if entry_id == 2:
                    raise RuntimeError("boom")
                await super().async_delete_item(entry_id)

        resources = FlakyResources(card_items(3))

        with self.assertLogs("lovelace_resources", level="WARNING") as logs:
            await reconcile(resources, URL)

        # The failure is reported...
        self.assertTrue(any("boom" in line for line in logs.output))
        # ...but registration still ends up correct, and the other duplicate
        # was still removed rather than aborting the whole pass.
        self.assertEqual(resources.items[0]["url"], URL)
        self.assertIn(3, resources.deleted)


class PartitionTests(unittest.TestCase):
    def test_partition_identifies_first_as_survivor(self):
        items = card_items(3) + [
            {"id": 9, "res_type": "module", "url": "/hacsfiles/climate-scheduler/x.js"},
            {"id": 10, "res_type": "module", "url": "/local/unrelated.js"},
        ]

        keep, duplicates, legacy = lovelace_resources.partition_card_entries(items)

        self.assertEqual(keep["id"], 1)
        self.assertEqual([d["id"] for d in duplicates], [2, 3])
        self.assertEqual([entry["id"] for entry in legacy], [9])

    def test_is_card_url(self):
        for url, expected in [
            (f"{CARD}?v=1.15.1", True),
            (CARD, True),
            ("/climate_scheduler/static/other.js", False),
            ("/hacsfiles/climate-scheduler/climate-scheduler-card.js", False),
            (None, False),
        ]:
            with self.subTest(url=url):
                self.assertIs(lovelace_resources.is_card_url(url), expected)

    def test_is_legacy_card_url(self):
        for url, expected in [
            ("/hacsfiles/climate-scheduler/climate-scheduler-card.js", True),
            ("/local/community/climate-scheduler/climate-scheduler-card.js", True),
            (f"{CARD}?v=1.15.2", False),
            ("/local/unrelated-card.js", False),
            (None, False),
        ]:
            with self.subTest(url=url):
                self.assertIs(lovelace_resources.is_legacy_card_url(url), expected)
