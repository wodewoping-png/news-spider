# Daily News Spider

一个可在 GitHub Actions 中每天定时运行的 Python 网页新闻抓取项目。它会读取 Excel 信息源清单，优先发现 RSS / Atom；如果没有可用 RSS，则调用对应来源的 scraper 模块。

当前默认输入文件是 `sources.xlsx`。本目录里的原始表格 `news web.xlsx` 已复制为 `sources.xlsx`，后续只维护 `sources.xlsx` 即可。

`sources.xlsx` 已合并 `else/news-search-main` 和 `sources II.xlsx` 中的网页渠道，并加入通过人工审核的部委通知公告渠道。因公众号、无法访问、需订阅、需账号登录或空链接而标记的来源仍默认跳过。

## 未分类新闻与标准动态

- [未分类新闻日表](data/raw/)每天一个文件，例如 `articles-2026-12-15.csv`。标题、正文、原文链接、来源、发布日期、抓取时间和正文状态保存在同一张表。按北京时间的发布日期归档；缺失时依次使用链接中的日期、抓取日期。
- 日抓取、补抓和本地导入在AI分类前同步写入，按规范化链接去重，沿用正文质量优先规则。补抓回填对应日期，可通过“Rebuild unclassified news”手动重建。
- [国家标准总表](data/standards/标准动态.csv)每日抓取后按发布日期同步生成[月表](data/standards/monthly/)及[周表](data/standards/weekly/)。每周六至周五，以周五的ISO年和周编号命名，文件名附起止日期。只为有标准发布的周期建表。历史更正同步回填，保留首次记录日期。

## 采集字段

每篇新闻保存到 `data/articles.jsonl`，并同步导出带名义运行日期的 CSV，例如 `data/articles-2026-05-27.csv`。每次运行还会生成 `logs/channel-health.json`，记录各渠道的候选数、新增数、正文可用数和健康状态：

- `title`: 新闻标题
- `published_at`: 发布日期
- `content`: 正文内容

如配置 `ZAI_API_KEY`，程序还会调用智谱 Z.AI，依据从 `行业图景.xmind` 整理出的 75 个末级领域语义定义自动分类新闻，并写入完整行业路径、多标签置信度和判断依据。配置方法、补分类命令和输出字段见 [`INDUSTRY_CLASSIFICATION.md`](INDUSTRY_CLASSIFICATION.md)。未配置密钥或 API 暂时失败不会影响新闻抓取。
- `url`: 原文 URL
- `source_name`: 来源名称
- `domain`: 主干领域
- `sub_domain`: 细分领域
- `crawled_at`: 抓取时间，UTC ISO 格式

## 更新 sources.xlsx

Excel 表头必须包含：

`网站/来源`、`媒体类型`、`主干领域`、`细分领域`、`更新频率`、`内容简介`、`备注`、`链接`

跳过规则：

- `备注` 包含 `公众号`
- `备注` 包含 `无法访问`
- `备注` 包含 `需邮箱订阅` 或 `邮箱订阅`
- `备注` 包含 `不适合`
- `链接` 为空

这些来源不会抓取，但会写入日志，例如 `logs/daily-news.log`。

### The Information 订阅 RSS 与回退

The Information 的本地任务和 GitHub 普通日任务均优先使用付费订阅源
`/subscriber_feed`。需要同时配置 `THE_INFORMATION_RSS_USERNAME` 和
`THE_INFORMATION_RSS_PASSWORD`；本地任务读取本机环境变量，GitHub Actions 读取同名
Secrets。本地发布脚本不再强制公开模式。

普通 GitHub Runner 每天都会尝试该渠道。只要结果不是健康/空闲的
`rss_authenticated`，就会自动在 macOS Runner 再试一次。macOS 仍失败时会写入 Actions
摘要、上传诊断日志并发送钉钉告警，但不会让其他渠道的每日任务失败。

订阅源不可用时，抓取器仍可保留官方公开 `/feed` 的摘要作为降级数据；直接请求被
Cloudflare 拒绝时会通过 Feedly 的标准公开阅读器接口读取同一公开 Feed。公开摘要会如实
保存为 `content_status=incomplete` 和 `content_policy=public_rss_summary`，不会冒充全文。

本地发布脚本固定抓取前一自然日，并把经过来源、日期、摘要策略和校验和验证的日分片提交到
`the-information-inbox` 分支；它不直接修改 `main` 的总库或当日 CSV：

