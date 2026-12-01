# PostgreSQL 表结构设计

## 范围和约定

TrendRadar 使用 PostgreSQL 保存业务数据。配套的空库建表语句见 [postgresql-schema.sql](postgresql-schema.sql)，采集、报告和 MCP 共用这些表。使用一个 PostgreSQL 数据库，按业务类型分表，不按日期建库或建表；不迁移历史 SQLite 数据。TXT/HTML 报告仍在文件系统。第一版使用普通表和索引，暂不分区。

以下 `id` 默认是 `BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY`；来源 ID 是配置中的稳定 `TEXT` 主键。`created_at`、`updated_at` 均为 `TIMESTAMPTZ NOT NULL DEFAULT now()`，更新时由应用维护 `updated_at`。业务日期 `data_date DATE NOT NULL` 按配置的业务时区计算，默认 `Asia/Shanghai`，表示采集日期，不是文章发布日期。计数为非负整数，状态字段使用 CHECK 约束。字段及约束以配套 SQL 为准。

## 发布时间

RSS 和搜索条目使用以下字段：

| 字段 | 类型 | 含义 |
| --- | --- | --- |
| `published_at` | `TIMESTAMPTZ NULL` | 能确定的实际时间点 |
| `published_timezone` | `TEXT NULL` | 已知的来源 IANA 时区，如 `America/New_York`；仅有偏移量时留空 |
| `published_at_raw` | `TEXT NULL` | 来源原始时间及偏移量，原样保留 |
| `published_time_status` | `TEXT NOT NULL` | `exact`（来源时间带时区或偏移）、`assumed`（使用可信来源默认时区推定）、`unknown`（无法确定） |

`unknown` 时 `published_at` 必须为空；仅有日期、缺少时区、夏令时转换产生歧义或不存在的当地时间，均不能臆造时间点。来源默认时区可配置在 RSS 源或搜索来源配置中，只有规则可信且时间无歧义才可标为 `assumed`。`TIMESTAMPTZ` 不保存原始时区，故需另存时区及原文；只有偏移量时保留原文，不推断地区名。当地时间以 `published_at AT TIME ZONE published_timezone` 展示；北京时间以 `published_at AT TIME ZONE 'Asia/Shanghai'` 展示。时区缺失时当地时间显示原文，不虚构地区时间。抓取时间与发布时间分开保存。

## 热榜

| 表 | 字段 | 约束和用途 |
| --- | --- | --- |
| `platforms` | `id TEXT`、`name TEXT`、`is_active BOOLEAN`、`updated_at` | 平台全局信息，`id` 为主键 |
| `news_items` | `id`、`data_date`、`platform_id TEXT`、`title TEXT`、`rank INTEGER`、`url TEXT`、`mobile_url TEXT`、`first_crawled_at TIMESTAMPTZ`、`last_crawled_at TIMESTAMPTZ`、`crawl_count INTEGER`、`created_at`、`updated_at` | `platform_id` 外键；非空 URL 按 `(data_date, platform_id, url)` 部分唯一，空 URL 不去重 |
| `title_changes` | `id`、`news_item_id BIGINT`、`old_title TEXT`、`new_title TEXT`、`changed_at TIMESTAMPTZ` | 外键指向 `news_items`；记录标题变化 |
| `rank_history` | `id`、`news_item_id BIGINT`、`rank INTEGER`、`crawled_at TIMESTAMPTZ`、`created_at` | 外键指向 `news_items`；保留排名轨迹和脱榜语义，具体空值约定需与现有逻辑一致 |

## RSS

