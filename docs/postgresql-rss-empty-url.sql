-- 空链接不能标识文章。保留真实 URL 的唯一性，允许同一源使用 GUID 区分无链接的电报。
BEGIN;
CREATE UNIQUE INDEX rss_items_nonempty_url_uq ON radar.rss_items(data_date, feed_id, url) WHERE url <> '';
DROP INDEX radar.rss_items_daily_url_uq;
ALTER INDEX radar.rss_items_nonempty_url_uq RENAME TO rss_items_daily_url_uq;
COMMIT;