```powershell
.\tools\publish_local_the_information.ps1
```

第一次启用时，可注册每天北京时间 07:15 执行的 Windows 计划任务：

```powershell
.\tools\register_the_information_task.ps1 -DailyAt "07:15"
```

如需保留本地分片缺失检查，在 GitHub 仓库 Variables 中将
`THE_INFORMATION_LOCAL_ENABLED` 设为 `true`。该变量只控制每天 10:30 的本地分片检查，
不再导致 GitHub 普通日任务跳过 The Information。

`ingest-local-the-information.yml` 在 inbox 分支更新后立即运行，并与每日主任务共用
`news-spider-data-main` 并发锁。无论本地抓取先运行还是 GitHub 主任务先运行，最终都会按
规范化原文 URL 合并到 `data/articles.jsonl`、更新对应的 `articles-YYYY-MM-DD.csv`。重复
上传同一分片不会生成重复文章；已有经过验证的完整正文不会被公开摘要降级覆盖。

工作流每天北京时间 10:30 还会检查前一日 Manifest。未收到本地分片时才发送钉钉告警；
“公开 Feed 读取成功但当天确实零篇”由 Manifest 明确记录，不会被误判为本地任务漏跑。
历史日期可用：

```powershell
.\tools\publish_local_the_information.ps1 -TargetDate "2026-09-04"
```

日分片不得包含认证凭据。使用订阅源全文时，应确认仓库的数据可见性和内容保存策略符合
订阅条款；公开摘要模式仍可用于降级诊断。

### RIOnews 渠道输入

中国能源网、电池网、我爱电车网和国际能源网已停止直接抓取网页，改为读取 RIOnews API
生成的每日 Excel。GitHub Actions 运行前会使用 `RIO_USERNAME`、`RIO_PASSWORD` Secrets
及可选的 `RIO_BASE_URL`、`RIO_SYSTEM_TYPE`、`RIO_DAYS` Variables 准备临时数据，再交给统一渠道运维流程。
本地配置、文件命名和 API 参数见 [`RIONEWS_SETUP.md`](RIONEWS_SETUP.md)。

## 本地运行

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m src.channel_ops cycle --sources sources.xlsx
```

常用参数：

```powershell
python -m src.main --sources "news web.xlsx" --limit-per-source 10 --sleep 2
```

`--limit-per-source` 是日期过滤后的最终篇数上限；`--candidate-limit`（默认 100）控制过滤前最多检查多少个列表/RSS 候选。默认任务在北京时间凌晨 6 点前启动时仍归属前一个名义运行日，避免 GitHub Actions 延迟跨午夜造成日期跳过或重复。

正文没有固定截断上限。每篇文章同时使用渠道 DOM 规则、JSON-LD `articleBody` 和
Trafilatura 高召回全文算法提取，并保留完整性更高的结果。500 字符仅作为“短正文”观察线，
不再代表全文合格。程序会单独识别付费墙、登录墙、RSS 摘要和末尾省略；未通过全文检查的
文章会标记 `content_status=incomplete` 并触发渠道质量告警。重跑同一日期时会重新访问未验证
为全文的记录，优先用已验证全文原位更新 JSONL，避免重复文章。

默认会遵守 robots.txt，并设置 User-Agent、超时、重试和请求间隔。若确需调试 robots 规则，可临时使用：

```powershell
python -m src.main --ignore-robots
```

## GitHub Actions 运行

workflow 文件位于 `.github/workflows/daily-news.yml`。

- 每天 UTC 22:00 自动运行一次，约等于次日北京时间 06:00，并抓取完整的前一自然日。
- 支持在 GitHub 页面手动点击 `workflow_dispatch` 运行。
- 运行后会上传 `data/` 和 `logs/` 为 artifact。
- 如果 `data/` 或 `logs/` 有变化，会自动提交回仓库。
- 每次运行后会把统一渠道运维报告写入 GitHub Actions 的任务摘要。

首次放入 GitHub 仓库后，请确认仓库 `Settings -> Actions -> General -> Workflow permissions` 允许 `Read and write permissions`。

## 抓取逻辑

1. 读取 `sources.xlsx`。
2. 根据备注和链接判断是否跳过。
3. 访问来源页面，查找 `<link type="application/rss+xml">`、Atom/RSS alternate 链接。
4. 如果 `备注` 中写有 `RSS: https://...`，优先使用该指定 RSS；这用于承接 `news-search-main` 中已有的 RSS / Google News RSS 配置。
5. 继续尝试常见 RSS 路径：`/feed`、`/rss`、`/atom.xml`、`/feed.xml`、`/rss.xml`、`/index.xml`。
6. RSS 可用时先扫描候选，再按目标发布日期过滤，最后执行每渠道篇数上限。
7. RSS 不可用时，调用 `src/scrapers/` 中对应来源 scraper；列表抓取同样先按日期过滤再限量。
8. 对 URL 的协议、`www`、末尾斜杠和常见跟踪参数做标准化后去重。
9. 正文提取会比较页面正文节点、列表/表格/引用内容、JSON-LD `articleBody` 与全文抽取算法结果，保留完整性最高的正文；重跑时可升级已有不完整正文。
10. 输出 `data/articles.jsonl`、带名义运行日期的 CSV 和 `logs/channel-health.json`；日更渠道零产出或存在未验证全文会明确标记为 zero/degraded，周刊、月刊当天无更新则标记为 idle。
11. 根据完整文章库更新每日渠道统计和总体统计，并相对最近 7 天基线检查归零、连续两天为零、突增、骤降、重复和正文质量异常。