| 表 | 字段 | 约束和用途 |
| --- | --- | --- |
| `rss_feeds` | `id TEXT`、`name TEXT`、`feed_url TEXT`、`is_active BOOLEAN`、`default_timezone TEXT NULL`、`created_at`、`updated_at` | 全局来源；`id` 为主键，默认时区仅在可信时配置 |
| `rss_items` | `id`、`data_date`、`feed_id TEXT`、`title TEXT`、`url TEXT`、`guid TEXT`、发布时间四字段、`summary TEXT`、`author TEXT`、`first_crawled_at TIMESTAMPTZ`、`last_crawled_at TIMESTAMPTZ`、`crawl_count INTEGER`、`created_at`、`updated_at` | `feed_id` 外键；按日期、来源及 URL 唯一；非空 GUID 按日期和来源部分唯一。空 URL 和 GUID 及双重冲突按现有行为明确处理并测试 |
| `rss_feed_daily_status` | `data_date`、`feed_id TEXT`、`last_fetched_at TIMESTAMPTZ`、`last_fetch_status TEXT`、`item_count INTEGER` | 主键 `(data_date, feed_id)`；外键指向 `rss_feeds`，避免每日状态互相覆盖 |
| `rss_push_records` | `data_date DATE`、`pushed BOOLEAN`、`pushed_at TIMESTAMPTZ`、`ai_analyzed BOOLEAN`、`ai_analyzed_at TIMESTAMPTZ`、`ai_analysis_mode TEXT`、`created_at` | `data_date` 为主键；保留推送及分析状态 |

## 联网搜索

| 表 | 字段 | 约束和用途 |
| --- | --- | --- |
| `search_topics` | `id TEXT`、`name TEXT`、`query_text TEXT`、`provider TEXT`、`is_active BOOLEAN`、`created_at`、`updated_at` | 主题全局信息，`id` 为主键 |
| `search_items` | `id`、`data_date`、`topic_id TEXT`、`title TEXT`、`url TEXT`、`query TEXT`、`provider TEXT`、`snippet TEXT`、`summary TEXT`、`content TEXT`、`site_name TEXT`、`site_icon TEXT`、发布时间四字段、`score REAL`、`raw_score REAL`、`authority INTEGER`、`first_crawled_at TIMESTAMPTZ`、`last_crawled_at TIMESTAMPTZ`、`crawl_count INTEGER`、`created_at`、`updated_at` | `topic_id` 外键；`(data_date, topic_id, url)` 唯一；跨天新增检测另按主题和 URL 查询历史 |
| `search_topic_daily_status` | `data_date`、`topic_id TEXT`、`last_fetched_at TIMESTAMPTZ`、`last_fetch_status TEXT`、`item_count INTEGER` | 主键 `(data_date, topic_id)`；外键指向 `search_topics` |
| `search_query_cache` | `data_date`、`prompt_hash TEXT`、`original_text TEXT`、`rewritten_queries JSONB`、`ori_question TEXT`、`created_at` | 主键 `(data_date, prompt_hash)`；改写结果为 JSON 数组，每日独立缓存 |

## 抓取和执行记录

三类抓取记录保持独立表，避免来源外键指向多张表。每次抓取由应用提供稳定的 `run_key TEXT`，同一次重试重复使用；不要只依靠分钟时间戳区分运行。

| 表 | 字段 | 约束和用途 |
| --- | --- | --- |
| `crawl_records` | `id`、`data_date`、`run_key TEXT`、`crawled_at TIMESTAMPTZ`、`total_items INTEGER`、`created_at` | 热榜抓取；`run_key` 唯一 |
| `crawl_source_status` | `crawl_record_id BIGINT`、`platform_id TEXT`、`status TEXT`、`error_message TEXT NULL` | 主键 `(crawl_record_id, platform_id)`；分别外键到抓取记录及平台 |
| `rss_crawl_records` | `id`、`data_date`、`run_key TEXT`、`crawled_at TIMESTAMPTZ`、`total_items INTEGER`、`created_at` | RSS 抓取；`run_key` 唯一 |
| `rss_crawl_status` | `crawl_record_id BIGINT`、`feed_id TEXT`、`status TEXT`、`error_message TEXT NULL` | 主键 `(crawl_record_id, feed_id)`；分别外键到 RSS 抓取记录及来源 |
| `search_crawl_records` | `id`、`data_date`、`run_key TEXT`、`crawled_at TIMESTAMPTZ`、`total_items INTEGER`、`created_at` | 搜索抓取；`run_key` 唯一 |
| `search_crawl_status` | `crawl_record_id BIGINT`、`topic_id TEXT`、`status TEXT`、`error_message TEXT NULL` | 主键 `(crawl_record_id, topic_id)`；分别外键到搜索抓取记录及主题 |
| `period_executions` | `id`、`execution_date DATE`、`period_key TEXT`、`action TEXT`、`executed_at TIMESTAMPTZ` | `(execution_date, period_key, action)` 唯一；支持 analyze/push 等动作 |

