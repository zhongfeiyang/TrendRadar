import * as React from 'react'
import {
  Bug,
  FileCode2,
  FileText,
  Globe2,
  RotateCcw,
  ShieldAlert,
  Wrench,
} from 'lucide-react'
import {
  Badge,
  Button,
  Callout,
  Card,
  Input,
  SelectField,
  Switch,
} from '@/components/ui/primitives'
import {
  AdvancedCollapsible,
  SectionShell,
  SettingRow,
} from '@/components/shared/SharedControls'
import { useT } from '@/i18n'
import { COMMON_TIMEZONES } from '@/lib/presets'
import { cn } from '@/lib/utils'
import { getInObject } from '@/lib/yaml-doc'
import { useEditor } from '@/store/editor-store'

const DEFAULT_VERSION_URLS = {
  version_check_url:
    'https://raw.githubusercontent.com/sansan0/TrendRadar/refs/heads/master/version',
  configs_version_check_url:
    'https://raw.githubusercontent.com/sansan0/TrendRadar/refs/heads/master/version_configs',
  mcp_version_check_url:
    'https://raw.githubusercontent.com/sansan0/TrendRadar/refs/heads/master/version_mcp',
} as const

const DEFAULT_BATCH_SIZES = {
  default: 4000,
  dingtalk: 20000,
  feishu: 30000,
  bark: 4000,
  slack: 4000,
} as const

const DEFAULT_FEISHU_SEPARATOR = '━━━━━━━━━━━━━━━━'

