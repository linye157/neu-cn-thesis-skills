# 东北大学校内学位论文系统合规检索指南

本指南说明如何通过 `tools/neu-thesis-toolkit/neu_portal_search.py` 在合法授权环境下检索东北大学校内学位论文库，以及离线/无法连通校园网时的替代路径。

---

## 一、访问前提与网络拓扑排查

- **系统入口**：东北大学学位论文系统（校内默认地址 `http://210.30.206.190/`）。
- **合法权限**：须身处东北大学校园网内，或已在个人电脑正常连接学校官方 OpenVPN / 校内 VPN。
- **高频坑点：本机代理软件拦截校内 IP**
  - 许多同学电脑同时开启了系统代理（如 `127.0.0.1:7890` / `1081` 等 Clash / Mihomo / v2ray 代理），导致浏览器或脚本请求 `210.30.206.190` 时被转发至代理出口而超时或返回空白页。
  - `neu_portal_search.py` 默认使用 `ProxyHandler({})` **主动绕过本机系统代理**，直接经由 OpenVPN / 校园网路由访问校内地址；如果你的网络环境确需走系统代理，可加 `--use-system-proxy`。
- **先测连通性**：
  ```powershell
  python tools/neu-thesis-toolkit/neu_portal_search.py --check-connectivity
  ```

---

## 二、常用合规检索命令示例

### 1. 检索本校获奖优秀学位论文（优先参考高分样板）
```powershell
# 校优秀硕士学位论文
python tools/neu-thesis-toolkit/neu_portal_search.py `
  --award master --pages 2 `
  --json-out workspace/award_master.json --md-out workspace/award_master.md

# 校优秀博士学位论文
python tools/neu-thesis-toolkit/neu_portal_search.py `
  --award doctor --pages 2 `
  --json-out workspace/award_doctor.json --md-out workspace/award_doctor.md
```

### 2. 按个人研究方向多关键词组合检索并拉取详情元数据
```powershell
python tools/neu-thesis-toolkit/neu_portal_search.py `
  --query "<技术方向关键词1>" `
  --query "<应用领域关键词2>" `
  --query "<核心方法关键词3>" `
  --degree master `
  --min-year 2023 `
  --pages 2 `
  --fetch-details --max-details 25 `
  --college "<可选：所在学院关键词>" `
  --delay 1.2 `
  --json-out workspace/candidates.json `
  --md-out workspace/candidates.md
```

### 3. 人工筛定清单后，小批量下载至本地忽略目录
先审阅 `workspace/candidates.md`，确认确实高度相关的 10–15 篇（避免无差别大批量抓取），再下载：
```powershell
python tools/neu-thesis-toolkit/neu_portal_search.py `
  --from-json workspace/candidates.json `
  --download-dir workspace/exemplars_raw `
  --max-download 12 `
  --delay 1.5
```

---

## 三、合规边界与异常处理

1. **绝不绕过验证码与商业数据库反爬**：
   - 知网（CNKI）等商业数据库在高频或自动化访问时会触发滑块/图形验证码。本工具与本技能**严禁尝试破解、绕过或自动化点选任何验证码**。
   - 若需要补充知网优秀学位论文，请由你本人在浏览器中通过学校图书馆正规入口手动检索并下载至 `workspace/exemplars_raw/`，随后直接运行离线筛选器 `exemplar_screener.py` 即可！
2. **尊重校内服务器带宽**：
   - 保持 `--delay >= 1.0` 秒，单次下载不超过 10–15 篇。
3. **仅限个人学习，严禁公开发布 PDF**：
   - 下载目录 `workspace/` 与 `*.pdf` 已列入仓库 `.gitignore`，切勿将其推送至任何公开平台。
