# 东北大学硕博论文工具包

适用于专业硕士、学术硕士、学术博士和专业博士。示例命令均从仓库根目录执行，路径和研究方向使用虚构示例。个人论文、范文、报告与个人 Skill 请留在本地。

## 运行环境和安全边界

- Python 3.10 及以上。四个 CLI 只导入标准库和同目录模块。请保留整个工具目录及规则文件。
- DOCX、SVG、PNG 和 Skill 生成无需其他程序。PDF 文本检查和筛选需将 Poppler 的 `pdftotext` 加入 PATH。可选的 `pdfinfo` 提供实际页数，`pdfimages` 辅助判断位图所在页。仅临时渲染 DOCX 时需要 LibreOffice。PDF 导出优先使用最终提交环境，字体与排版引擎改变可能导致分页不同。
- 只有校库检索工具发起网络请求。请在已获授权的网络内使用，遵守学校许可、访问频率、版权和个人信息要求。其余命令不调用网络服务。只处理可信来源的文档，外部渲染器和 PDF 解析器应保持更新，敏感材料建议在断网环境使用。
- 原稿只读。报告写入前检查输入冲突、重复输出、符号链接及原稿扩展名，允许替换已有普通报告。下载和复制使用新建模式，同名 PDF 会导致停止。报告和复制不是跨文件事务，异常时检查已生成的文件。
- 成功退出码为 0。体检发现 ERROR 时为 1，严格选项见下文。参数、输入输出或解析失败为 2。筛选得到 C 层或检索得到零条候选也可正常完成。

## 1. 论文格式与写作检查

```sh
python tools/neu-thesis-toolkit/neu_thesis_check.py workspace/sample.docx --degree prof-master --figures-dir workspace/figures --pdf workspace/sample.pdf --style-strict --strict --json-out workspace/audit.json --md-out workspace/audit.md
python tools/neu-thesis-toolkit/neu_thesis_check.py --docx workspace/sample.docx --degree acad-doctor --blind-review --style --style-whitelist ResNet-50,MyModelV2 --strict --strict-ai
python tools/neu-thesis-toolkit/neu_thesis_check.py workspace/sample.docx --render-pdf --header-style template --ref-style neu-sample
```

DOCX 用位置参数或 `--docx` 指定一次。默认检查 Word 包内的文字、样式、页眉页脚、图表和公式。未指定报告路径时在终端显示完整检查结果。JSON 的 summary 为三级计数，issues 数组逐项包含 severity、code、location 和 message，failed 指示本次门槛是否未通过。段号按正文顶层段落和表格计数，PDF 页号指文件物理页。

|学位参数|别名|封面及扉页差异|中文摘要字数 / 英文词数|
|---|---|---|---|
|prof-master（默认）|professional|硕士学位论文、专业学位类别|500–1200 / 200–700|
|acad-master|academic|硕士学位论文、学科门类|500–1200 / 200–700|
|acad-doctor|doctor|博士学位论文、学科门类|1000–3000 / 400–1500|
|prof-doctor|无|博士学位论文、专业学位类别|1000–3000 / 400–1500|

|参数|作用|
|---|---|
|--header-style 2026 或 template|默认 2026。学院明确沿用旧模板时才选择 template|
|--ref-style gb7714 或 neu-sample|默认 gb7714，分别按半角标点和校样中英文分流检查|
|--blind-review|检查身份字段、邮箱及可能泄露身份的后置部分|
|--figures-dir 目录|递归读取可编辑 SVG 与 PNG，优先按同名嵌入图片宽度、次按 `图X.Y` 图号匹配排版宽度估算|
|--pdf 文件 或 --render-pdf|互斥。读取已有 PDF 或用临时副本和独立 LibreOffice 配置渲染。Windows 找不到本地程序时尝试 WSL 内的 soffice，仍需本机 pdftotext。注意：WSL/Linux LibreOffice 若缺 libreoffice-math 可能将 OMML 公式渲染为空白，正式送审 PDF 务必由原生 Word/WPS 导出并目视抽检公式页|
|--style / --style-strict|可选学术文风与去技术报告化检查（默认关闭）。`--style` 输出 INFO 提示；`--style-strict` 升级为 WARN 且命中即返回 1，同时在 JSON 中输出 `style` 分区统计|
|--style-whitelist 词表|补充本学科模型或指标白名单（可重复或逗号分隔），避免自定义型号名被误计为实验数字|
|--json-out 文件、--md-out 文件|可单独或同时输出|
|--strict|有 WARN 也返回 1|
|--strict-ai|命中 AI_STYLE 即返回 1，记录仍保持 INFO。其他 INFO 不触发失败|