## 自主审查与每日统计

`src.channel_ops` 是统一渠道运维入口。每日周期按“处理已确认缺口 → 抓取 → 审查 →
归并运维状态 → 钉钉状态变化通知”执行。单渠道失败只进入事件台账和恢复队列，不会停止
其他渠道；重复归并同一次抓取不会重复计数或重复发送通知。

输出文件：

- `logs/channel-operations.jsonl`：追加式运行事件，一次渠道抓取尝试一行，记录时间、目标日期、状态、错误类型、原因、候选数、正文访问数和产出数。
- `logs/channel-operations.csv`：每个渠道一行的当前运维状态表，包含最近成功时间、连续异常次数、全文/不完整正文数、正文最小/中位/最大字符数、短正文数、待补日期数和下一步动作。
- `logs/channel-ops-state.json`：统一管理程序使用的幂等状态，不应手工修改。
- `logs/channel-ops-report.json` / `.md`：机器可读与人工可读的渠道运维总览；Markdown 会写入 GitHub Actions 任务摘要。
- `logs/channel-daily-stats.csv`：每个渠道每天一行，包含收集量、唯一文章数、全文可用率、不完整正文数、正文最小/中位/最大字符数、短正文数、前次收集量、7 日中位数、变化倍数、连续为零天数和异常原因。
- `logs/channel-daily-volume.csv`：便于直接观察的宽表，每行一个日期、每列一个渠道，单元格为当天文章数；无法确认历史状态的位置保留为空。
- `logs/source-daily-counts.csv`：参照公众号项目的逐渠道长表，每天每个已纳入监控的渠道一行，列出星期、开始追踪日期、收录篇数、抓取状态和异常原因。`article_count` 是仓库收录量，并非网站的实际发文总量；`0` 表示已运行但没有收录，空白且 `not_run/unverified` 表示缺少该渠道当天的运行记录，`historical/partial_archive` 表示仅有部分归档文章，不能视为完成抓取。每天随新闻抓取自动更新，补抓后也会重新计算历史日期。
- `logs/daily-collection-summary.csv`：每天一行，包含整体文章量、有产出渠道数、零产出渠道数、失败渠道数和整体异常。
- `logs/audit-report.json`：便于其他程序读取的本次异常清单。
- `logs/audit-report.md`：便于人工阅读的本次中文审查报告，并会显示在 GitHub Actions 任务摘要中。
- `logs/recovery-queue.json`：按渠道和缺失日期保存告警、异常原因、人工确认及自动补抓状态。

完整的运维架构、状态口径、异常确认、修复验证和历史补抓操作见
[`CHANNEL_OPERATIONS.md`](CHANNEL_OPERATIONS.md)。原有 `src.recovery` 和
`src.notifications` 命令仍兼容，但日常维护统一使用 `src.channel_ops`。

人工审查和修复记录维护在 `channel-maintenance-pv-fixed.xlsx`。其中“定义与优先级”工作表
明确区分 `zero`（当日应有产出但为 0）与 `idle`（按频率当日不要求产出），并记录 P0—P3
的触发条件、分析时限及其是否直接代表当前采集故障。

