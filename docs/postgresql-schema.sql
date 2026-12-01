-- PostgreSQL 空库初始化设计；业务日期默认按 Asia/Shanghai 由应用计算。
-- 在目标数据库中执行；不负责导入 SQLite 数据。
BEGIN;
CREATE SCHEMA IF NOT EXISTS radar;
SET LOCAL search_path TO radar, pg_catalog;

CREATE TABLE platforms (
    id text PRIMARY KEY, -- 平台稳定 ID
    name text NOT NULL, -- 平台名称
    is_active boolean NOT NULL DEFAULT true, -- 是否启用
    updated_at timestamptz NOT NULL DEFAULT now() -- 最近更新时间
);
COMMENT ON TABLE platforms IS '热榜平台';

CREATE TABLE rss_feeds (
    id text PRIMARY KEY, -- 订阅源稳定 ID
    name text NOT NULL, -- 订阅源名称
    feed_url text NOT NULL DEFAULT '', -- 订阅地址
    is_active boolean NOT NULL DEFAULT true, -- 是否启用
    default_timezone text, -- 可信的 IANA 来源时区
    created_at timestamptz NOT NULL DEFAULT now(), -- 创建时间
    updated_at timestamptz NOT NULL DEFAULT now() -- 最近更新时间
);
COMMENT ON TABLE rss_feeds IS 'RSS 订阅源';

CREATE TABLE search_topics (
    id text PRIMARY KEY, -- 搜索主题稳定 ID
    name text NOT NULL, -- 主题名称
    query_text text NOT NULL DEFAULT '', -- 原始查询说明
    provider text NOT NULL DEFAULT 'deepseek', -- 搜索服务商
    is_active boolean NOT NULL DEFAULT true, -- 是否启用
    created_at timestamptz NOT NULL DEFAULT now(), -- 创建时间
    updated_at timestamptz NOT NULL DEFAULT now() -- 最近更新时间
);
COMMENT ON TABLE search_topics IS '联网搜索主题';

CREATE TABLE news_items (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, -- 条目 ID
    data_date date NOT NULL, -- 采集业务日期
    platform_id text NOT NULL REFERENCES platforms(id), -- 所属平台
    title text NOT NULL, -- 当前标题
    rank integer NOT NULL, -- 当前排名
    url text NOT NULL DEFAULT '', -- 原文链接
    mobile_url text NOT NULL DEFAULT '', -- 移动端链接
    first_crawled_at timestamptz NOT NULL, -- 首次采集时间
    last_crawled_at timestamptz NOT NULL, -- 最近采集时间
    crawl_count integer NOT NULL DEFAULT 1 CHECK (crawl_count >= 0), -- 采集次数
    created_at timestamptz NOT NULL DEFAULT now(), -- 创建时间
    updated_at timestamptz NOT NULL DEFAULT now() -- 最近更新时间
);
COMMENT ON TABLE news_items IS '每日热榜条目';
CREATE UNIQUE INDEX news_items_daily_url_uq ON news_items(data_date, platform_id, url) WHERE url <> '';
CREATE INDEX news_items_date_platform_idx ON news_items(data_date, platform_id);
CREATE INDEX news_items_date_last_crawl_idx ON news_items(data_date, last_crawled_at DESC);

CREATE TABLE title_changes (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, -- 变更 ID
    news_item_id bigint NOT NULL REFERENCES news_items(id), -- 热榜条目
    old_title text NOT NULL, -- 原标题
    new_title text NOT NULL, -- 新标题
    changed_at timestamptz NOT NULL DEFAULT now() -- 变更时间
);
COMMENT ON TABLE title_changes IS '热榜标题变化历史';
CREATE INDEX title_changes_item_idx ON title_changes(news_item_id, changed_at);

