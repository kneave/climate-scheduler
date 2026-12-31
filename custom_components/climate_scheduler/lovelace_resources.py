"""Lovelace resource reconciliation for the bundled frontend card.

The card is registered as a Lovelace resource at
``/climate_scheduler/static/climate-scheduler-card.js?v=<version>``.

Older versions of the registration code kept only the *last* entry matching the
base URL, deleted that one and created a replacement. With N matching entries
the result was still N (one removed, one added), so duplicates were never
cleaned up and the count could never shrink. See issue #214.

Both the config-entry setup path and the ``reregister_card`` service now funnel
through :func:`async_reconcile_card_resource` so the behaviour cannot drift
between them.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Iterable, List, Optional, Sequence

_LOGGER = logging.getLogger(__name__)

CARD_RESOURCE_PATH = "/climate_scheduler/static/climate-scheduler-card.js"

# Earlier packaging layouts that must not coexist with the bundled card.
LEGACY_CARD_PATTERNS: Sequence[str] = (
    "/hacsfiles/climate-scheduler/",
    "/local/community/climate-scheduler/",
)


def resource_base_url(url: Any) -> str:
    """Return ``url`` without its ``?query`` so version bumps still match."""
    if not isinstance(url, str):
        return ""
    return url.split("?", 1)[0]


def is_card_url(url: Any) -> bool:
    """True when ``url`` points at the bundled card (any ``?v=``)."""
    return resource_base_url(url) == CARD_RESOURCE_PATH


def is_legacy_card_url(url: Any) -> bool:
    """True for pre-bundle packaging layouts that should be removed."""
    if not isinstance(url, str) or not url:
        return False
    # The bundled path is handled by is_card_url(); do not treat it as legacy.
    if is_card_url(url):
        return False
    return any(pattern in url for pattern in LEGACY_CARD_PATTERNS)


def partition_card_entries(
    items: Iterable[Dict[str, Any]],
) -> tuple[Optional[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Split ``items`` into (entry to keep, card duplicates, legacy entries).

    The kept entry is the first matching card resource, which keeps the
    survivor's position and metadata stable across reloads.
    """
    keep: Optional[Dict[str, Any]] = None
    duplicates: List[Dict[str, Any]] = []
    legacy: List[Dict[str, Any]] = []

    for entry in items:
        if not isinstance(entry, dict):
            continue
        url = entry.get("url")
        if is_card_url(url):
            if keep is None:
                keep = entry
            elif entry.get("id") != keep.get("id"):
                duplicates.append(entry)
            continue
        if is_legacy_card_url(url):
            legacy.append(entry)

    return keep, duplicates, legacy


async def async_reconcile_card_resource(
    resources: Any,
    url: str,
    resource_type: str = "module",
    remove_legacy: bool = True,
) -> Dict[str, Any]:
    """Make ``url`` the single registered instance of the bundled card.

    Keeps one existing entry (updating its URL so the ``?v=`` cache buster is
    current) and deletes every other entry pointing at the card. Duplicate
    counts above one are collapsed, so installs polluted by older versions are
    repaired on the next load.

    Returns a summary: ``{"created", "updated", "removed", "kept"}`` where
    ``removed`` lists the deleted URLs.
    """
    keep, duplicates, legacy = partition_card_entries(resources.async_items())

    removed: List[str] = []
    to_remove = list(duplicates)
    if remove_legacy:
        to_remove.extend(legacy)

    for entry in to_remove:
        entry_id = entry.get("id")
        if entry_id is None:
            continue
        try:
            await resources.async_delete_item(entry_id)
        except Exception as exc:  # noqa: BLE001 - never fail setup on cleanup
            _LOGGER.warning(
                "Failed to remove duplicate card resource %s: %s",
                entry.get("url"),
                exc,
            )
            continue
        removed.append(entry.get("url"))
        _LOGGER.info("Removed duplicate card resource: %s", entry.get("url"))

    created = False
    updated = False

    if keep is not None:
        if keep.get("url") != url:
            try:
                await resources.async_update_item(keep.get("id"), {"url": url})
                updated = True
                _LOGGER.debug("Updated card resource to %s", url)
            except Exception as exc:  # noqa: BLE001
                _LOGGER.warning(
                    "Failed to update card resource %s: %s", keep.get("url"), exc
                )
    elif hasattr(resources, "async_create_item"):
        await resources.async_create_item({"res_type": resource_type, "url": url})
        created = True
        _LOGGER.debug("Created card resource %s", url)

    if removed:
        _LOGGER.info(
            "Reconciled card resource %s: removed %d duplicate/legacy entr%s",
            url,
            len(removed),
            "y" if len(removed) == 1 else "ies",
        )

    return {
        "created": created,
        "updated": updated,
        "removed": removed,
        "kept": keep.get("url") if keep else None,
    }
