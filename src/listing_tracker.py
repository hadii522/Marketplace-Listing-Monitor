"""Persist successful deliveries; failed sends remain eligible for a later cycle."""

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path


class ListingTracker:
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.seen_listings_file = Path(config.seen_listings_file)
        self.seen_listings = {}
        if self.seen_listings_file.exists():
            # Corrupt state is an operational error, not permission to resend everything.
            self.seen_listings = json.loads(
                self.seen_listings_file.read_text(encoding="utf-8")
            )["listings"]

    def detect_new_listings(self, current_listings):
        unique = {}
        for listing in current_listings:
            if listing.listing_id not in self.seen_listings:
                unique.setdefault(listing.listing_id, listing)
        return list(unique.values())

    def mark_delivered(self, listing):
        record = {**listing.to_dict(), "first_seen": datetime.now().isoformat()}
        updated = {**self.seen_listings, listing.listing_id: record}
        limit = max(1, int(self.config.max_seen_listings))
        updated = dict(
            sorted(updated.items(), key=lambda x: x[1]["first_seen"])[-limit:]
        )
        self._save(updated)
        self.seen_listings = updated

    def _save(self, records):
        self.seen_listings_file.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.seen_listings_file.with_suffix(".tmp")
        temporary.write_text(
            json.dumps({"listings": records}, indent=2), encoding="utf-8"
        )
        temporary.replace(self.seen_listings_file)

    def get_stats(self):
        times = [r["first_seen"] for r in self.seen_listings.values()]
        return {
            "total_seen": len(times),
            "oldest_listing": min(times, default=None),
            "newest_listing": max(times, default=None),
            "file_path": str(self.seen_listings_file),
        }

    def reset_seen_listings(self):
        self._save({})
        self.seen_listings = {}

    def remove_old_listings(self, days_old=30):
        cutoff = (datetime.now() - timedelta(days=days_old)).isoformat()
        updated = {
            key: value
            for key, value in self.seen_listings.items()
            if value["first_seen"] > cutoff
        }
        removed = len(self.seen_listings) - len(updated)
        self._save(updated)
        self.seen_listings = updated
        return removed