CREATE TABLE rank_history (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, -- 历史记录 ID
    news_item_id bigint NOT NULL REFERENCES news_items(id), -- 热榜条目
    rank integer, -- 排名；NULL 表示脱榜
    crawled_at timestamptz NOT NULL, -- 抓取时间
    created_at timestamptz NOT NULL DEFAULT now() -- 创建时间
);
COMMENT ON TABLE rank_history IS '热榜排名和脱榜历史';
CREATE INDEX rank_history_item_time_idx ON rank_history(news_item_id, crawled_at);

CREATE TABLE rss_items (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, -- 条目 ID
    data_date date NOT NULL, -- 采集业务日期
    feed_id text NOT NULL REFERENCES rss_feeds(id), -- 所属订阅源
    title text NOT NULL, -- 标题
    url text NOT NULL DEFAULT '', -- 原文链接
    guid text NOT NULL DEFAULT '', -- 来源 GUID
    published_at timestamptz, -- 确定的发布时间点
    published_timezone text, -- 来源 IANA 时区，未知时为空
    published_at_raw text, -- 来源原始发布时间
    published_time_status text NOT NULL DEFAULT 'unknown' CHECK (published_time_status IN ('exact','assumed','unknown')), -- 解析状态
    summary text, -- 摘要
    author text, -- 作者
    first_crawled_at timestamptz NOT NULL, -- 首次采集时间
    last_crawled_at timestamptz NOT NULL, -- 最近采集时间
    crawl_count integer NOT NULL DEFAULT 1 CHECK (crawl_count >= 0), -- 采集次数
    created_at timestamptz NOT NULL DEFAULT now(), -- 创建时间
    updated_at timestamptz NOT NULL DEFAULT now(), -- 最近更新时间
    CHECK ((published_time_status = 'unknown') = (published_at IS NULL))
);
COMMENT ON TABLE rss_items IS '每日 RSS 条目；发布时间按时区转换展示';
CREATE UNIQUE INDEX rss_items_daily_url_uq ON rss_items(data_date, feed_id, url) WHERE url <> '';
CREATE UNIQUE INDEX rss_items_daily_guid_uq ON rss_items(data_date, feed_id, guid) WHERE guid <> '';
CREATE INDEX rss_items_date_feed_idx ON rss_items(data_date, feed_id);
CREATE INDEX rss_items_published_idx ON rss_items(published_at DESC);

CREATE TABLE search_items (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, -- 结果 ID
    data_date date NOT NULL, -- 采集业务日期
    topic_id text NOT NULL REFERENCES search_topics(id), -- 搜索主题
    title text NOT NULL, -- 标题
    url text NOT NULL DEFAULT '', -- 原文链接
    query text NOT NULL DEFAULT '', -- 命中的搜索词
    provider text NOT NULL DEFAULT 'deepseek', -- 搜索服务商
    snippet text NOT NULL DEFAULT '', -- 短摘要
    summary text NOT NULL DEFAULT '', -- 长摘要
    content text NOT NULL DEFAULT '', -- 可选正文
    site_name text NOT NULL DEFAULT '', -- 站点名称
    site_icon text NOT NULL DEFAULT '', -- 站点图标
    published_at timestamptz, -- 确定的发布时间点
    published_timezone text, -- 来源 IANA 时区
    published_at_raw text, -- 来源原始发布时间
    published_time_status text NOT NULL DEFAULT 'unknown' CHECK (published_time_status IN ('exact','assumed','unknown')), -- 解析状态
    score real NOT NULL DEFAULT 0, -- 归一化分数
    raw_score real NOT NULL DEFAULT 0, -- 原始分数
    authority integer NOT NULL DEFAULT -1, -- 来源权威度
    first_crawled_at timestamptz NOT NULL, -- 首次采集时间
    last_crawled_at timestamptz NOT NULL, -- 最近采集时间
    crawl_count integer NOT NULL DEFAULT 1 CHECK (crawl_count >= 0), -- 采集次数
    created_at timestamptz NOT NULL DEFAULT now(), -- 创建时间
    updated_at timestamptz NOT NULL DEFAULT now(), -- 最近更新时间
    CHECK ((published_time_status = 'unknown') = (published_at IS NULL)),
    UNIQUE (data_date, topic_id, url)
);
COMMENT ON TABLE search_items IS '每日联网搜索结果';
CREATE INDEX search_items_date_topic_idx ON search_items(data_date, topic_id);
CREATE INDEX search_items_history_dedup_idx ON search_items(topic_id, url, data_date);
CREATE INDEX search_items_published_idx ON search_items(published_at DESC);

