from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from mcp_server.services.parser_service import ParserService
from trendradar.storage.base import NewsData, NewsItem, RSSData, RSSItem
from trendradar.storage.manager import StorageManager
from trendradar.storage.postgres_connection import postgres_connection


def test_rss_distinct_guids_without_urls(postgres_schema):
    store = StorageManager().get_backend()
    first = RSSItem("First", "wire", guid="one")
    second = RSSItem("Second", "wire", guid="two")
    day = "2026-12-01"
    store.save_rss_data(RSSData(day, "14:00", {"wire": [first]}))
    batch = RSSData(day, "14:05", {"wire": [first, second]})
    store.save_rss_data(batch)
    assert store.detect_new_rss_items(batch) == {"wire": [second]}
    assert {i.guid: i.count for i in store.get_rss_data(day).items["wire"]} == {"one": 2, "two": 1}


def test_collector_reports_mcp_and_ai_share_storage(postgres_schema, tmp_path):
    manager = StorageManager(data_dir=tmp_path)
    store = manager.get_backend()
    day = "2026-12-02"
    first = NewsItem("First", "world", rank=1, url="https://example.org/1")
    second = NewsItem("Second", "world", rank=2, url="https://example.org/2")
    data = NewsData(
        day, "09-00", {"world": [first, second]}, {"world": "World"}, ["offline"]
    )
    assert manager.save_news_data(data)
    assert manager.save_news_data(data)
    assert len(store.get_crawl_times(day)) == 1
    assert Path(manager.save_txt_snapshot(data)).is_file()
    assert Path(manager.save_html_report("<html>Report</html>", "test.html")).is_file()
    first.title = "Updated"
    first.rank = 2
    assert manager.save_news_data(
        NewsData(day, "10-00", {"world": [first]}, {"world": "World"})
    )
    assert store.get_latest_crawl_data(day).get_total_count() == 1
    daily = store.get_today_all_data(day)
    by_title = {i.title: i for i in daily.items["world"]}
    assert by_title["Updated"].count == 2
    assert by_title["Second"].rank_timeline[-1]["rank"] is None
    assert "offline" in daily.failed_ids
    parsed = ParserService().read_all_titles_for_date(
        datetime.fromisoformat(day), ["world"]
    )
    assert parsed[0]["world"]["Updated"]["ranks"] == [1, 2]

    raw = "Tue, 01 Dec 2026 23:30:00 -0500"
    rss = RSSData(
        day,
        "12:30",
        {
            "feed": [
                RSSItem(
                    "Report",
                    "feed",
                    url="https://example.org/r",
                    guid="x",
                    published_at=raw,
                )
            ]
        },
        {"feed": "Feed"},
    )
    assert manager.save_rss_data(rss)
    with postgres_connection() as db:
        value, original = db.execute(
            "SELECT published_at,published_at_raw FROM rss_items"
        ).fetchone()
        assert original == raw
        assert (
            value.astimezone(ZoneInfo("Asia/Shanghai")).strftime("%F %R")
            == "2026-12-02 12:30"
        )
        assert db.execute("SELECT count(*) FROM title_changes").fetchone() == (1,)
    assert store.save_ai_filter_tags([{"tag": "world"}], 1, "hash", day) == 1
    tag = store.get_active_ai_filter_tags(day)[0]["id"]
    for kind, item in [
        ("hotlist", store.get_all_news_ids(day)[0]),
        ("rss", store.get_all_rss_ids(day)[0]),
    ]:
        assert (
            store.save_ai_filter_results(
                [{"news_item_id": item["id"], "source_type": kind, "tag_id": tag}], day
            )
            == 1
        )
        assert (
            store.save_analyzed_news(
                [item["id"]], kind, "ai_interests.txt", "hash", {item["id"]}, day
            )
            == 1
        )
        assert store.get_analyzed_news_ids(kind, day) == {item["id"]}
    assert len(store.get_active_ai_filter_results(day)) == 2
    assert store.deprecate_all_ai_filter_tags(day) == 1
    assert store.get_active_ai_filter_results(day) == []
    store.record_period_execution(day, "am", "push")
    assert store.has_period_executed(day, "am", "push")
    assert not list(tmp_path.rglob("*.db"))


def test_same_minute_runs_and_failed_batch_are_atomic(postgres_schema):
    import pytest
    from psycopg.errors import NotNullViolation

    store = StorageManager().get_backend()
    day = "2026-11-29"

    def batch(title, source):
        return NewsData(day, "12-00", {source: [NewsItem(title, source, rank=1)]})

    first = batch("One", "a")
    second = batch("Two", "b")
    store.save_news_data(first)
    store.save_news_data(second)
    store.save_news_data(first)
    assert len(store.crawl_instants(day)) == 2
    assert list(store.get_latest_crawl_data(day).items) == ["b"]
    with pytest.raises(NotNullViolation):
        store.save_news_data(batch(None, "broken"))
    assert len(store.crawl_instants(day)) == 2
    with postgres_connection() as conn:
        assert conn.execute(
            "SELECT count(*) FROM platforms WHERE id='broken'"
        ).fetchone() == (0,)
