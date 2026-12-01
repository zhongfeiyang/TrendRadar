"""AI filters scoped to the collection day and interests file."""

from psycopg.rows import dict_row

from .postgres_connection import postgres_connection

SOURCES = {
    "hotlist": ("news_items", "news_item_id", "platform_id", "platforms"),
    "rss": ("rss_items", "rss_item_id", "feed_id", "rss_feeds"),
}


class FilterStorage:
    def _rows(self, query, args):
        with postgres_connection() as db:
            db.row_factory = dict_row
            return db.execute(query, args).fetchall()

    def get_active_ai_filter_tags(self, date=None, interests_file="ai_interests.txt"):
        return self._rows(
            """SELECT id,tag,description,version,prompt_hash,priority FROM ai_filter_tags
            WHERE data_date=%s AND interests_file=%s AND status='active' ORDER BY priority,id""",
            (self._format_date_folder(date), interests_file),
        )

    def get_latest_prompt_hash(self, date=None, interests_file="ai_interests.txt"):
        tags = self.get_active_ai_filter_tags(date, interests_file)
        return max(tags, key=lambda t: t["id"])["prompt_hash"] if tags else None

    def get_latest_ai_filter_tag_version(self, date=None):
        return self._rows(
            "SELECT coalesce(max(version),0) AS v FROM ai_filter_tags WHERE data_date=%s",
            (self._format_date_folder(date),),
        )[0]["v"]

    def save_ai_filter_tags(
        self, tags, version, prompt_hash, date=None, interests_file="ai_interests.txt"
    ):
        with postgres_connection() as db:
            for i, t in enumerate(tags, 1):
                db.execute(
                    """INSERT INTO ai_filter_tags(data_date,tag,description,priority,version,prompt_hash,interests_file)
                    VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                    (
                        self._format_date_folder(date),
                        t["tag"],
                        t.get("description", ""),
                        t.get("priority", i),
                        version,
                        prompt_hash,
                        interests_file,
                    ),
                )
        return len(tags)

    def deprecate_specific_ai_filter_tags(self, tag_ids, date=None):
        with postgres_connection() as db:
            ids = [
                r[0]
                for r in db.execute(
                    """UPDATE ai_filter_tags SET status='deprecated',deprecated_at=now()
                WHERE id=ANY(%s) AND data_date=%s AND status='active' RETURNING id""",
                    (tag_ids, self._format_date_folder(date)),
                )
            ]
            db.execute(
                "UPDATE ai_filter_results SET status='deprecated',deprecated_at=now() WHERE tag_id=ANY(%s)",
                (ids,),
            )
            return len(ids)

    def deprecate_all_ai_filter_tags(
        self, date=None, interests_file="ai_interests.txt"
    ):
        return self.deprecate_specific_ai_filter_tags(
            [r["id"] for r in self.get_active_ai_filter_tags(date, interests_file)],
            date,
        )

    def update_ai_filter_tags_hash(self, interests_file, new_hash, date=None):
        with postgres_connection() as db:
            return db.execute(
                "UPDATE ai_filter_tags SET prompt_hash=%s WHERE data_date=%s AND interests_file=%s AND status='active'",
                (new_hash, self._format_date_folder(date), interests_file),
            ).rowcount

    def _update_tags(self, field, updates, date, interests_file):
        with postgres_connection() as db:
            return sum(
                db.execute(
                    f"UPDATE ai_filter_tags SET {field}=%s WHERE tag=%s AND data_date=%s AND interests_file=%s AND status='active'",
                    (
                        t[field],
                        t["tag"],
                        self._format_date_folder(date),
                        interests_file,
                    ),
                ).rowcount
                for t in updates
                if t.get("tag") and field in t
            )

    def update_ai_filter_tag_descriptions(
        self, tag_updates, date=None, interests_file="ai_interests.txt"
    ):
        return self._update_tags("description", tag_updates, date, interests_file)

    def update_ai_filter_tag_priorities(
        self, tag_priorities, date=None, interests_file="ai_interests.txt"
    ):
        return self._update_tags("priority", tag_priorities, date, interests_file)

    def _all_ids(self, source_type, date):
        table, _, key, sources = SOURCES[source_type]
        published = (
            ", coalesce(i.published_at::text,i.published_at_raw,'') AS published_at"
            if source_type == "rss"
            else ""
        )
        return self._rows(
            f"""SELECT i.id,i.title,i.{key} AS source_id,s.name AS source_name {published} FROM {table} i
            JOIN {sources} s ON s.id=i.{key} WHERE data_date=%s ORDER BY i.id""",
            (self._format_date_folder(date),),
        )

    def get_all_news_ids(self, date=None):
        return self._all_ids("hotlist", date)

    def get_all_rss_ids(self, date=None):
        return self._all_ids("rss", date)

    def save_ai_filter_results(self, results, date=None):
        day = self._format_date_folder(date)
        count = 0
        with postgres_connection() as db:
            for r in results:
                table, col, _, _ = SOURCES[r.get("source_type", "hotlist")]
                count += db.execute(
                    f"""INSERT INTO ai_filter_results({col},tag_id,relevance_score)
                    SELECT i.id,t.id,%s FROM {table} i JOIN ai_filter_tags t ON t.data_date=i.data_date
                    WHERE i.id=%s AND t.id=%s AND t.data_date=%s ON CONFLICT DO NOTHING""",
                    (r.get("relevance_score", 0), r["news_item_id"], r["tag_id"], day),
                ).rowcount
        return count

    def get_active_ai_filter_results(
        self, date=None, interests_file="ai_interests.txt"
    ):
        result = []
        for kind, (table, col, key, sources) in SOURCES.items():
            extra = (
                "i.rank,i.mobile_url"
                if kind == "hotlist"
                else "0 AS rank,'' AS mobile_url"
            )
            rows = self._rows(
                f"""SELECT i.id AS news_item_id,t.id AS tag_id,r.relevance_score,t.tag,
                t.description AS tag_description,t.priority AS tag_priority,i.title,i.{key} AS source_id,s.name AS source_name,
                i.url,{extra},i.first_crawled_at,i.last_crawled_at,i.crawl_count AS count
                FROM ai_filter_results r JOIN ai_filter_tags t ON t.id=r.tag_id JOIN {table} i ON i.id=r.{col}
                JOIN {sources} s ON s.id=i.{key} WHERE t.data_date=%s AND t.interests_file=%s AND t.status='active'
                AND r.status='active' ORDER BY t.priority,t.id,r.relevance_score DESC""",
                (self._format_date_folder(date), interests_file),
            )
            history = {}
            if kind == "hotlist" and rows:
                for h in self._rows(
                    "SELECT news_item_id,rank,crawled_at FROM rank_history WHERE news_item_id=ANY(%s) ORDER BY crawled_at,id",
                    ([r["news_item_id"] for r in rows],),
                ):
                    history.setdefault(h["news_item_id"], []).append(
                        {
                            "rank": h["rank"],
                            "time": self._clock(h["crawled_at"]).replace("-", ":"),
                        }
                    )
            for r in rows:
                timeline = history.get(r["news_item_id"], [])
                r.update(
                    source_type=kind,
                    rank_timeline=timeline,
                    ranks=list(dict.fromkeys(h["rank"] for h in timeline if h["rank"])),
                    first_time=self._clock(r.pop("first_crawled_at")),
                    last_time=self._clock(r.pop("last_crawled_at")),
                )
            result.extend(rows)
        return result

    def save_analyzed_news(
        self, news_ids, source_type, interests_file, prompt_hash, matched_ids, date=None
    ):
        table, col, _, _ = SOURCES[source_type]
        with postgres_connection() as db:
            return db.execute(
                f"""INSERT INTO ai_filter_analyzed_news({col},interests_file,prompt_hash,matched)
                SELECT id,%s,%s,id=ANY(%s::bigint[]) FROM {table} WHERE data_date=%s AND id=ANY(%s::bigint[])
                ON CONFLICT ({col}, interests_file) WHERE {col} IS NOT NULL DO UPDATE SET prompt_hash=excluded.prompt_hash,
                matched=excluded.matched,created_at=now()""",
                (
                    interests_file,
                    prompt_hash,
                    list(matched_ids),
                    self._format_date_folder(date),
                    list(news_ids),
                ),
            ).rowcount

    def get_analyzed_news_ids(
        self, source_type="hotlist", date=None, interests_file="ai_interests.txt"
    ):
        table, col, _, _ = SOURCES[source_type]
        return {
            r["id"]
            for r in self._rows(
                f"""SELECT i.id FROM ai_filter_analyzed_news a JOIN {table} i ON i.id=a.{col}
            WHERE data_date=%s AND interests_file=%s""",
                (self._format_date_folder(date), interests_file),
            )
        }

    def _clear(self, date, interests_file, unmatched_only):
        with postgres_connection() as db:
            return sum(
                db.execute(
                    f"""DELETE FROM ai_filter_analyzed_news a USING {table} i WHERE a.{col}=i.id
                AND i.data_date=%s AND a.interests_file=%s AND (NOT %s OR NOT a.matched)""",
                    (self._format_date_folder(date), interests_file, unmatched_only),
                ).rowcount
                for table, col, _, _ in SOURCES.values()
            )

    def clear_analyzed_news(self, date=None, interests_file="ai_interests.txt"):
        return self._clear(date, interests_file, False)

    def clear_unmatched_analyzed_news(
        self, date=None, interests_file="ai_interests.txt"
    ):
        return self._clear(date, interests_file, True)