CREATE TABLE rss_feed_daily_status (
    data_date date NOT NULL, -- 业务日期
    feed_id text NOT NULL REFERENCES rss_feeds(id), -- 订阅源
    last_fetched_at timestamptz, -- 最近抓取时间
    last_fetch_status text CHECK (last_fetch_status IN ('success','failed')), -- 最近状态
    item_count integer NOT NULL DEFAULT 0 CHECK (item_count >= 0), -- 当日条目数
    PRIMARY KEY (data_date, feed_id)
);
COMMENT ON TABLE rss_feed_daily_status IS '订阅源每日状态';
CREATE TABLE search_topic_daily_status (
    data_date date NOT NULL, -- 业务日期
    topic_id text NOT NULL REFERENCES search_topics(id), -- 搜索主题
    last_fetched_at timestamptz, -- 最近抓取时间
    last_fetch_status text CHECK (last_fetch_status IN ('success','failed')), -- 最近状态
    item_count integer NOT NULL DEFAULT 0 CHECK (item_count >= 0), -- 当日结果数
    PRIMARY KEY (data_date, topic_id)
);
COMMENT ON TABLE search_topic_daily_status IS '搜索主题每日状态';
CREATE TABLE rss_push_records (
    data_date date PRIMARY KEY, -- 业务日期
    pushed boolean NOT NULL DEFAULT false, -- 是否推送
    pushed_at timestamptz, -- 推送时间
    ai_analyzed boolean NOT NULL DEFAULT false, -- 是否分析
    ai_analyzed_at timestamptz, -- AI 分析时间
    ai_analysis_mode text, -- 分析模式
    created_at timestamptz NOT NULL DEFAULT now() -- 创建时间
);
COMMENT ON TABLE rss_push_records IS 'RSS 每日推送及分析记录';
CREATE TABLE search_query_cache (
    data_date date NOT NULL, -- 业务日期
    prompt_hash text NOT NULL, -- 原提示词哈希
    original_text text NOT NULL, -- 原始提示词
    rewritten_queries jsonb NOT NULL CHECK (jsonb_typeof(rewritten_queries) = 'array'), -- 改写查询数组
    ori_question text NOT NULL DEFAULT '', -- 原始意图
    created_at timestamptz NOT NULL DEFAULT now(), -- 创建时间
    PRIMARY KEY (data_date, prompt_hash)
);
COMMENT ON TABLE search_query_cache IS '每日搜索提示词改写缓存';