export function StorageSystemSection() {
  const { configData, setConfigValue, patchConfigValues, notify, visualFocusTarget } = useEditor()
  const t = useT()

  // Card 1: App Runtime
  const timezone = String(getInObject(configData, ['app', 'timezone'], 'Asia/Shanghai') ?? '')
  const showVersionUpdate = getInObject<boolean>(configData, ['app', 'show_version_update'], true)
  const isPresetTz = COMMON_TIMEZONES.some((tz) => tz.value === timezone)
  const [customTzMode, setCustomTzMode] = React.useState(!isPresetTz)

  React.useEffect(() => {
    if (!isPresetTz && timezone.trim().length > 0) {
      setCustomTzMode(true)
    }
  }, [isPresetTz, timezone])

  // Card 2: Storage
  const formatHtml = getInObject<boolean>(configData, ['storage', 'formats', 'html'], true)
  const formatTxt = getInObject<boolean>(configData, ['storage', 'formats', 'txt'], false)
  const localDataDir = String(getInObject(configData, ['storage', 'local', 'data_dir'], 'output') ?? '')
  const localRetention = Number(
    getInObject<number>(configData, ['storage', 'local', 'retention_days'], 0),
  )

  const emailFrom = String(
    getInObject(configData, ['notification', 'channels', 'email', 'from'], '') ?? '',
  ).trim()
  const emailTo = String(
    getInObject(configData, ['notification', 'channels', 'email', 'to'], '') ?? '',
  ).trim()
  const emailConfigured = Boolean(emailFrom || emailTo)

  const debugMode = getInObject<boolean>(configData, ['advanced', 'debug'], false)
  const maxAccountsPerChannel = Number(
    getInObject<number>(configData, ['advanced', 'max_accounts_per_channel'], 3),
  )
  const batchSendInterval = Number(
    getInObject<number>(configData, ['advanced', 'batch_send_interval'], 3),
  )
  const feishuSeparator = String(
    getInObject(configData, ['advanced', 'feishu_message_separator'], DEFAULT_FEISHU_SEPARATOR) ??
      '',
  )

  const batchDefault = Number(
    getInObject<number>(configData, ['advanced', 'batch_size', 'default'], DEFAULT_BATCH_SIZES.default),
  )
  const batchDingtalk = Number(
    getInObject<number>(configData, ['advanced', 'batch_size', 'dingtalk'], DEFAULT_BATCH_SIZES.dingtalk),
  )
  const batchFeishu = Number(
    getInObject<number>(configData, ['advanced', 'batch_size', 'feishu'], DEFAULT_BATCH_SIZES.feishu),
  )
  const batchBark = Number(
    getInObject<number>(configData, ['advanced', 'batch_size', 'bark'], DEFAULT_BATCH_SIZES.bark),
  )
  const batchSlack = Number(
    getInObject<number>(configData, ['advanced', 'batch_size', 'slack'], DEFAULT_BATCH_SIZES.slack),
  )

  const versionCheckUrl = String(
    getInObject(configData, ['advanced', 'version_check_url'], DEFAULT_VERSION_URLS.version_check_url) ?? '',
  )
  const configsVersionCheckUrl = String(
    getInObject(
      configData,
      ['advanced', 'configs_version_check_url'],
      DEFAULT_VERSION_URLS.configs_version_check_url,
    ) ?? '',
  )
  const mcpVersionCheckUrl = String(
    getInObject(
      configData,
      ['advanced', 'mcp_version_check_url'],
      DEFAULT_VERSION_URLS.mcp_version_check_url,
    ) ?? '',
  )

  const advancedCustomizedCount =
    (debugMode ? 1 : 0) +
    (maxAccountsPerChannel !== 3 ? 1 : 0) +
    (batchSendInterval !== 3 ? 1 : 0) +
    (feishuSeparator !== DEFAULT_FEISHU_SEPARATOR ? 1 : 0) +
    (batchDefault !== DEFAULT_BATCH_SIZES.default ? 1 : 0) +
    (batchDingtalk !== DEFAULT_BATCH_SIZES.dingtalk ? 1 : 0) +
    (batchFeishu !== DEFAULT_BATCH_SIZES.feishu ? 1 : 0) +
    (batchBark !== DEFAULT_BATCH_SIZES.bark ? 1 : 0) +
    (batchSlack !== DEFAULT_BATCH_SIZES.slack ? 1 : 0) +
    (versionCheckUrl !== DEFAULT_VERSION_URLS.version_check_url ? 1 : 0) +
    (configsVersionCheckUrl !== DEFAULT_VERSION_URLS.configs_version_check_url ? 1 : 0) +
    (mcpVersionCheckUrl !== DEFAULT_VERSION_URLS.mcp_version_check_url ? 1 : 0)

  const handleResetAdvanced = () => {
    patchConfigValues([
      { path: ['advanced', 'debug'], value: false },
      { path: ['advanced', 'max_accounts_per_channel'], value: 3 },
      { path: ['advanced', 'batch_send_interval'], value: 3 },
      { path: ['advanced', 'feishu_message_separator'], value: DEFAULT_FEISHU_SEPARATOR },
      { path: ['advanced', 'batch_size', 'default'], value: DEFAULT_BATCH_SIZES.default },
      { path: ['advanced', 'batch_size', 'dingtalk'], value: DEFAULT_BATCH_SIZES.dingtalk },
      { path: ['advanced', 'batch_size', 'feishu'], value: DEFAULT_BATCH_SIZES.feishu },
      { path: ['advanced', 'batch_size', 'bark'], value: DEFAULT_BATCH_SIZES.bark },
      { path: ['advanced', 'batch_size', 'slack'], value: DEFAULT_BATCH_SIZES.slack },
      { path: ['advanced', 'version_check_url'], value: DEFAULT_VERSION_URLS.version_check_url },
      {
        path: ['advanced', 'configs_version_check_url'],
        value: DEFAULT_VERSION_URLS.configs_version_check_url,
      },
      {
        path: ['advanced', 'mcp_version_check_url'],
        value: DEFAULT_VERSION_URLS.mcp_version_check_url,
      },
    ])
    notify(t('已恢复系统运维参数默认值', 'Reset system tuning options to defaults'), 'success')
  }

  return (
    <SectionShell
      sectionId="storage"
      stepNumber="STEP 06"
      title={t('存储与系统', 'Storage & System')}
      subtitle={t(
        '设置运行时区、PostgreSQL 存储与底层运维参数。',
        'Set runtime timezone, PostgreSQL storage, and system tuning.',
      )}
      docSlug="storage"
      sourceFile="config.yaml"
    >
      {/* ====================================================================
       * Card 1: Basic Runtime Environment (app)
       * ================================================================== */}
      <Card id="pro-anchor-app" className="p-6 space-y-3">
        <div className="flex items-center justify-between gap-2 pb-3 border-b border-[var(--border-default)]">
          <div className="flex items-center gap-2.5">
            <Globe2 className="h-5 w-5 text-[var(--brand-primary)]" />
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              {t('基础运行环境', 'Runtime Environment')}
            </h2>
          </div>
          <code className="rounded-md bg-[var(--bg-muted)] px-2 py-0.5 font-mono text-xs text-[var(--text-muted)]">
            app
          </code>
        </div>

        <div className="divide-y divide-[var(--border-default)]">
          <SettingRow
            label={t('运行与调度时区', 'Runtime & Schedule Timezone')}
            description={t(
              '决定报告里的时间显示、按天存档的切分时间以及定时推送按哪个地区算时间。',
              'Controls report timestamps, daily archive cutoff, and schedule clock.',
            )}
            envVar="TIMEZONE"
          >
            <div className="w-full @min-[40rem]/section:w-80 space-y-2">
              {!customTzMode ? (
                <SelectField
                  value={isPresetTz ? timezone : '__custom__'}
                  onValueChange={(v) => {
                    if (v === '__custom__') {
                      setCustomTzMode(true)
                    } else {
                      setConfigValue(['app', 'timezone'], v)
                    }
                  }}
                  options={[
                    ...COMMON_TIMEZONES.map((tz) => ({
                      value: tz.value,
                      label: t(tz.labelZh, tz.labelEn),
                      hint: tz.value,
                    })),
                    {
                      value: '__custom__',
                      label: t('自定义 IANA 时区名称...', 'Custom IANA timezone...'),
                      hint: t('如 Europe/Paris, America/Chicago', 'e.g. Europe/Paris, America/Chicago'),
                    },
                  ]}
                />
              ) : (
                <div className="flex items-center gap-2">
                  <Input
                    value={timezone}
                    onChange={(e) => setConfigValue(['app', 'timezone'], e.target.value)}
                    placeholder="Asia/Shanghai"
                    className="font-mono text-sm"
                  />
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setCustomTzMode(false)
                      if (!isPresetTz) setConfigValue(['app', 'timezone'], 'Asia/Shanghai')
                    }}
                  >
                    {t('常用列表', 'Presets')}
                  </Button>
                </div>
              )}
            </div>
          </SettingRow>

          <SettingRow
            label={t('报告显示版本更新提示', 'Show Version Update Notice')}
            description={t(
              '检测到新版本时在报告顶部展示升级提醒。',
              'Show an upgrade notice in reports when updates arrive.',
            )}
            tooltip={t(
              '仅在 GitHub Actions 环境下生效，本地或 Docker 运行时自动静默。',
              'Applies on GitHub Actions only; stays silent in local or Docker runs.',
            )}
          >
            <Switch
              checked={showVersionUpdate}
              onCheckedChange={(v) => setConfigValue(['app', 'show_version_update'], v)}
              ariaLabel={t('显示版本更新提示', 'Show version update notice')}
            />
          </SettingRow>
        </div>
      </Card>

      {/* ====================================================================
       * Card 2: Data Storage Strategy (storage)
       * ================================================================== */}
      <Card id="pro-anchor-storage" className="p-6 space-y-6">
        <h3>PostgreSQL</h3>
        {/* Output Formats Row */}
        <div className="space-y-3 border-t border-[var(--border-default)] pt-5">
          <div className="text-sm font-semibold text-[var(--text-primary)]">
            {t('输出文件格式 (storage.formats)', 'Output Formats (storage.formats)')}
          </div>

          {emailConfigured && !formatHtml && (
            <Callout
              tone="danger"
              icon={<ShieldAlert className="h-4 w-4 text-red-500" />}
              title={t(
                '已配置邮件渠道，必须开启 HTML 报告',
                'Email channel active — HTML report must remain ON',
              )}
              action={
                <Button
                  variant="primary"
                  size="xs"
                  onClick={() => {
                    setConfigValue(['storage', 'formats', 'html'], true)
                    notify(t('已重新开启 HTML 报告生成', 'Re-enabled HTML report generation'), 'success')
                  }}
                >
                  <Wrench className="h-3.5 w-3.5" />
                  <span>{t('一键开启 HTML', 'Enable HTML')}</span>
                </Button>
              }
            >
              {t(
                '邮件发送器直接读取 HTML 报告作为正文。',
                'Email delivery sends the generated HTML file directly.',
              )}
            </Callout>
          )}

          <div className="grid grid-cols-1 gap-3 @min-[36rem]/section:grid-cols-3">
            <div
              className={cn(
                'flex items-center justify-between gap-3 rounded-xl border p-4 transition-colors',
                formatHtml
                  ? 'border-[var(--brand-border)] bg-[var(--brand-soft)]/40'
                  : 'border-[var(--border-default)] bg-[var(--bg-base)]/60',
              )}
            >
              <div className="space-y-1 min-w-0">
                <div className="flex flex-wrap items-center gap-1.5">
                  <FileCode2 className="h-4 w-4 text-[var(--brand-primary)] shrink-0" />
                  <span className="text-sm font-semibold text-[var(--text-primary)]">HTML</span>
                  {emailConfigured && (
                    <Badge tone={formatHtml ? 'success' : 'danger'}>
                      {t('邮件必需', 'Email Req.')}
                    </Badge>
                  )}
                </div>
                <p className="text-[13px] text-[var(--text-muted)]">
                  {t('网页报告与邮件正文', 'Web report & email')}
                </p>
              </div>
              <Switch
                checked={formatHtml}
                onCheckedChange={(v) => setConfigValue(['storage', 'formats', 'html'], v)}
                ariaLabel={t('开启 HTML 报告', 'Enable HTML output')}
              />
            </div>

            {/* TXT */}
            <div
              className={cn(
                'flex items-center justify-between gap-3 rounded-xl border p-4 transition-colors',
                formatTxt
                  ? 'border-[var(--brand-border)] bg-[var(--brand-soft)]/40'
                  : 'border-[var(--border-default)] bg-[var(--bg-base)]/60',
              )}
            >
              <div className="space-y-1 min-w-0">
                <div className="flex items-center gap-1.5">
                  <FileText className="h-4 w-4 text-[var(--brand-primary)] shrink-0" />
                  <span className="text-sm font-semibold text-[var(--text-primary)]">TXT</span>
                </div>
                <p className="text-[13px] text-[var(--text-muted)]">
                  {t('导出纯文本快照', 'Plain-text snapshots')}
                </p>
              </div>
              <Switch
                checked={formatTxt}
                onCheckedChange={(v) => setConfigValue(['storage', 'formats', 'txt'], v)}
                ariaLabel={t('开启 TXT 快照', 'Enable TXT snapshot')}
              />
            </div>
          </div>
        </div>

        {/* Local Storage Settings */}
        <div className="border-t border-[var(--border-default)] pt-5 space-y-2">
          <div className="text-sm font-semibold text-[var(--text-primary)]">
            {t('本地存储设置 (storage.local)', 'Local Storage Settings (storage.local)')}
          </div>
          <div className="divide-y divide-[var(--border-default)]">
            <SettingRow
              label={t('本地数据目录 (data_dir)', 'Local Data Directory')}
              description={t(
                '存放报告文件的磁盘目录路径。',
                'Disk directory for report files.',
              )}
            >
              <Input
                value={localDataDir}
                onChange={(e) => setConfigValue(['storage', 'local', 'data_dir'], e.target.value)}
                placeholder="output"
                className="font-mono text-sm @min-[40rem]/section:w-56"
              />
            </SettingRow>

            <SettingRow
              label={t('本地保留天数 (retention_days)', 'Local Retention Days')}
              description={t(
                '自动清理超过 N 天的历史目录，0 为永久保留。',
                'Auto-delete archives older than N days (0 keeps forever).',
              )}
            >
              <div className="flex items-center gap-2 @min-[40rem]/section:w-44">
                <Input
                  type="number"
                  min={0}
                  max={3650}
                  value={Number.isFinite(localRetention) ? localRetention : 0}
                  onChange={(e) =>
                    setConfigValue(
                      ['storage', 'local', 'retention_days'],
                      Math.max(0, Math.floor(Number(e.target.value) || 0)),
                    )
                  }
                  className="font-mono text-right"
                />
                <span className="shrink-0 text-[13px] text-[var(--text-muted)]">
                  {localRetention === 0 ? t('永久保留', 'Forever') : t('天', 'days')}
                </span>
              </div>
            </SettingRow>
          </div>
        </div>

      </Card>

      {/* ====================================================================
       * Bottom AdvancedCollapsible: Developer Debug & Internal Ops Tuning
       * ================================================================== */}
      <AdvancedCollapsible
        id="pro-anchor-advanced"
        forceOpenSeq={visualFocusTarget?.anchor === 'pro-anchor-advanced' ? visualFocusTarget.seq : undefined}
        title={t('开发者调试与内部运维调优', 'Developer Debug & Ops Tuning')}
        description={t(
          '调试日志、单渠道账号上限、分批阈值与版本检查端点（advanced）',
          'Debug logs, channel cap, batch thresholds, and version URLs (advanced)',
        )}
        customizedCount={advancedCustomizedCount}
        icon={<Bug className="h-4 w-4" />}
      >
        <div className="space-y-5">
          {advancedCustomizedCount > 0 && (
            <div className="flex justify-end">
              <Button variant="ghost" size="xs" onClick={handleResetAdvanced}>
                <RotateCcw className="h-3.5 w-3.5" />
                <span>{t('恢复运维参数默认值', 'Reset Ops Defaults')}</span>
              </Button>
            </div>
          )}

          <div className="divide-y divide-[var(--border-default)]">
            <SettingRow
              label={t('调试详细日志 (advanced.debug)', 'Verbose Debug Mode')}
              description={t(
                '输出详细抓取、分析与推送诊断日志，排查问题时开启。',
                'Outputs verbose diagnostics for troubleshooting.',
              )}
            >
              <Switch
                checked={debugMode}
                onCheckedChange={(v) => setConfigValue(['advanced', 'debug'], v)}
                ariaLabel={t('开启调试日志', 'Enable debug logging')}
              />
            </SettingRow>

            <SettingRow
              label={t('单渠道最大账号上限', 'Max Accounts per Channel')}
              description={t(
                '每个通知渠道分号拼接的最大并发账号数（默认 3）。',
                'Max semicolon-separated accounts per channel (default 3).',
              )}
            >
              <div className="flex items-center gap-2 @min-[40rem]/section:w-40">
                <Input
                  type="number"
                  min={1}
                  max={20}
                  value={Number.isFinite(maxAccountsPerChannel) ? maxAccountsPerChannel : 3}
                  onChange={(e) =>
                    setConfigValue(
                      ['advanced', 'max_accounts_per_channel'],
                      Math.max(1, Math.floor(Number(e.target.value) || 3)),
                    )
                  }
                  className="font-mono text-right"
                />
                <span className="shrink-0 text-[13px] text-[var(--text-muted)]">
                  {t('个', 'accts')}
                </span>
              </div>
            </SettingRow>

            <SettingRow
              label={t('分批发送间隔 (batch_send_interval)', 'Batch Send Interval')}
              description={t(
                '长消息拆批发送的等待秒数，防限流（默认 3 秒）。',
                'Seconds between split batches to avoid rate limits (default 3s).',
              )}
            >
              <div className="flex items-center gap-2 @min-[40rem]/section:w-40">
                <Input
                  type="number"
                  min={0}
                  max={60}
                  value={Number.isFinite(batchSendInterval) ? batchSendInterval : 3}
                  onChange={(e) =>
                    setConfigValue(
                      ['advanced', 'batch_send_interval'],
                      Math.max(0, Number(e.target.value) || 0),
                    )
                  }
                  className="font-mono text-right"
                />
                <span className="shrink-0 text-[13px] text-[var(--text-muted)]">
                  {t('秒', 'sec')}
                </span>
              </div>
            </SettingRow>

            <SettingRow
              label={t('飞书消息分割线字符', 'Feishu Message Separator')}
              description={t(
                '飞书推送卡片内区分板块的分割线文本。',
                'Divider string between blocks in Feishu messages.',
              )}
            >
              <Input
                value={feishuSeparator}
                onChange={(e) =>
                  setConfigValue(['advanced', 'feishu_message_separator'], e.target.value)
                }
                placeholder={DEFAULT_FEISHU_SEPARATOR}
                className="font-mono text-sm @min-[40rem]/section:w-64"
              />
            </SettingRow>
          </div>

          {/* Batch Size Byte Limits */}
          <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)]/50 p-4 space-y-3.5">
            <div className="space-y-0.5">
              <h4 className="text-sm font-semibold text-[var(--text-primary)]">
                {t('消息分批字节上限 (advanced.batch_size)', 'Message Payload Byte Caps')}
              </h4>
              <p className="text-[13px] leading-relaxed text-[var(--text-muted)]">
                {t(
                  '各 IM 平台单条消息最大字节阈值，通常保持默认即可。',
                  'Per-platform byte threshold before splitting (keep defaults).',
                )}
              </p>
            </div>
            <div className="grid grid-cols-2 gap-3 @min-[40rem]/section:grid-cols-5">
              {(
                [
                  { key: 'default', label: 'default', val: batchDefault, def: DEFAULT_BATCH_SIZES.default },
                  { key: 'dingtalk', label: 'dingtalk', val: batchDingtalk, def: DEFAULT_BATCH_SIZES.dingtalk },
                  { key: 'feishu', label: 'feishu', val: batchFeishu, def: DEFAULT_BATCH_SIZES.feishu },
                  { key: 'bark', label: 'bark', val: batchBark, def: DEFAULT_BATCH_SIZES.bark },
                  { key: 'slack', label: 'slack', val: batchSlack, def: DEFAULT_BATCH_SIZES.slack },
                ] as const
              ).map((item) => (
                <div key={item.key} className="space-y-1.5">
                  <label className="block font-mono text-xs text-[var(--text-secondary)]">
                    {item.label}
                  </label>
                  <Input
                    type="number"
                    min={500}
                    max={100000}
                    step={500}
                    value={Number.isFinite(item.val) ? item.val : item.def}
                    onChange={(e) =>
                      setConfigValue(
                        ['advanced', 'batch_size', item.key],
                        Math.max(500, Math.floor(Number(e.target.value) || item.def)),
                      )
                    }
                    className="h-9 font-mono text-sm text-right bg-[var(--bg-surface)]"
                  />
                </div>
              ))}
            </div>
          </div>

          {/* Version Check URLs */}
          <div className="rounded-xl border border-[var(--border-default)] bg-[var(--bg-subtle)]/50 p-4 space-y-3.5">
            <div className="space-y-0.5">
              <h4 className="text-sm font-semibold text-[var(--text-primary)]">
                {t('版本检查端点 URL', 'Version Check Endpoints')}
              </h4>
              <p className="text-[13px] leading-relaxed text-[var(--text-muted)]">
                {t(
                  '主程序、配置与 MCP 的远端版本清单地址，可改镜像源。',
                  'Remote raw URLs for app, configs, and MCP update checks.',
                )}
              </p>
            </div>
            <div className="space-y-3">
              <div className="space-y-1.5">
                <label className="block font-mono text-xs text-[var(--text-secondary)]">
                  version_check_url
                </label>
                <Input
                  value={versionCheckUrl}
                  onChange={(e) =>
                    setConfigValue(['advanced', 'version_check_url'], e.target.value)
                  }
                  className="h-9 font-mono text-sm bg-[var(--bg-surface)]"
                />
              </div>
              <div className="space-y-1.5">
                <label className="block font-mono text-xs text-[var(--text-secondary)]">
                  configs_version_check_url
                </label>
                <Input
                  value={configsVersionCheckUrl}
                  onChange={(e) =>
                    setConfigValue(['advanced', 'configs_version_check_url'], e.target.value)
                  }
                  className="h-9 font-mono text-sm bg-[var(--bg-surface)]"
                />
              </div>
              <div className="space-y-1.5">
                <label className="block font-mono text-xs text-[var(--text-secondary)]">
                  mcp_version_check_url
                </label>
                <Input
                  value={mcpVersionCheckUrl}
                  onChange={(e) =>
                    setConfigValue(['advanced', 'mcp_version_check_url'], e.target.value)
                  }
                  className="h-9 font-mono text-sm bg-[var(--bg-surface)]"
                />
              </div>
            </div>
          </div>
        </div>
      </AdvancedCollapsible>
    </SectionShell>
  )
}
