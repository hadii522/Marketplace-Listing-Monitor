from types import SimpleNamespace
from unittest.mock import Mock, patch

from bs4 import BeautifulSoup
import pytest
from src.listing_tracker import ListingTracker
from src.scraper import VintedListing, VintedScraper, CollectionError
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


def test_unrecognized_html_is_not_reported_as_a_successful_empty_catalog():
    scraper = VintedScraper.__new__(VintedScraper)
    scraper.logger = Mock()
    scraper.config = SimpleNamespace(empty_state_selector=".empty-state")
    with pytest.raises(CollectionError):
        scraper._parse_listings_from_html(
            BeautifulSoup("<div>No listings</div>", "html.parser")
        )


def test_explicit_empty_catalog_does_not_stop_continuous_monitoring():
    scraper = VintedScraper.__new__(VintedScraper)
    scraper.logger = Mock()
    scraper.config = SimpleNamespace(empty_state_selector=".empty-state")
    assert (
        scraper._parse_listings_from_html(
            BeautifulSoup('<div class="empty-state">No results</div>', "html.parser")
        )
        == []
    )
    bot = VintedBot.__new__(VintedBot)
    bot.running = True
    bot.logger = Mock()
    bot.scraper = Mock()
    bot.notifier = Mock()
    bot.tracker = Mock()
    bot.scraper.scrape_listings.return_value = []
    bot.tracker.get_stats.return_value = {"total_seen": 0}
    cycles = []

    def wait():
        cycles.append(1)
        if len(cycles) == 7:
            bot.running = False

    bot._wait_for_next_cycle = wait
    with patch("src.bot.time.sleep"):
        bot._main_loop()
    assert bot.scraper.scrape_listings.call_count == 7
    bot.notifier.send_error_message.assert_not_called()


def test_positive_parser_uses_configured_host_and_rejects_external_links():
    scraper = VintedScraper.__new__(VintedScraper)
    scraper.logger = Mock()
    scraper.config = SimpleNamespace(vinted_url="https://www.vinted.fr/catalog")
    html = '<div data-testid="item" data-item-id="42"><a href="/items/42"><h3>Book</h3></a><span class="price">€ 12</span></div>'
    items = scraper._parse_listings_from_html(BeautifulSoup(html, "html.parser"))
    assert len(items) == 1 and items[0].url == "https://www.vinted.fr/items/42"
    assert items[0].title == "Book" and items[0].price == "€ 12"
    assert items[0].location == ""
    external = BeautifulSoup(
        html.replace("/items/42", "https://outside.example/items/42"), "html.parser"
    )
    with pytest.raises(CollectionError):
        scraper._parse_listings_from_html(external)


def test_http_collection_accepts_a_small_but_explicit_empty_response():
    scraper = VintedScraper.__new__(VintedScraper)
    scraper.logger = Mock()
    scraper.config = SimpleNamespace(
        vinted_url="https://www.vinted.fr/catalog",
        max_retries=1,
        timeout_seconds=1,
        empty_state_selector=".empty-state",
    )
    response = Mock()
    response.content = b'<div class="empty-state">No results</div>'
    scraper.session = Mock()
    scraper.session.get.return_value = response
    assert scraper._scrape_with_requests() == []


def test_http_failure_is_distinct_from_a_successful_empty_result():
    import requests

    scraper = VintedScraper.__new__(VintedScraper)
    scraper.logger = Mock()
    scraper.config = SimpleNamespace(
        vinted_url="https://www.vinted.fr/catalog", max_retries=1, timeout_seconds=1
    )
    scraper.session = Mock()
    scraper.session.get.side_effect = requests.ConnectionError("Offline test")
    with pytest.raises(CollectionError):
        scraper._scrape_with_requests()