CREATE TABLE crawl_records (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, -- 抓取记录 ID
    data_date date NOT NULL, -- 业务日期
    run_key text NOT NULL UNIQUE, -- 稳定运行标识
    crawled_at timestamptz NOT NULL, -- 抓取时间
    total_items integer NOT NULL DEFAULT 0 CHECK (total_items >= 0), -- 总条目数
    created_at timestamptz NOT NULL DEFAULT now() -- 创建时间
);
COMMENT ON TABLE crawl_records IS '热榜抓取记录';
CREATE INDEX crawl_records_date_time_idx ON crawl_records(data_date, crawled_at DESC);
CREATE TABLE crawl_source_status (
    crawl_record_id bigint NOT NULL REFERENCES crawl_records(id), -- 抓取记录
    platform_id text NOT NULL REFERENCES platforms(id), -- 平台
    status text NOT NULL CHECK (status IN ('success','failed')), -- 抓取状态
    error_message text, -- 错误信息
    PRIMARY KEY (crawl_record_id, platform_id)
);
COMMENT ON TABLE crawl_source_status IS '热榜平台抓取状态';
CREATE TABLE rss_crawl_records (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, -- 抓取记录 ID
    data_date date NOT NULL, -- 业务日期
    run_key text NOT NULL UNIQUE, -- 稳定运行标识
    crawled_at timestamptz NOT NULL, -- 抓取时间
    total_items integer NOT NULL DEFAULT 0 CHECK (total_items >= 0), -- 总条目数
    created_at timestamptz NOT NULL DEFAULT now() -- 创建时间
);
COMMENT ON TABLE rss_crawl_records IS 'RSS 抓取记录';
CREATE INDEX rss_crawl_records_date_time_idx ON rss_crawl_records(data_date, crawled_at DESC);
CREATE TABLE rss_crawl_status (
    crawl_record_id bigint NOT NULL REFERENCES rss_crawl_records(id), -- 抓取记录
    feed_id text NOT NULL REFERENCES rss_feeds(id), -- 订阅源
    status text NOT NULL CHECK (status IN ('success','failed')), -- 抓取状态
    error_message text, -- 错误信息
    PRIMARY KEY (crawl_record_id, feed_id)
);
COMMENT ON TABLE rss_crawl_status IS 'RSS 来源抓取状态';
CREATE TABLE search_crawl_records (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, -- 抓取记录 ID
    data_date date NOT NULL, -- 业务日期
    run_key text NOT NULL UNIQUE, -- 稳定运行标识
    crawled_at timestamptz NOT NULL, -- 抓取时间
    total_items integer NOT NULL DEFAULT 0 CHECK (total_items >= 0), -- 总结果数
    created_at timestamptz NOT NULL DEFAULT now() -- 创建时间
);
COMMENT ON TABLE search_crawl_records IS '联网搜索抓取记录';
CREATE INDEX search_crawl_records_date_time_idx ON search_crawl_records(data_date, crawled_at DESC);
CREATE TABLE search_crawl_status (
    crawl_record_id bigint NOT NULL REFERENCES search_crawl_records(id), -- 抓取记录
    topic_id text NOT NULL REFERENCES search_topics(id), -- 搜索主题
    status text NOT NULL CHECK (status IN ('success','failed')), -- 抓取状态
    error_message text, -- 错误信息
    PRIMARY KEY (crawl_record_id, topic_id)
);
COMMENT ON TABLE search_crawl_status IS '搜索主题抓取状态';
CREATE TABLE period_executions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, -- 执行记录 ID
    execution_date date NOT NULL, -- 业务日期
    period_key text NOT NULL, -- 时间段稳定标识
    action text NOT NULL, -- 执行动作
    executed_at timestamptz NOT NULL DEFAULT now(), -- 执行时间
    UNIQUE (execution_date, period_key, action)
);
COMMENT ON TABLE period_executions IS '时间段动作执行记录';