钉钉群机器人推送已经接入每日抓取和人工补抓工作流。Webhook、加签密钥及安全关键词的
配置步骤见 [`DINGTALK_SETUP.md`](DINGTALK_SETUP.md)；未配置凭据时会自动跳过推送。

默认判定口径：

- 日更渠道从有产出降为 0：立即标记严重异常；连续 2 天为 0：再次升级提示。
- 单渠道达到最近 7 日中位数的 2 倍且至少增加 5 篇：标记突增。
- 整体达到最近 7 日中位数的 2 倍且至少增加 20 篇：标记整体突增。
- 单渠道降至 7 日中位数的 35% 以下且至少减少 3 篇：标记骤降。
- 正文少于 500 字仅计入短正文统计；存在未验证全文、全文可用率低于 70%，或重复文章占比达到 20%：标记质量异常。
- 周刊、月刊等低频渠道无更新只记为 `idle`，不按日更归零报警。

首次启用时会从 `data/articles.jsonl` 回填已有日期的实际收集量，用来尽快形成基线；完整的零产出历史会从启用审查后的每日记录开始积累。

## 新增一个网站 scraper

每个来源建议一个独立模块。示例：

```python
# src/scrapers/example_site.py
from __future__ import annotations

from .generic import GenericListingScraper


class ExampleSiteScraper(GenericListingScraper):
    link_selectors = (
        "article h2 a[href]",
        ".news-list a[href]",
    )
```

然后在 `src/scrapers/__init__.py` 注册：

```python
from .example_site import ExampleSiteScraper

SCRAPER_REGISTRY = {
    "example site": ExampleSiteScraper,
}
```

如果网页是动态加载：

1. 先打开浏览器开发者工具，查看 Network / Fetch/XHR。
2. 找到返回文章列表的接口 URL、分页参数、返回字段。
3. 在独立 scraper 中请求该接口。
4. 如果无法确定接口，请在 scraper 中记录 `TODO` 日志，说明需要人工提供列表接口、文章链接 CSS 选择器或 HTML 样例。

## 已实现的示例 scraper

已为表格中的前几个网页新闻源准备独立模块：

- `electrive`: `src/scrapers/electrive.py`
- `Batteries International`: `src/scrapers/batteries_international.py`
- `Volta Foundation`: `src/scrapers/volta.py`
- `Battery Tech Online`: `src/scrapers/batterytechonline.py`
- `Supply Chain Digital`: `src/scrapers/supply_chain_digital.py`
- `Electrek`: `src/scrapers/electrek.py`
- `pv magazine`: `src/scrapers/pv_magazine.py`
- `pv magazine C&I PV`: `src/scrapers/pv_magazine.py`（仅抓取 chronological article feed，并跟随分页）
- `Batteries News`: `src/scrapers/batteries_news.py`（仅抓取首页 Latest 与 Load More 分页）

`Batteries News` 的文章有时晚于标注的发布日期才出现在 Latest。每日抓取完成后，`src/batteries_news_recovery.py` 仅检查首页近 31 天中尚未归档的链接，并按原始发布日期补抓到对应的历史日 CSV 与 JSONL；站点没有新文章时保留零产出，不把旧文改记为当天新闻。首次部署由独立恢复工作流立即复查，之后由每日任务持续回看。
- `Interesting Engineering`: `src/scrapers/interesting_engineering.py`（归档分页 + 官方公开 RSS 全文；不绕过订阅墙）
- `科学网新闻`: `src/scrapers/science_net.py`
- `新华网科技`: `src/scrapers/xinhua_tech.py`
- `H2 View`、`国际太阳能光伏网`、中国新能源系列入口：`src/scrapers/multi_page.py`
- `光伏测试网`: `src/scrapers/testpv.py`
- `索比光伏`: `src/scrapers/solarbe.py`
- `国际能源网`、`中国能源网`、`我爱电车网`、`电池网`: `src/scrapers/rionews.py`（RIOnews 每日 Excel/API）
- `北极星储能网`: `src/scrapers/bjx_storage.py`
- `INSIDEEVs`: `src/scrapers/insideevs.py`
- `EnergyTrend储能`: `src/scrapers/energytrend.py`（官方 RSS，仅保留 `/news/` 新闻）
- `NE时代`: `src/scrapers/ne_time.py`
- `X-MOL`: `src/scrapers/xmol.py`（当前需账号登录，默认跳过）
- 国家能源局、工信部、科技部、自然资源部、交通运输部、商务部、应急管理部、国家数据局、市场监管总局的通知公告：`src/scrapers/government_announcements.py`（固定 HTTPS/同域路径；自然资源部仅元数据；不下载附件、图片或政策解读）

