"""Daily collection and report storage in PostgreSQL."""

import hashlib
import json
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from trendradar.utils.publication_time import parse_publication_time
from trendradar.utils.time import DEFAULT_TIMEZONE, format_date_folder
from trendradar.utils.url import normalize_url

from .base import (
    NewsData,
    NewsItem,
    RSSData,
    RSSItem,
    SearchData,
    SearchItem,
    StorageBackend,
)
from .postgres_ai import FilterStorage
from .postgres_connection import postgres_connection
from .report_files import ReportFiles

# Only these internal identifiers are interpolated into SQL.
KINDS = {
    "news": (
        "platforms",
        "platform_id",
        "crawl_records",
        "crawl_source_status",
        NewsItem,
        NewsData,
    ),
    "rss": (
        "rss_feeds",
        "feed_id",
        "rss_crawl_records",
        "rss_crawl_status",
        RSSItem,
        RSSData,
    ),
    "search": (
        "search_topics",
        "topic_id",
        "search_crawl_records",
        "search_crawl_status",
        SearchItem,
        SearchData,
    ),
}


class PostgresStorageBackend(FilterStorage, ReportFiles, StorageBackend):
    backend_name = "postgres"

    def __init__(
        self,
        data_dir="output",
        enable_txt=True,
        enable_html=True,
        timezone=DEFAULT_TIMEZONE,
    ):
        self.data_dir = Path(data_dir)
        self.enable_txt = enable_txt
        self.enable_html = enable_html
        self.timezone = timezone

    @property
    def supports_txt(self):
        return self.enable_txt

    def _format_date_folder(self, date=None):
        return format_date_folder(date, self.timezone)

    def _stamp(self, data):
        return datetime.fromisoformat(
            data.date + "T" + data.crawl_time.replace("-", ":")
        ).replace(tzinfo=ZoneInfo(self.timezone))

    def _clock(self, instant):
        return instant.astimezone(ZoneInfo(self.timezone)).strftime("%H-%M")

    def _save(self, kind, data):
        sources, key, runs, statuses, _, _ = KINDS[kind]
        stamp = self._stamp(data)
        with postgres_connection() as db:
            db.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))", (kind + data.date,)
            )
            # Legacy callers supply minute precision. Distinct payloads in the
            # same minute are separate runs; replaying a payload is idempotent.
            payload = json.dumps(
                asdict(data), sort_keys=True, ensure_ascii=False, separators=(",", ":")
            )
            run_key = hashlib.sha256(payload.encode("utf8")).hexdigest()
            previous = db.execute(
                f"SELECT max(crawled_at) FROM {runs} WHERE data_date=%s AND crawled_at >= %s AND crawled_at < %s",
                (data.date, stamp, stamp + timedelta(minutes=1)),
            ).fetchone()[0]
            if previous is not None:
                stamp = previous + timedelta(microseconds=1)
            run = db.execute(
                f"""INSERT INTO {runs}(data_date, run_key, crawled_at, total_items)
                VALUES (%s,%s,%s,%s) ON CONFLICT(run_key) DO NOTHING RETURNING id""",
                (data.date, run_key, stamp, data.get_total_count()),
            ).fetchone()
            if run is None:
                return True
            for sid in sorted(
                set(data.items) | set(data.failed_ids) | set(data.id_to_name)
            ):
                db.execute(
                    f"""INSERT INTO {sources}(id,name) VALUES (%s,%s)
                    ON CONFLICT(id) DO UPDATE SET name=excluded.name, updated_at=now()""",
                    (sid, data.id_to_name.get(sid, sid)),
                )
                if kind == "search":
                    db.execute(
                        "UPDATE search_topics SET query_text=%s,provider=%s WHERE id=%s",
                        (
                            data.id_to_query.get(sid, ""),
                            data.id_to_provider.get(sid, "deepseek"),
                            sid,
                        ),
                    )
                status = "failed" if sid in data.failed_ids else "success"
                db.execute(
                    f"INSERT INTO {statuses}(crawl_record_id,{key},status) VALUES (%s,%s,%s)",
                    (run[0], sid, status),
                )
                seen = []
                for item in data.items.get(sid, []):
                    if kind == "news":
                        seen.append(self._save_news(db, data.date, stamp, sid, item))
                    else:
                        self._save_article(db, kind, data.date, stamp, sid, item)
                if kind == "news" and status == "success":
                    db.execute(
                        """INSERT INTO rank_history(news_item_id,rank,crawled_at)
                        SELECT n.id,NULL,%s FROM news_items n WHERE n.data_date=%s AND n.platform_id=%s
                        AND NOT (n.id=ANY(%s::bigint[])) AND (SELECT rank FROM rank_history
                        WHERE news_item_id=n.id ORDER BY crawled_at DESC,id DESC LIMIT 1) IS NOT NULL""",
                        (stamp, data.date, sid, seen),
                    )
                if kind != "news":
                    daily = {
                        "rss": "rss_feed_daily_status",
                        "search": "search_topic_daily_status",
                    }[kind]
                    db.execute(
                        f"""INSERT INTO {daily}(data_date,{key},last_fetched_at,last_fetch_status,item_count)
                        SELECT %s,%s,%s,%s,count(*) FROM {kind}_items WHERE data_date=%s AND {key}=%s
                        ON CONFLICT(data_date,{key}) DO UPDATE SET last_fetched_at=excluded.last_fetched_at,
                        last_fetch_status=excluded.last_fetch_status,item_count=excluded.item_count""",
                        (data.date, sid, stamp, status, data.date, sid),
                    )
        return True

    def _save_news(self, db, day, stamp, sid, item):
        url = normalize_url(item.url, sid) if item.url else ""
        old = (
            url
            and db.execute(
                "SELECT id,title FROM news_items WHERE data_date=%s AND platform_id=%s AND url=%s",
                (day, sid, url),
            ).fetchone()
        )
        if old:
            item_id, title = old
            if title != item.title:
                db.execute(
                    "INSERT INTO title_changes(news_item_id,old_title,new_title,changed_at) VALUES (%s,%s,%s,%s)",
                    (item_id, title, item.title, stamp),
                )
            db.execute(
                """UPDATE news_items SET title=%s,rank=%s,mobile_url=%s,last_crawled_at=%s,
                crawl_count=crawl_count+1,updated_at=now() WHERE id=%s""",
                (item.title, item.rank, item.mobile_url, stamp, item_id),
            )
        else:
            item_id = db.execute(
                """INSERT INTO news_items(data_date,platform_id,title,rank,url,mobile_url,
                first_crawled_at,last_crawled_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                (day, sid, item.title, item.rank, url, item.mobile_url, stamp, stamp),
            ).fetchone()[0]
        db.execute(
            "INSERT INTO rank_history(news_item_id,rank,crawled_at) VALUES (%s,%s,%s)",
            (item_id, item.rank, stamp),
        )
        return item_id

    def _save_article(self, db, kind, day, stamp, sid, item):
        key = KINDS[kind][1]
        if kind == "rss":
            tz = db.execute(
                "SELECT default_timezone FROM rss_feeds WHERE id=%s", (sid,)
            ).fetchone()[0]
            fields = ["title", "url", "guid", "author", "summary"]
            existing = db.execute(
                """SELECT id FROM rss_items WHERE data_date=%s AND feed_id=%s
                AND ((guid=%s AND guid<>'') OR (url=%s AND url<>'')) ORDER BY (guid=%s) DESC""",
                (day, sid, item.guid, item.url, item.guid),
            ).fetchall()
            if len(existing) > 1:
                raise ValueError("RSS GUID and URL refer to different items")
        else:
            tz = None
            fields = [
                "title",
                "url",
                "query",
                "provider",
                "snippet",
                "summary",
                "content",
                "site_name",
                "site_icon",
                "score",
                "raw_score",
                "authority",
            ]
            existing = db.execute(
                "SELECT id FROM search_items WHERE data_date=%s AND topic_id=%s AND url=%s",
                (day, sid, item.url),
            ).fetchall()
        pub = parse_publication_time(
            getattr(item, "published_at_raw", None) or item.published_at,
            item.published_timezone or tz,
        )
        values = [getattr(item, field) for field in fields]
        fields += [
            "published_at",
            "published_at_raw",
            "published_timezone",
            "published_time_status",
            "last_crawled_at",
        ]
        values += [
            pub.instant,
            pub.raw,
            pub.timezone_name or item.published_timezone or None,
            pub.status,
            stamp,
        ]
        if existing:
            setters = [f"{field}=%s" for field in fields]
            if kind == "rss":
                for field in ("guid", "url"):
                    setters[fields.index(field)] = (
                        f"{field}=COALESCE(NULLIF(%s,''),{field})"
                    )
            db.execute(
                f"UPDATE {kind}_items SET {','.join(setters)},crawl_count=crawl_count+1,updated_at=now() WHERE id=%s",
                (*values, existing[0][0]),
            )
        else:
            fields += [key, "data_date", "first_crawled_at"]
            db.execute(
                f"INSERT INTO {kind}_items({','.join(fields)}) VALUES ({','.join(['%s'] * len(fields))})",
                (*values, sid, day, stamp),
            )

    def save_news_data(self, data):
        return self._save("news", data)

    def save_rss_data(self, data):
        return self._save("rss", data)

    def save_search_data(self, data):
        return self._save("search", data)

    def _read(self, kind, date, latest=False):
        sources, key, runs, statuses, item_cls, data_cls = KINDS[kind]
        day = self._format_date_folder(date)
        with postgres_connection() as db:
            db.row_factory = dict_row
            run = db.execute(
                f"SELECT id,crawled_at FROM {runs} WHERE data_date=%s ORDER BY crawled_at DESC LIMIT 1",
                (day,),
            ).fetchone()
            if not run:
                return None
            condition = " AND i.last_crawled_at=%s" if latest else ""
            ordering = {
                "news": "i.rank",
                "rss": "i.published_at DESC NULLS LAST",
                "search": "i.score DESC,i.published_at DESC NULLS LAST",
            }[kind]
            rows = db.execute(
                f"""SELECT i.*,s.name FROM {kind}_items i JOIN {sources} s ON i.{key}=s.id
                WHERE i.data_date=%s {condition} ORDER BY {ordering},i.id""",
                (day, run["crawled_at"]) if latest else (day,),
            ).fetchall()
            history = defaultdict(list)
            if kind == "news":
                for h in db.execute(
                    """SELECT h.* FROM rank_history h JOIN news_items i ON i.id=h.news_item_id
                        WHERE i.data_date=%s ORDER BY h.crawled_at,h.id""",
                    (day,),
                ):
                    history[h["news_item_id"]].append(
                        {
                            "time": self._clock(h["crawled_at"]).replace("-", ":"),
                            "rank": h["rank"],
                        }
                    )
            failed = db.execute(
                f"""SELECT DISTINCT s.{key} FROM {statuses} s JOIN {runs} r ON r.id=s.crawl_record_id
                WHERE r.data_date=%s AND s.status='failed'"""
                + (" AND r.id=%s" if latest else ""),
                (day, run["id"]) if latest else (day,),
            ).fetchall()
            result = data_cls(
                date=day,
                crawl_time=self._clock(run["crawled_at"]),
                items={},
                id_to_name={},
                failed_ids=[x[key] for x in failed],
            )
            for row in rows:
                sid = row[key]
                result.id_to_name[sid] = row["name"]
                fields = {
                    k: v for k, v in row.items() if k in item_cls.__dataclass_fields__
                }
                fields.update(
                    first_time=self._clock(row["first_crawled_at"]),
                    last_time=self._clock(row["last_crawled_at"]),
                    crawl_time=self._clock(row["last_crawled_at"]),
                    count=row["crawl_count"],
                )
                if kind == "news":
                    timeline = history[row["id"]]
                    fields.update(
                        source_id=sid,
                        source_name=row["name"],
                        ranks=list(
                            dict.fromkeys(h["rank"] for h in timeline if h["rank"])
                        ),
                        rank_timeline=timeline,
                    )
                else:
                    fields["published_at"] = (
                        row["published_at"].isoformat()
                        if row["published_at"]
                        else row["published_at_raw"] or ""
                    )
                    fields["feed_name" if kind == "rss" else "topic_name"] = row["name"]
                result.items.setdefault(sid, []).append(item_cls(**fields))
            if kind == "search":
                for row in db.execute(
                    "SELECT id,query_text,provider FROM search_topics WHERE id=ANY(%s)",
                    (list(result.items),),
                ):
                    result.id_to_query[row["id"]] = row["query_text"]
                    result.id_to_provider[row["id"]] = row["provider"]
            return result

    def get_today_all_data(self, date=None):
        return self._read("news", date)

    def get_latest_crawl_data(self, date=None):
        return self._read("news", date, True)

    def get_rss_data(self, date=None):
        return self._read("rss", date)

    def get_latest_rss_data(self, date=None):
        return self._read("rss", date, True)

    def get_search_data(self, date=None):
        return self._read("search", date)

    def get_latest_search_data(self, date=None):
        return self._read("search", date, True)

    def crawl_instants(self, date=None, kind="news"):
        with postgres_connection() as db:
            return [
                r[0]
                for r in db.execute(
                    f"SELECT crawled_at FROM {KINDS[kind][2]} WHERE data_date=%s ORDER BY crawled_at",
                    (self._format_date_folder(date),),
                )
            ]

    def available_dates(self, kind):
        with postgres_connection() as db:
            return [
                r[0].isoformat()
                for r in db.execute(
                    f"SELECT DISTINCT data_date FROM {KINDS[kind][2]} ORDER BY data_date"
                )
            ]

    def get_crawl_times(self, date=None):
        return [self._clock(t) for t in self.crawl_instants(date)]

    def is_first_crawl_today(self, date=None):
        return len(self.crawl_instants(date)) <= 1

    def _new(self, kind, data, days=0):
        key = KINDS[kind][1]
        field = "title" if kind == "news" else "url"
        stamp = self._stamp(data)
        with postgres_connection() as db:
            seen = set(
                db.execute(
                    f"""SELECT {key},{field} FROM {kind}_items WHERE data_date BETWEEN %s AND %s
                AND first_crawled_at < %s""",
                    (stamp.date() - timedelta(days=days), stamp.date(), stamp),
                ).fetchall()
            )
        result = {}
        for sid, items in data.items.items():
            fresh = [i for i in items if (sid, getattr(i, field)) not in seen]
            if fresh:
                result[sid] = {i.title: i for i in fresh} if kind == "news" else fresh
        return result

    def detect_new_titles(self, current_data):
        if self.is_first_crawl_today(current_data.date):
            return {}
        return self._new("news", current_data)

    def detect_new_rss_items(self, current_data):
        with postgres_connection() as db:
            rows = db.execute(
                "SELECT feed_id,guid,url FROM rss_items WHERE data_date=%s AND first_crawled_at<%s",
                (current_data.date, self._stamp(current_data)),
            ).fetchall()
        guids = {(feed, guid) for feed, guid, _ in rows if guid}
        urls = {(feed, url) for feed, _, url in rows if url}
        result = {}
        for feed, items in current_data.items.items():
            fresh = [item for item in items if (feed, item.guid) not in guids and (feed, item.url) not in urls]
            if fresh:
                result[feed] = fresh
        return result

    def detect_new_search_items(self, current_data, dedup_days=7):
        return self._new("search", current_data, dedup_days)

    def has_period_executed(self, date_str, period_key, action):
        with postgres_connection() as db:
            return bool(
                db.execute(
                    "SELECT 1 FROM period_executions WHERE execution_date=%s AND period_key=%s AND action=%s",
                    (date_str, period_key, action),
                ).fetchone()
            )

    def record_period_execution(self, date_str, period_key, action):
        with postgres_connection() as db:
            db.execute(
                "INSERT INTO period_executions(execution_date,period_key,action) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                (date_str, period_key, action),
            )
        return True

    def get_search_query_cache(self, prompt_hash, date=None):
        with postgres_connection() as db:
            db.row_factory = dict_row
            return db.execute(
                "SELECT original_text,rewritten_queries AS queries,ori_question FROM search_query_cache WHERE data_date=%s AND prompt_hash=%s",
                (self._format_date_folder(date), prompt_hash),
            ).fetchone()

    def save_search_query_cache(
        self, prompt_hash, original_text, rewritten_queries, ori_question="", date=None
    ):
        with postgres_connection() as db:
            db.execute(
                """INSERT INTO search_query_cache(data_date,prompt_hash,original_text,rewritten_queries,ori_question)
                VALUES (%s,%s,%s,%s,%s) ON CONFLICT(data_date,prompt_hash) DO UPDATE SET original_text=excluded.original_text,
                rewritten_queries=excluded.rewritten_queries,ori_question=excluded.ori_question""",
                (
                    self._format_date_folder(date),
                    prompt_hash,
                    original_text,
                    Jsonb(rewritten_queries),
                    ori_question,
                ),
            )
        return True

    def cleanup(self):
        """Each operation closes its own connection."""

    def cleanup_old_data(self, retention_days):
        if retention_days <= 0:
            return 0
        cutoff = datetime.now(ZoneInfo(self.timezone)).date() - timedelta(
            days=retention_days
        )
        deleted = 0
        with postgres_connection() as db:
            for child, key, parent in [
                ("rank_history", "news_item_id", "news_items"),
                ("title_changes", "news_item_id", "news_items"),
                ("ai_filter_results", "tag_id", "ai_filter_tags"),
                ("ai_filter_results", "news_item_id", "news_items"),
                ("ai_filter_results", "rss_item_id", "rss_items"),
                ("ai_filter_analyzed_news", "news_item_id", "news_items"),
                ("ai_filter_analyzed_news", "rss_item_id", "rss_items"),
                *((v[3], "crawl_record_id", v[2]) for v in KINDS.values()),
            ]:
                db.execute(
                    f"DELETE FROM {child} c USING {parent} p WHERE c.{key}=p.id AND p.data_date<%s",
                    (cutoff,),
                )
            for table in (
                "news_items",
                "rss_items",
                "search_items",
                "ai_filter_tags",
                "rss_push_records",
                "rss_feed_daily_status",
                "search_topic_daily_status",
                "search_query_cache",
                *(v[2] for v in KINDS.values()),
            ):
                deleted += db.execute(
                    f"DELETE FROM {table} WHERE data_date<%s", (cutoff,)
                ).rowcount
            deleted += db.execute(
                "DELETE FROM period_executions WHERE execution_date<%s", (cutoff,)
            ).rowcount
        return deleted + self.prune_report_files(cutoff)