### 规则速查

规则取自仓库[格式规范整理](../../docs/neu-official-rules-2026.md)及本项目约定。数值集中在 [rules_neu_2026.json](rules_neu_2026.json)。摘要长度、写作特征、图像分辨率和筛选分数均为辅助提示。博士生还应逐项核对所在学院与当年博士学位要求。

|规则 ID|级别|检查内容|
|---|---|---|
|COVER、TITLE_CN、DEGREE|ERROR|学位封面、申请学位级别、学科专业名称、指导教师、学位差异字段|
|TITLE_EN|WARN|A Thesis in 或 A Dissertation in，以及 Supervisor:|
|DECLARATION、AUTHORIZATION|WARN|声明与版权授权书标识|
|STRUCTURE|ERROR|中文摘要、Abstract、目录、正文、参考文献、致谢的存在和顺序。插图和附表清单、主要符号表、缩略词表、术语表、附录和个人简历可选|
|ABSTRACT|INFO|按学位统计中文汉字和英文词数|
|KEY_CN、KEY_EN|WARN|关键词：甲；乙 和 Key words: example; method|
|PAGE_SIZE、PAGE_MARGIN|WARN|可读的分节设置中检查 A4 纵向、正文四边 25 mm 和独立封面节左右 30 mm|
|HEADER、HEADER_TITLE|ERROR / WARN|正文页眉章号章题或标题域，2026 模式拒绝旧校名前缀。核对固定页眉与本节章题、五号楷体和居中，template 允许左校名右章题|
|FOOTER、FOOTER_STYLE、PAGE_NUMBER|WARN|横线成对且统一、12 pt 居中、前置罗马页码、正文阿拉伯页码从 1 起|
|HEADING、HEADING_NUMBER|WARN|四级黑体 22、16、14、12 pt，首级居中其余居左，编号递增且末级无点|
|BODY_FONT|WARN|宋体和 Times New Roman、12 pt、首行 2 字符、固定 22 pt 或 1.5 倍行距|
|CAPTION_FORMAT、CAPTION_NUMBER|WARN|五号居中，图1.1 / Fig. 1.1 和表1.1 / Table 1.1，续表沿用前号，附录使用字母|
|CAPTION_POSITION、CAPTION_PAIR|WARN|图下表上相邻双语题注，编号须对应|
|TABLE_LINE、TABLE_FONT|WARN|顶底线 1.5 pt、栏目线 0.5–1 pt、无竖线与多余内部横线、表内不超过 10.5 pt|
|EQUATION_NUMBER、EQUATION_BRACKET|WARN|独立 OMML 公式按章连续编号，括号配对且全半角一致|
|SUPERSCRIPT|ERROR|正文及表中引文的数字、方括号和范围连接符整体上标|
|CITE_ORDER、REF_NUMBER|WARN / ERROR|首次引用与文末序号从 1 递增，异常范围及文末跳号报错|
|REF_MISSING、REF_UNUSED、REF_STYLE|ERROR / WARN|缺失所引文献报错，未引用及标点异常告警|
|PLACEHOLDER|ERROR|域错误、待填写、TODO、TBD、特殊占位符及损坏字符|
|CODE、TONE、FIRST_PERSON|WARN|路径、源文件名、下划线变量、绝对论断及“我们”。常用 T_1、L_max 等下标豁免|
|AI_STYLE|INFO|套话和空泛措辞。检测结果不能证明文本来源|
|BLIND、BLIND_END|ERROR / WARN|疑似身份字段或邮箱报错，致谢、简历与成果部分提醒|
|FIG_WIDTH|ERROR|Word 绘图宽度或独立 SVG 声明宽度超过 160 mm|
|SVG_SIZE、SVG_OUTLINE|WARN / INFO|按实际排版宽度换算字号，建议 6.0–10.5 pt。无可见文本需人工复核|
|PNG_LOW、PNG_DPI|ERROR / WARN|像素宽 × 25.4 ÷ 排版毫米数，低于 150 报错，150 至不足 200 告警|
|PDF_NUM|ERROR / WARN|印刷页码跳号或次序异常报错，页码无法提取时告警|
|PDF_TOC|WARN|仅从前置罗马区中有目录标识或引导点的页面解析目录（支持过长折行条目与无引导点全宽章行），与正文页码比对|
|PDF_BREAK、PDF_ABSTRACT、PDF_FORMULA_CHECK|WARN / INFO|孤题、图表或双语题注跨页风险，摘要页数提示，以及 LibreOffice 临时渲染 OMML 公式可见性提醒|
|STYLE_UNPARSED|INFO / WARN|（启用 `--style` 时）摘要、主要研究内容、终章或空本章小结缺失/无法解析，严格模式下绝不静默放行|
|STYLE_ABSTRACT、STYLE_CONCLUSION|INFO / WARN|（启用 `--style` 时）叙事区双口径数字超载、p 值/置信区间、连续升降串、测试通过项数及终章中文数词复述成绩|
|STYLE_DEFENSIVE、STYLE_TABLE_READOUT、STYLE_REPEAT_OR_LIST|INFO / WARN|（启用 `--style` 时）句号后“（注：…）”补丁括号、免责协议括号、逐格顺读相邻表格同行小数、跨区重复成绩单及绪论基线清单|