CREATE TABLE ai_filter_tags (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, -- 标签 ID
    data_date date NOT NULL, -- 业务日期
    tag text NOT NULL, -- 标签名称
    description text NOT NULL DEFAULT '', -- 标签描述
    priority integer NOT NULL DEFAULT 9999, -- 优先级
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','deprecated')), -- 标签状态
    deprecated_at timestamptz, -- 废弃时间
    version integer NOT NULL, -- 标签版本
    prompt_hash text NOT NULL, -- 提示词哈希
    interests_file text NOT NULL DEFAULT 'ai_interests.txt', -- 兴趣文件
    created_at timestamptz NOT NULL DEFAULT now() -- 创建时间
);
COMMENT ON TABLE ai_filter_tags IS '每日 AI 兴趣标签';
CREATE INDEX ai_filter_tags_lookup_idx ON ai_filter_tags(data_date, interests_file, status, priority);
CREATE TABLE ai_filter_results (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, -- 筛选结果 ID
    news_item_id bigint REFERENCES news_items(id), -- 热榜条目
    rss_item_id bigint REFERENCES rss_items(id), -- RSS 条目
    tag_id bigint NOT NULL REFERENCES ai_filter_tags(id), -- 标签
    relevance_score real NOT NULL DEFAULT 0, -- 相关度
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','deprecated')), -- 结果状态
    deprecated_at timestamptz, -- 废弃时间
    created_at timestamptz NOT NULL DEFAULT now(), -- 创建时间
    CHECK (num_nonnulls(news_item_id, rss_item_id) = 1)
);
COMMENT ON TABLE ai_filter_results IS 'AI 标签筛选结果';
CREATE UNIQUE INDEX ai_results_news_tag_uq ON ai_filter_results(news_item_id, tag_id) WHERE news_item_id IS NOT NULL;
CREATE UNIQUE INDEX ai_results_rss_tag_uq ON ai_filter_results(rss_item_id, tag_id) WHERE rss_item_id IS NOT NULL;
CREATE INDEX ai_results_tag_idx ON ai_filter_results(tag_id, status);
CREATE TABLE ai_filter_analyzed_news (
    news_item_id bigint REFERENCES news_items(id), -- 热榜条目
    rss_item_id bigint REFERENCES rss_items(id), -- RSS 条目
    interests_file text NOT NULL DEFAULT 'ai_interests.txt', -- 兴趣文件
    prompt_hash text NOT NULL, -- 分析时的提示词哈希
    matched boolean NOT NULL DEFAULT false, -- 是否匹配
    created_at timestamptz NOT NULL DEFAULT now(), -- 创建时间
    CHECK (num_nonnulls(news_item_id, rss_item_id) = 1)
);
COMMENT ON TABLE ai_filter_analyzed_news IS 'AI 已分析条目记录';
CREATE UNIQUE INDEX ai_analyzed_news_file_uq ON ai_filter_analyzed_news(news_item_id, interests_file) WHERE news_item_id IS NOT NULL;
CREATE UNIQUE INDEX ai_analyzed_rss_file_uq ON ai_filter_analyzed_news(rss_item_id, interests_file) WHERE rss_item_id IS NOT NULL;
CREATE INDEX ai_analyzed_hash_idx ON ai_filter_analyzed_news(interests_file, prompt_hash);