这些模块先使用来源页面的文章链接选择器，再进入详情页使用通用正文解析器。对 WordPress 或公开 RSS 支持良好的网站，运行时通常会优先走 RSS。

## 从 sources II.xlsx 补充的渠道

已排除搜狗微信公众号检索入口，并为其余网站逐站配置抓取流程：

- 光伏测试网只读取 Discuz 门户文章，过滤论坛链接。
- 索比光伏读取“光伏要闻”，只保留按日期组织的详情页。
- 国际能源网、中国能源网、我爱电车网和电池网改由 RIOnews API/每日 Excel 导入，并按发布媒体前缀精确映射。
- 北极星储能网聚合要闻、独家和市场三个栏目。
- INSIDEEVs 优先使用官方 News RSS，网页列表只作为回退。
- EnergyTrend储能使用 `https://www.energytrend.cn/rss.xml`，限定 `/news/` 新闻页，排除价格和研究栏目。
- NE时代只读取 `/web/article/{id}` 文章路由。
- X-MOL 在公开入口跳转登录页时记录受限并跳过，不尝试绕过登录。

## 从 news-search-main 补充的渠道

已从 `else/news-search-main/news-search-main/carbon_spider/configs/sites.yaml` 补入缺失渠道，包括 ESS News、Ammonia Energy Association、H2 View、Hydrogen Tech World、BloombergNEF Press、网易知光谷、中国核电信息网、中国电力新闻网、科学网新闻、新华网科技、国际太阳能光伏网、Renewables Now 等。对于同一品牌但抓取入口不同的来源，例如 `pv magazine C&I PV`、`MIT Technology Review Climate`、`索比光伏-综合新闻`、`中国新能源网-新闻`，保留为独立行，便于后续按频道维护 scraper。

## 当前需要人工确认的来源

`新能源网` 与 `中国新能源网-新闻` 的原 `china-nengyuan.com` 栏目地址目前返回伪 404 页面；`全球风电网` 的列表仍可打开，但文章链接指向的主站详情页也已失效。在确认新的等价栏目地址前，健康报告会将它们显示为零产出。不要将仍可访问的 `wp.china-nengyuan.com` 风电技术列表冒充为另外两个不同频道。

根据 `sources.xlsx` 备注，以下来源默认跳过：

- `Battery Council International`: 备注为需邮箱订阅
- `中粉固态电池`、`起点钠电`、`能源学人`、`钙钛矿工厂`、`钙钛矿学习xx平台`、`地热能在线`: 备注为公众号
- `ESPLAZA长时储能网`: 备注为公众号+网站，默认按备注跳过；如需抓取网站内容，可从备注中移除“公众号”
- `风电世界`: 链接为空
- `全球风电网`、`新能源网`、`中国新能源网-新闻`: 现有入口无法访问
- `X-MOL`: 需账号登录，未配置授权凭据时跳过

以下来源可以先由通用 RSS / 通用列表 scraper 尝试；如果日志出现 `TODO scraper needed`，需要人工补充列表页 CSS 选择器、文章页 HTML 样例或动态接口信息：

- `scitechdaily`
- `perovskite-info`
- `索比光伏`
- `4C Offshore`
- `全球风电网`
- `新能源网`
- `the information`
- `MIT Technology Review`
- `Informationsdienst Wissenschaft-idw`


### 普通新闻周报：抓取日与发布日期

`data/articles-YYYY-MM-DD.csv` 保持按抓取文件日期归档。周报
`data/weekly/articles_week_YYYY-Www_起始日_结束日.csv` 按北京时间的发布日期汇总（周六至周五），
读取同范围及周五次日的抓取文件，先按发布日期筛选再去重。周报保留
`published_at_original` 以供追溯；无法识别的日期不冒充为抓取日，单列到清单。

同名 JSON 记录逐日条数、待到文件及 CSV 的 SHA-256。缺文件时仅更新 `pending` 清单，
不以不完整结果覆盖现有 CSV；周日自动补查一次。周报明细不依赖模型。