**人工复核重点**

- 仅识别常见 WordprocessingML、可见文字编号、直接格式和基础样式继承。未刷新域、自动列表、主题字体、合并单元格、复杂浮动对象、文本框、页眉单双页分支及多级样式可能误报或漏报。公式居右、表头重复、签字位与最终页眉位置需目视检查。
- SVG 按 viewBox、长度单位、内联字号及嵌套 scale、matrix、rotate 换算。无同名宽度时使用 SVG 自身宽度，缺少绝对宽度时以 viewBox 宽度按 96 px/in 估计，独立 PNG 按 160 mm 估计。Word 重命名媒体后请人工确认对应关系。外部 CSS、复用字形、转轮廓文字、裁剪和复杂变换仍需复核。
- PDF 依赖文本层、换页符及最后一行页码，不能推断所有矢量图与表格的真实边界。扫描件、跨行题目、页眉重复章名及复杂目录应人工核对。盲审另查属性、修订、批注、截图、致谢与成果署名。

## 2. 校库检索与按授权下载

```sh
python tools/neu-thesis-toolkit/neu_portal_search.py --check-connectivity
python tools/neu-thesis-toolkit/neu_portal_search.py --query 示例 --query 方法 --degree master --college 示例学院 --min-year 2023 --pages 2 --fetch-details --max-details 25 --json-out workspace/candidates.json --md-out workspace/candidates.md
python tools/neu-thesis-toolkit/neu_portal_search.py --award doctor --pages 1
python tools/neu-thesis-toolkit/neu_portal_search.py --from-json workspace/candidates.json --download-dir workspace/papers --max-download 3
```

|参数|说明|
|---|---|
|--base-url、--check-connectivity|默认 http://210.30.206.190/ 。探测只取首页和表单，不能证明全文可读|
|--use-system-proxy|默认禁用系统代理并直连。无法连接时检查校园网、OpenVPN、路由和代理|
|--query、--award master 或 doctor|关键词可重复。获奖通道对校优秀硕士或博士学位论文做双层编码，以 awardname 检索。两者同时指定时合并去重|
|--pages、--delay|每项默认 2 页，后续按 20 条偏移。请求间隔默认 1.2 秒，最少 0.5 秒|
|--degree master、doctor 或 all，--min-year、--college|默认全部学位，年份含下限，院系按子串匹配。条件所需信息缺失时可能自动获取详情，仍未知则不入选|
|--fetch-details、--max-details|主动读取详情，默认最多读取 30 条详情。达到上限后剩余记录仅能使用列表字段|
|--redact-personal、--no-redact-personal|默认省略导师，按需显式保留。作者字段不导出，题名、关键词和摘要中的潜在身份信息需手动复核|
|--json-out、--md-out|默认 candidates.json 与 candidates.md。JSON 的 candidates 数组保留记录标识及可用元数据，不持久化签名下载地址|
|--from-json|读取已人工筛选的候选数组或含 candidates 的报告。与新查询互斥。默认在清单旁写 downloaded.json 和 downloaded.md|
|--download-dir、--max-download|仅显式给出目录时下载。默认最多 12 篇，硬上限 30，仍受详情上限和访问许可约束|

工具按给定表单协议维护临时 Cookie、提取 csrf_token、提交检索和详情查询，仅访问相同来源，遇到已识别的登录或验证码页面停止。下载检查 %PDF 文件头与明显 HTML 响应，不能代替文件安全审查。默认站点使用 HTTP，请勿提交密码或保密关键词。站点页面变化可能导致空结果或字段缺失。本仓库测试仅模拟请求，不验证线上可用性。严禁绕过认证、分享签名链接或再分发受限原文。