-- 将字段说明保存到 PostgreSQL 系统目录，便于数据库管理工具查看。
COMMENT ON COLUMN platforms.id IS '平台稳定 ID';
COMMENT ON COLUMN platforms.name IS '平台名称';
COMMENT ON COLUMN platforms.is_active IS '是否启用';
COMMENT ON COLUMN platforms.updated_at IS '最近更新时间';
COMMENT ON COLUMN rss_feeds.id IS '订阅源稳定 ID';
COMMENT ON COLUMN rss_feeds.name IS '订阅源名称';
COMMENT ON COLUMN rss_feeds.feed_url IS '订阅地址';
COMMENT ON COLUMN rss_feeds.is_active IS '是否启用';
COMMENT ON COLUMN rss_feeds.default_timezone IS '可信的 IANA 来源时区';
COMMENT ON COLUMN rss_feeds.created_at IS '创建时间';
COMMENT ON COLUMN rss_feeds.updated_at IS '最近更新时间';
COMMENT ON COLUMN search_topics.id IS '搜索主题稳定 ID';
COMMENT ON COLUMN search_topics.name IS '主题名称';
COMMENT ON COLUMN search_topics.query_text IS '原始查询说明';
COMMENT ON COLUMN search_topics.provider IS '搜索服务商';
COMMENT ON COLUMN search_topics.is_active IS '是否启用';
COMMENT ON COLUMN search_topics.created_at IS '创建时间';
COMMENT ON COLUMN search_topics.updated_at IS '最近更新时间';
COMMENT ON COLUMN news_items.id IS '条目 ID';
COMMENT ON COLUMN news_items.data_date IS '采集业务日期';
COMMENT ON COLUMN news_items.platform_id IS '所属平台';
COMMENT ON COLUMN news_items.title IS '当前标题';
COMMENT ON COLUMN news_items.rank IS '当前排名';
COMMENT ON COLUMN news_items.url IS '原文链接';
COMMENT ON COLUMN news_items.mobile_url IS '移动端链接';
COMMENT ON COLUMN news_items.first_crawled_at IS '首次采集时间';
COMMENT ON COLUMN news_items.last_crawled_at IS '最近采集时间';
COMMENT ON COLUMN news_items.crawl_count IS '采集次数';
COMMENT ON COLUMN news_items.created_at IS '创建时间';
COMMENT ON COLUMN news_items.updated_at IS '最近更新时间';
COMMENT ON COLUMN title_changes.id IS '变更 ID';
COMMENT ON COLUMN title_changes.news_item_id IS '热榜条目';
COMMENT ON COLUMN title_changes.old_title IS '原标题';
COMMENT ON COLUMN title_changes.new_title IS '新标题';
COMMENT ON COLUMN title_changes.changed_at IS '变更时间';
COMMENT ON COLUMN rank_history.id IS '历史记录 ID';
COMMENT ON COLUMN rank_history.news_item_id IS '热榜条目';
COMMENT ON COLUMN rank_history.rank IS '排名；NULL 表示脱榜';
COMMENT ON COLUMN rank_history.crawled_at IS '抓取时间';
COMMENT ON COLUMN rank_history.created_at IS '创建时间';
COMMENT ON COLUMN rss_items.id IS '条目 ID';
COMMENT ON COLUMN rss_items.data_date IS '采集业务日期';
COMMENT ON COLUMN rss_items.feed_id IS '所属订阅源';
COMMENT ON COLUMN rss_items.title IS '标题';
COMMENT ON COLUMN rss_items.url IS '原文链接';
COMMENT ON COLUMN rss_items.guid IS '来源 GUID';
COMMENT ON COLUMN rss_items.published_at IS '确定的发布时间点';
COMMENT ON COLUMN rss_items.published_timezone IS '来源 IANA 时区，未知时为空';
COMMENT ON COLUMN rss_items.published_at_raw IS '来源原始发布时间';
COMMENT ON COLUMN rss_items.published_time_status IS '解析状态';
COMMENT ON COLUMN rss_items.summary IS '摘要';
COMMENT ON COLUMN rss_items.author IS '作者';
COMMENT ON COLUMN rss_items.first_crawled_at IS '首次采集时间';
COMMENT ON COLUMN rss_items.last_crawled_at IS '最近采集时间';
COMMENT ON COLUMN rss_items.crawl_count IS '采集次数';
COMMENT ON COLUMN rss_items.created_at IS '创建时间';
COMMENT ON COLUMN rss_items.updated_at IS '最近更新时间';
COMMENT ON COLUMN search_items.id IS '结果 ID';
COMMENT ON COLUMN search_items.data_date IS '采集业务日期';
COMMENT ON COLUMN search_items.topic_id IS '搜索主题';
COMMENT ON COLUMN search_items.title IS '标题';
COMMENT ON COLUMN search_items.url IS '原文链接';
COMMENT ON COLUMN search_items.query IS '命中的搜索词';
COMMENT ON COLUMN search_items.provider IS '搜索服务商';
COMMENT ON COLUMN search_items.snippet IS '短摘要';
COMMENT ON COLUMN search_items.summary IS '长摘要';
COMMENT ON COLUMN search_items.content IS '可选正文';
COMMENT ON COLUMN search_items.site_name IS '站点名称';
COMMENT ON COLUMN search_items.site_icon IS '站点图标';
COMMENT ON COLUMN search_items.published_at IS '确定的发布时间点';
COMMENT ON COLUMN search_items.published_timezone IS '来源 IANA 时区';
COMMENT ON COLUMN search_items.published_at_raw IS '来源原始发布时间';
COMMENT ON COLUMN search_items.published_time_status IS '解析状态';
COMMENT ON COLUMN search_items.score IS '归一化分数';
COMMENT ON COLUMN search_items.raw_score IS '原始分数';
COMMENT ON COLUMN search_items.authority IS '来源权威度';
COMMENT ON COLUMN search_items.first_crawled_at IS '首次采集时间';
COMMENT ON COLUMN search_items.last_crawled_at IS '最近采集时间';
COMMENT ON COLUMN search_items.crawl_count IS '采集次数';
COMMENT ON COLUMN search_items.created_at IS '创建时间';
COMMENT ON COLUMN search_items.updated_at IS '最近更新时间';
COMMENT ON COLUMN rss_feed_daily_status.data_date IS '业务日期';
COMMENT ON COLUMN rss_feed_daily_status.feed_id IS '订阅源';
COMMENT ON COLUMN rss_feed_daily_status.last_fetched_at IS '最近抓取时间';
COMMENT ON COLUMN rss_feed_daily_status.last_fetch_status IS '最近状态';
COMMENT ON COLUMN rss_feed_daily_status.item_count IS '当日条目数';
COMMENT ON COLUMN search_topic_daily_status.data_date IS '业务日期';
COMMENT ON COLUMN search_topic_daily_status.topic_id IS '搜索主题';
COMMENT ON COLUMN search_topic_daily_status.last_fetched_at IS '最近抓取时间';
COMMENT ON COLUMN search_topic_daily_status.last_fetch_status IS '最近状态';
COMMENT ON COLUMN search_topic_daily_status.item_count IS '当日结果数';
COMMENT ON COLUMN rss_push_records.data_date IS '业务日期';
COMMENT ON COLUMN rss_push_records.pushed IS '是否推送';
COMMENT ON COLUMN rss_push_records.pushed_at IS '推送时间';
COMMENT ON COLUMN rss_push_records.ai_analyzed IS '是否分析';
COMMENT ON COLUMN rss_push_records.ai_analyzed_at IS 'AI 分析时间';
COMMENT ON COLUMN rss_push_records.ai_analysis_mode IS '分析模式';
COMMENT ON COLUMN rss_push_records.created_at IS '创建时间';
COMMENT ON COLUMN search_query_cache.data_date IS '业务日期';
COMMENT ON COLUMN search_query_cache.prompt_hash IS '原提示词哈希';
COMMENT ON COLUMN search_query_cache.original_text IS '原始提示词';
COMMENT ON COLUMN search_query_cache.rewritten_queries IS '改写查询数组';
COMMENT ON COLUMN search_query_cache.ori_question IS '原始意图';
COMMENT ON COLUMN search_query_cache.created_at IS '创建时间';
COMMENT ON COLUMN crawl_records.id IS '抓取记录 ID';
COMMENT ON COLUMN crawl_records.data_date IS '业务日期';
COMMENT ON COLUMN crawl_records.run_key IS '稳定运行标识';
COMMENT ON COLUMN crawl_records.crawled_at IS '抓取时间';
COMMENT ON COLUMN crawl_records.total_items IS '总条目数';
COMMENT ON COLUMN crawl_records.created_at IS '创建时间';
COMMENT ON COLUMN crawl_source_status.crawl_record_id IS '抓取记录';
COMMENT ON COLUMN crawl_source_status.platform_id IS '平台';
COMMENT ON COLUMN crawl_source_status.status IS '抓取状态';
COMMENT ON COLUMN crawl_source_status.error_message IS '错误信息';
COMMENT ON COLUMN rss_crawl_records.id IS '抓取记录 ID';
COMMENT ON COLUMN rss_crawl_records.data_date IS '业务日期';
COMMENT ON COLUMN rss_crawl_records.run_key IS '稳定运行标识';
COMMENT ON COLUMN rss_crawl_records.crawled_at IS '抓取时间';
COMMENT ON COLUMN rss_crawl_records.total_items IS '总条目数';
COMMENT ON COLUMN rss_crawl_records.created_at IS '创建时间';
COMMENT ON COLUMN rss_crawl_status.crawl_record_id IS '抓取记录';
COMMENT ON COLUMN rss_crawl_status.feed_id IS '订阅源';
COMMENT ON COLUMN rss_crawl_status.status IS '抓取状态';
COMMENT ON COLUMN rss_crawl_status.error_message IS '错误信息';
COMMENT ON COLUMN search_crawl_records.id IS '抓取记录 ID';
COMMENT ON COLUMN search_crawl_records.data_date IS '业务日期';
COMMENT ON COLUMN search_crawl_records.run_key IS '稳定运行标识';
COMMENT ON COLUMN search_crawl_records.crawled_at IS '抓取时间';
COMMENT ON COLUMN search_crawl_records.total_items IS '总结果数';
COMMENT ON COLUMN search_crawl_records.created_at IS '创建时间';
COMMENT ON COLUMN search_crawl_status.crawl_record_id IS '抓取记录';
COMMENT ON COLUMN search_crawl_status.topic_id IS '搜索主题';
COMMENT ON COLUMN search_crawl_status.status IS '抓取状态';
COMMENT ON COLUMN search_crawl_status.error_message IS '错误信息';
COMMENT ON COLUMN period_executions.id IS '执行记录 ID';
COMMENT ON COLUMN period_executions.execution_date IS '业务日期';
COMMENT ON COLUMN period_executions.period_key IS '时间段稳定标识';
COMMENT ON COLUMN period_executions.action IS '执行动作';
COMMENT ON COLUMN period_executions.executed_at IS '执行时间';
COMMENT ON COLUMN ai_filter_tags.id IS '标签 ID';
COMMENT ON COLUMN ai_filter_tags.data_date IS '业务日期';
COMMENT ON COLUMN ai_filter_tags.tag IS '标签名称';
COMMENT ON COLUMN ai_filter_tags.description IS '标签描述';
COMMENT ON COLUMN ai_filter_tags.priority IS '优先级';
COMMENT ON COLUMN ai_filter_tags.status IS '标签状态';
COMMENT ON COLUMN ai_filter_tags.deprecated_at IS '废弃时间';
COMMENT ON COLUMN ai_filter_tags.version IS '标签版本';
COMMENT ON COLUMN ai_filter_tags.prompt_hash IS '提示词哈希';
COMMENT ON COLUMN ai_filter_tags.interests_file IS '兴趣文件';
COMMENT ON COLUMN ai_filter_tags.created_at IS '创建时间';
COMMENT ON COLUMN ai_filter_results.id IS '筛选结果 ID';
COMMENT ON COLUMN ai_filter_results.news_item_id IS '热榜条目';
COMMENT ON COLUMN ai_filter_results.rss_item_id IS 'RSS 条目';
COMMENT ON COLUMN ai_filter_results.tag_id IS '标签';
COMMENT ON COLUMN ai_filter_results.relevance_score IS '相关度';
COMMENT ON COLUMN ai_filter_results.status IS '结果状态';
COMMENT ON COLUMN ai_filter_results.deprecated_at IS '废弃时间';
COMMENT ON COLUMN ai_filter_results.created_at IS '创建时间';
COMMENT ON COLUMN ai_filter_analyzed_news.news_item_id IS '热榜条目';
COMMENT ON COLUMN ai_filter_analyzed_news.rss_item_id IS 'RSS 条目';
COMMENT ON COLUMN ai_filter_analyzed_news.interests_file IS '兴趣文件';
COMMENT ON COLUMN ai_filter_analyzed_news.prompt_hash IS '分析时的提示词哈希';
COMMENT ON COLUMN ai_filter_analyzed_news.matched IS '是否匹配';
COMMENT ON COLUMN ai_filter_analyzed_news.created_at IS '创建时间';

COMMIT;
