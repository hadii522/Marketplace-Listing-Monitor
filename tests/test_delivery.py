from types import SimpleNamespace
from unittest.mock import Mock, patch

from bs4 import BeautifulSoup
import pytest
from src.listing_tracker import ListingTracker
from src.scraper import VintedListing, VintedScraper
from src.telegram_notifier import TelegramNotifier
from src.bot import VintedBot


def listing():
    return VintedListing(
        "42", "Test item <unused>", "10 EUR", "https://example.org/items/42"
    )


def tracker(tmp_path):
    return ListingTracker(
        SimpleNamespace(
            seen_listings_file=str(tmp_path / "state.json"), max_seen_listings=100
        )
    )


def test_delivery_persists_only_after_success(tmp_path):
    t = tracker(tmp_path)
    item = listing()
    assert len(t.detect_new_listings([item, item])) == 1
    assert len(tracker(tmp_path).detect_new_listings([item])) == 1
    t.mark_delivered(item)
    assert tracker(tmp_path).detect_new_listings([item]) == []


def test_corrupt_state_is_not_silently_reset(tmp_path):
    (tmp_path / "state.json").write_text("invalid")
    with pytest.raises(ValueError):
        tracker(tmp_path)


def test_failed_notification_retries_after_restart(tmp_path):
    bot = VintedBot.__new__(VintedBot)
    bot.tracker = tracker(tmp_path)
    bot.logger = Mock()
    bot.scraper = Mock()
    bot.scraper.scrape_listings.return_value = [listing()]
    bot.notifier = Mock()
    bot.notifier.send_listing_notification.return_value = False
    assert bot.run_once() is False
    assert len(tracker(tmp_path).detect_new_listings([listing()])) == 1
    bot.notifier.send_listing_notification.return_value = True
    assert bot.run_once() is True
    assert tracker(tmp_path).detect_new_listings([listing()]) == []


def test_notifier_construction_does_not_contact_service():
    with patch("src.telegram_notifier.requests.get") as get:
        TelegramNotifier(SimpleNamespace(telegram_bot_token="unit-test-placeholder"))
        get.assert_not_called()


def test_plain_text_notification_and_redacted_errors(caplog):
    n = TelegramNotifier(
        SimpleNamespace(
            telegram_bot_token="unit-test-placeholder", telegram_chat_id="local-test"
        )
    )
    with patch(
        "src.telegram_notifier.requests.post", side_effect=RuntimeError(n.base_url)
    ):
        assert not n._send_message("item <text>")
    assert "unit-test-placeholder" not in caplog.text
    response = Mock(status_code=200)
    response.json.return_value = {"ok": True}
    with patch("src.telegram_notifier.requests.post", return_value=response) as post:
        assert n._send_message("item <text>")
        assert "parse_mode" not in post.call_args.kwargs["json"]


def test_empty_page_parser_returns_empty_instead_of_name_error():
    scraper = VintedScraper.__new__(VintedScraper)
    scraper.logger = Mock()
    assert (
        scraper._parse_listings_from_html(
            BeautifulSoup("<div>No listings</div>", "html.parser")
        )
        == []
    )