来源状态至少支持 `success`、`failed`。这些表记录业务抓取状态；应用进程日志仍输出到日志系统或文件，不默认写入数据库。

## AI 筛选

当前标签和结果按日库隔离，以下表显式保留日期，避免不同天的标签版本和分析状态相互覆盖。

| 表 | 字段 | 约束和用途 |
| --- | --- | --- |
| `ai_filter_tags` | `id`、`data_date`、`tag TEXT`、`description TEXT`、`priority INTEGER`、`status TEXT`、`deprecated_at TIMESTAMPTZ`、`version INTEGER`、`prompt_hash TEXT`、`interests_file TEXT`、`created_at` | 标签版本按日期及兴趣文件区分；状态为 active/deprecated |
| `ai_filter_results` | `id`、`news_item_id BIGINT NULL`、`rss_item_id BIGINT NULL`、`tag_id BIGINT`、`relevance_score REAL`、`status TEXT`、`deprecated_at TIMESTAMPTZ`、`created_at` | 分别外键到新闻、RSS 和标签；CHECK 恰有一个条目 ID 非空；分别对 `(news_item_id, tag_id)` 和 `(rss_item_id, tag_id)` 建非空部分唯一索引 |
| `ai_filter_analyzed_news` | `news_item_id BIGINT NULL`、`rss_item_id BIGINT NULL`、`interests_file TEXT`、`prompt_hash TEXT`、`matched BOOLEAN`、`created_at` | 两个条目列各自外键，CHECK 恰有一个非空；分别对条目 ID 与 `interests_file` 建非空部分唯一索引 |

应用应确保 AI 标签与条目业务日期一致；若要求数据库强制该规则，实施时需增加日期列及复合外键，并为被引用列建立相应唯一约束。

## 索引、事务与保留

- 每日条目查询使用 `news_items(data_date, platform_id)`、`rss_items(data_date, feed_id)`、`search_items(data_date, topic_id)`；跨天搜索去重增加 `(topic_id, url, data_date)`。
- 抓取记录按 `(data_date, crawled_at DESC)` 索引；排名历史按 `(news_item_id, crawled_at)` 索引；发布时间排序可按实际查询增加索引。
- 各次抓取的条目、历史、状态与抓取记录在事务中写入；唯一约束和 `ON CONFLICT` 配合处理重试与并发，不能机械替换 SQLite 的 `INSERT OR REPLACE`。
- 删除策略须按外键依赖顺序执行；清理业务数据前明确 AI 结果和历史记录的保留要求。PG 应独立备份并验证恢复。
- 使用版本化数据库迁移脚本创建和演进 schema；本设计本身不执行建表。

## 运行和测试

已有 radar 表的实例直接配置连接。应用从环境变量 DATABASE_URL 读取连接串，开发环境也可在项目根目录的 .env.local 设置，DATABASE_SCHEMA 默认 radar。首次部署到空库时先执行 postgresql-schema.sql，再启动采集器和 MCP。两者使用同一数据库。Docker 中连接宿主机 PostgreSQL 时，Windows Docker Desktop 的主机名使用 host.docker.internal。在 docker 目录以容器可访问的 DATABASE_URL 运行 docker compose up --build。GitHub Actions 从同名仓库 Secret 读取连接地址。

在配置的 Python 环境中运行 python -m pytest。设置 TEST_DATABASE_URL 可启用 PostgreSQL 集成用例，该账户需要创建 schema 的权限。每个用例使用独立的临时 schema，完成后清理。

RSS 源可配置 default_timezone（例如 America/New_York），用于解释来源未提供偏移量的当地时间。可解析时保留原始时间和准确时间点，并在展示时转换为北京时间。