## 3. 本地 PDF 分层初筛

```sh
python tools/neu-thesis-toolkit/exemplar_screener.py --pdf-dir workspace/papers --degree auto --profile engineering --json-out workspace/screening_report.json --md-out workspace/screening_report.md --copy-to workspace/curated
```

必填 --pdf-dir 只扫描指定目录的直接子文件。--degree auto（默认）、master 或 doctor 决定评分口径，不过滤论文。无法识别学位时按硕士估算。--profile engineering（默认）检查消融实验与编号公式；经管、文法或纯设计类论文可使用 `--profile general` 免除此两项扣分。--json-out 和 --md-out 默认写当前目录的 screening_report.json 和 screening_report.md。默认不移动或复制，显式 --copy-to 创建三层子目录和 INDEX.md。

JSON 的 results 数组按层级与分数排列。每篇记录文件名、字节数、页数、学位标记、目录错误、摘要汉字数、英文关键词格式、章名与章数、图表双语数量和配对率、编号公式数、参考文献最大序号、消融及系统章标记、页眉抽样、**中文摘要与终章抽取状态（`ok` / `empty` / `title_only` / `suspect_polluted`）及双口径数字密度**、扣分和红线。配对率按相同章号与序号的中英文题注匹配数除以中文题注数，无中文题注时为空。

|维度|从 100 分扣除的项目|
|---|---|
|完整性 25|断链扣 15，页数不在硕士 65–130 或博士 110–240 扣 10|
|双语题注 25|图、表分别评估。未识别中文或配对率 70% 至不足 85% 各扣 5，低于 70% 分别扣 13、12|
|摘要关键词 15|中文摘要不在硕士 600–1100 或博士 1000–2500 字扣 10，英文关键词失范扣 5|
|结构 20|章数不在 5–8 扣 12，无消融标记扣 4，专硕无系统实现章扣 4|
|文献公式 15|参考文献最大序号低于硕士 45 或博士 100 扣 12，未识别编号公式扣 3|

无红线且至少 80 分进入 A_精选标杆候选，60–79 分进入 B_专项参考。低于 60 分或任一红线进入 C_反面教材与淘汰。红线包括域断链、图或表配对率低于 70%、摘要缺失或超出硕士 300–1400 / 博士 600–3500 字、英文关键词使用逗号或混用中文标点、少于两章、无编号文献、页数低于硕士 40 / 博士 65、无文本层。仅有图片的扫描件需人工复核。学科差异、提取错误和样本偏差均会影响分数，尤其是非实验类研究。请自行审阅视觉质量、研究价值与学术诚信。

## 4. 生成个人领域 Skill

```sh
python tools/neu-thesis-toolkit/skill_scaffold.py --skill-name neu-example --topic 某研究方法 --degree acad-master --discipline 示例学院 --keywords 示例 方法 --screening-json workspace/screening_report.json --out-dir local-skills
```

--skill-name、--topic、--degree、--discipline、--keywords 必填。名称只允许小写字母、数字和分词短横线，最长 64 字符。学位同体检工具。关键词可分词或用引号括起。--screening-json 可省略，未提供时生成待填写的分布表。--out-dir 默认 local-skills。已有目录默认拒绝写入，--force 只替换以下四个文件，保留无关内容。使用前备份手工修改。

- SKILL.md 包含元信息、适用场景、实页对读要求与和 neu-thesis-polish、neu-thesis-format-check 的协作步骤。
- references/exemplar-profile.md 汇总 A 层的页数、章数、章名类型、图表与文献规模、有效样本的摘要/终章数字密度中位数（自动剔除抽取残缺样本并提示复核）、页眉，以及 C 层红线。
- references/domain-style-guide.md 预置三栏口径区分表、一页研究对应表、叙事区与实验区分离规则、章名公式、术语表与去报告化改写模板。
- references/figure-table-blueprint.md 用于细化插图和实验主表规范及润色前后逐格零差异核对要求。

生成器不读取原论文 PDF，也不复制论文正文。仅使用经核准的本地筛选报告，按样本归纳规律。不得公开个人材料或粘贴受版权保护的长段文字。

## 离线测试

测试环境另需 pytest。运行以下命令，校库、Poppler 和 LibreOffice 调用均使用模拟数据。

```sh
python -m pytest tests/unit -q
```
