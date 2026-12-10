# 网站终端与电子书部署

## Entertainment 插件市场与头像

更新前后端后，在后端实际 Python 环境执行 `python manage.py migrate`，应用 `users.0012_user_avatar`、`plugins.0001_initial`、`plugins.0002_builtin_tools`。启动时会有计时器、奇门遁甲、计算器、书法和篆刻学习等内置插件。已有高级用户权限继续限制摄像头与终端，安装插件不提升权限。没有额外数据库服务或 npm/Python 依赖需要安装。

Entertainment 是新增英文菜单，学习页面的课程进度、笔记、手写练习与印稿设置按账号保存在当前浏览器，不跨设备同步。插件安装记录、发布信息存数据库，可跨设备使用。用户可发布 HTTP/HTTPS 网页工具入口，支持草稿、编辑和下架；网页工具在新标签打开，不上传执行后端脚本。管理员可在 Django 后台管理市场内容。只更新前端而没有同步后端，会导致新菜单排序保存或插件接口不可用。

头像通过 `/api/users/avatar/` 上传/删除，通过 `/api/users/avatar/<id>/` 获取。只允许当前登录账号改自己的头像，上传要求有效的静态 JPEG、PNG、WebP，最大 3 MB、1200 万像素。后端转为最长边 512 像素的 PNG 并去除原始元数据。文件保存在 `AVATAR_ROOT`，默认 `media/avatars/`；数据库仅记录文件名。应保持目录可写，备份数据库时一起备份头像和其他媒体目录。

Docker Compose 已补入 `avatars_data:/app/media/avatars` 持久卷。升级时保留已有数据库和媒体卷，执行 `docker compose up -d --build`，不要删除数据卷。其他容器部署方式也须持久挂载头像目录。插件和头像使用既有 `/api/` 转发，不要另建直接公开整个 `media` 目录的 Nginx alias。

新增独立 Django app：`terminal` 和 `ebooks`。前端入口分别在 **Tools → 服务器终端**、**Media Hub → 电子书**；旧的菜单排序会自动补上新入口。

## 更新部署

后端使用实际运行 Daphne 的 Python 环境：

```sh
python -m pip install -r requirements.txt
python manage.py migrate
```

前端安装依赖并重新构建，将整个 `dist` 同步到服务器（包括 `pdfjs/` 和 PDF worker）：

```sh
npm ci
npm run build
```

重启后端，同步根目录 Nginx 配置并检查、重载。示例代理端口是 8084，须与实际 Daphne 端口一致。终端新增 `/terminal/ws/` 的 WebSocket 代理；上传限制设置为 55 MB，配合默认 50 MB 电子书限制。HTTPS 页面使用 WSS。

## 终端握手返回 HTTP 200

`Unexpected response code: 200` 表示请求没有升级为 WebSocket。若响应内容是前端 HTML，通常是 `/terminal/ws/` 落入了 SPA 的 `index.html` 回退，应修复代理而非修改用户权限。

前端仓库的 `MyWebsite/nginx.conf` 使用 **8083**；外层工作区的 `nginx.conf` 示例使用 **8084**；Docker Compose 使用 **8088**。HTTP 和 WebSocket 代理都应指向实际 Daphne 端口。终端 HTTP 接口走 `/api/terminal/`，WebSocket 走 `/terminal/ws/`。

在树莓派运行 `sudo nginx -T`，找到处理当前 IP/域名的生效 `server`，同步前端仓库模板中的 `location = /terminal/ws/` 规则。该规则应使用 HTTP/1.1，传递 `Upgrade`、`Connection` 和原始 `Host` 头；`proxy_pass http://127.0.0.1:8083;` 的端口后不要加 `/`，以保留后端路径。后端应使用 Daphne 的 `MyWebsiteBackend.asgi:application`，不能使用仅支持 HTTP 的 WSGI 服务。

修改配置后执行 `sudo nginx -t && sudo systemctl reload nginx`，刷新网页重新连接，在浏览器 Network → WS 确认成功响应为 `101 Switching Protocols`。只更新前端 dist 不会更新 Nginx 配置。

## 用户等级、摄像头与终端权限

**摄像头与终端统一由数据库 `users_user.is_advanced` 字段控制。** `1` 为高级用户，`0` 为普通用户，默认普通用户。旧的 `TERMINAL_ALLOWED_USERS` 环境变量不再用于授权。迁移 `0011` 将已有 `can_use_terminal` 字段重命名并保留值：此前有终端权限的账号将成为高级用户，也可使用摄像头。无需自动创建或按用户名默认提权。终端保留登录、CSRF、Origin、会话和一次性连接令牌校验；摄像头状态和视频流均检查高级用户权限。

Windows / Linux / 树莓派均可在后端目录、实际运行服务的 Python 环境中执行：

```sh
python manage.py migrate
python manage.py set_user_level admin advanced
```

撤销权限：

```sh
python manage.py set_user_level admin normal
```

也可以登录 Django 管理后台 `/admin/`，进入 **Users → Users**，勾选或取消对应网站用户的 **高级用户** 并保存。登录管理后台使用 Django 超级用户（可通过 `python manage.py createsuperuser` 创建），与网站自定义的 `admin` 账号是两套用户记录。个人资料页显示用户类型，但不能修改。普通网站用户不能通过注册或个人资料接口自行提权。旧命令 `set_terminal_permission` 兼容保留，但会同步变更摄像头和终端权限。

授权或撤销写入数据库后不需要重启，当前终端和摄像头流约每 5 秒检查一次登录及权限，降级或退出登录后自动结束当前连接。部署新代码时仍需重启后端。

Docker Compose 升级账号：`docker compose exec backend python manage.py set_user_level admin advanced`；降级时将 `advanced` 改为 `normal`。

| 环境变量 | 默认 | 说明 |
| --- | --- | --- |
| `TERMINAL_ENABLED` | `1` | `0` 全站禁用终端；开启时仍须用户数据库权限为真 |
| `TERMINAL_WORKDIR` | 后端项目目录 | 新会话的初始目录，必须存在 |
| `TERMINAL_SHELL` | 自动 | 可指定 Shell 可执行文件的完整路径 |
| `TERMINAL_IDLE_TIMEOUT` | `600` | 无输入超时秒数，最少 60 秒 |

Windows 优先使用 PowerShell 7、Windows PowerShell，再回退 CMD，PTY 依赖为 `pywinpty`。Linux / 树莓派使用 Bash 或 `/bin/sh`，依赖 `ptyprocess`。requirements 会自动根据平台选择。Shell 拥有后端服务运行账号的系统权限，并非隔离的命令沙箱。建议后端使用专门的普通系统账号运行。

若后端运行在 Docker 中，命令也在该容器内执行，而不是直接进入宿主机系统。

现有 Docker Compose 已补入内部 Redis 服务、终端总开关和域名环境变量的传递，并将新电子书目录挂载为 `ebooks_data` 持久卷。配置域名后执行 `docker compose up -d --build`，再按上述命令为网站账号开通权限；容器启动命令会执行数据库迁移。容器端口为 8088，Nginx 的 HTTP/WebSocket 代理应对应此端口。

支持交互输入、上下键历史、Tab、Ctrl+C、窗口尺寸变化及手机端快捷按键。新会话不持久保存 Shell 历史；离开页面、断开、超时后释放 Shell 及其子进程。每个有权限的账号同时最多一个终端；同一部署多个后端进程时使用现有 Redis 缓存协调连接。

当前页面右上角的 **断开连接** 用于结束本页会话；连接过程中可点击 **取消连接**。若提示账号已有连接，可直接点击 **关闭已有连接**，等待释放后点击 **连接终端**，无需找到原标签页。关闭操作仅作用于当前登录账号的原终端，并会结束其中运行的命令。服务异常退出留下的占用会在最后续租后 45 秒内过期，正常在线连接会自动续租。此入口需要前后端一起更新部署。

连接后可点击黑色终端区域输入；手机或终端输入焦点不可用时，可使用下方命令输入框，按 Enter 或点击 **执行**，命令发送到同一个交互式 Shell。启动消息先发送连接就绪，再发送 Shell 输出，避免丢失终端对 Shell 初始化查询的回复；服务器读写异常会显示错误并关闭连接。

## 电子书

上传、下载、删除和阅读进度均按登录用户隔离。原文件和提取正文保存在 `MEDIA_ROOT/ebooks/`；未配置 MEDIA_ROOT 时使用后端的 `media/ebooks/`。不要将此目录配置为公开静态目录，访问应经过 `/api/ebooks/<id>/file/` 登录校验。请将 `media/` 挂载到持久卷并随数据库一同备份。

支持：

- TXT：UTF-8、UTF-16、GB18030，自动识别常见章节标题；长章节拆分，适配手机阅读。
- EPUB：按 spine 顺序读取目录和正文，提取书名作者；以安全纯文本阅读，原排版、图片、脚本和交互内容不展示。不支持 DRM 加密电子书。
- PDF：本地 PDF.js 渲染、翻页、恢复上次页码。worker、CMap 与标准字体资源随 dist 部署，无需外部 CDN。
- 自动保存章节、文本滚动比例、PDF 页码、字号和阅读主题；书架搜索书名作者、下载原文件和删除图书。

`EBOOK_MAX_UPLOAD_MB` 默认 50。修改此值时同步提高 Nginx `client_max_body_size`，预留 multipart 表单开销。EPUB 解压后最多 100 MB、3000 个条目，提取正文最多 20 MB。暂不支持 MOBI/AZW 等格式。

## Navigator 排序出现 403

新访问域名 `https://l1z00505038.zicp.fun` 已加入 CSRF/CORS 配置，并支持通过环境变量扩展：

```sh
export DJANGO_PUBLIC_ORIGINS='https://你的域名,https://备用域名'
```

重启后端后刷新页面。URL 必须包含 `https://` 或 `http://`，不填写路径。HTTPS 在 Nginx 终止时，代理覆盖并发送 `Host`、`X-Forwarded-Proto`；Django 已配置读取该协议头。只应通过受控代理访问后端。前端继续发送 CSRF cookie 和 `X-CSRFToken`，并展示后端具体的 CSRF 错误。

## 科研学习

入口 `/#/research`，所有已登录网站账号可用，不要求高级用户或插件安装。六个原创中英文单元覆盖研究问题、文献检索、论文阅读、研究设计、可复现性和学术表达，包含练习产出。课程文案随前端发布，完成状态存储在数据库。

`research_researchentry` 保存三类结构化记录（`paper`、`plan`、`experiment`）；`research_researchprogress` 保存每位用户的完成单元。接口仅查询当前会话所属用户的数据，不接受其他用户 ID，不公开科研记录。写请求继续要求 CSRF，响应禁止缓存。

| 接口 | 用途 |
| --- | --- |
| `GET /research/overview/` | 各类记录数量、未完成且已过截止日期的计划数量、学习进度 |
| `GET/POST /research/entries/` | 列表与创建；列表支持 `kind`、`status`、标题关键词 `q`、`page`，每页 20 条 |
| `GET/PATCH/DELETE /research/entries/<id>/` | 本人记录查看、修改、删除；修改与删除需要当前 `version`，过期版本返回可读的冲突提示 |
| `POST/DELETE /research/progress/<lesson>/` | 标记或撤销单元完成状态 |

记录标题最多 200 字，结构化字段每项最多 20000 字。论文链接只接受 HTTP/HTTPS；此版本不下载或解析链接内容。前端支持单条 Markdown 导出、未保存离开提示及手机布局。保存后可以跨设备读取，编辑期间不自动保存。

部署前备份数据库，然后在目标 NAS/树莓派的后端虚拟环境内执行 `python manage.py migrate`，创建 `research.0001_initial` 的两张表并应用其他待执行迁移。重启 Daphne，同步部署完整前端 `dist`。无需新依赖，接口沿用现有 `/api/` 代理（浏览器地址为 `/api/research/...`）。本地开发迁移不会同步修改 NAS 数据库。

可运行 `python manage.py test research --settings=MyWebsiteBackend.test_settings`，验证普通用户可用、未登录拦截、账号隔离、输入校验、版本冲突、查询分页、逾期统计、进度持久化和 CSRF。

## 网站更新日志

前端阅读入口 `/#/changelog`，管理入口 `/#/manage/releases`。新增 `changelog.Release` 模型（数据库表 `changelog_release`），保存唯一版本号、中英文标题与纯文本内容、变更类型、实际变更日期、发布状态和创建/更新时间。日期取记录字段，不使用访问当天的日期。

`GET /changelog/` 供登录用户查看已发布说明；支持 `q`（版本、中英文标题与正文）、`kind`（`added`/`improved`/`fixed`/`security`）、`page`，每页 10 条，按变更日期和编号倒序。草稿不会返回，响应禁止缓存；部署后地址为 `/api/changelog/`，沿用现有代理。

高级用户通过现有 `/management/records/releases/` 和 `/management/records/releases/<id>/` 新建、查看、修改。每次请求从数据库验证高级身份，写操作在事务内再次检查并保留 CSRF 校验，写入操作日志。发布前必须具备两种语言的说明。禁止删除记录；取消发布即可撤回展示。版本号重复和日期格式错误会拒绝保存。

目标服务器备份数据库后执行 `python manage.py migrate`，应用 `changelog.0001_initial` 和 `0002_initial_releases`。初始迁移补入 2026-12-09 的科研学习与更新日志两条说明，不推断旧功能的发布日期；迁移只执行一次，后续重新部署不会覆盖管理员修改。重启 Daphne 并更新完整前端 `dist`。后续每次功能发布时，应在后台追加记录，准确填写版本、日期、影响和中英文说明；代码提交不会自动变为发布记录。

验证命令：`python manage.py test changelog website_admin --settings=MyWebsiteBackend.test_settings`。覆盖登录与高级权限、草稿隔离、发布与撤回、持久化、管理审计、双语要求、日期与类型校验、搜索筛选分页、版本唯一性和 CSRF。

## 用户个性化样式

所有登录账号均可使用 `/#/appearance`。配置保存在 `config.UserAppearance`（`config_userappearance`），通过一对一关系绑定账号，不存浏览器本地作为唯一配置源。前端进入功能页后读取，登录页采用全站默认；高级用户编辑 `/siteSettings` 或 `/manage/settings` 时预览全站设置，离开后恢复个人外观。

`GET /users/appearance/` 返回当前账号的 `settings` 和 `version`；新账号或跟随默认时 `settings` 为 `{}`。`POST` 接收完整的 `{settings, version}`，`DELETE` 接收 `{version}` 以恢复默认。保存和恢复都增加版本号，并锁定所属账号；过期版本返回 409 的可读提示。恢复默认仍保留版本号，防止旧页面以初始版本覆盖。接口不接受其他用户标识，普通用户可用，保留登录及 CSRF 校验，响应禁止缓存。

支持 `theme`、`density`、`surface_style`、`corner_style`、`font_scale`、布尔值 `show_petals`、`accent_color`、`background_color`、`text_color`。预设值限定为现有选项，颜色仅接受空值或六位十六进制 `#RRGGBB`，不接收任意 CSS、脚本或外部资源 URL。个人记录不会修改 `WebsiteSetting` 中的全站标题、菜单及默认主题；没有个人设置时自动沿用全站外观。

选择预设主题时，前端清除三项自定义颜色，以便完整显示新主题；其他布局、阅读、动效设置保留。也可重新应用当前主题的配色，随后继续自定义。点击主题卡片会立即应用并调用保存接口，仅提交基于已保存阅读偏好的新配色，自动保存成功后离开页面无需确认；失败时恢复原样式。手动修改配色、字号、布局等仍先预览，再点击保存，取消预览恢复原有记录。2026-12-10 的配色修复日志由 `changelog.0004_theme_switch_fix` 导入，直接切换改进由 `changelog.0006_direct_theme_switch` 导入，均不改写已有账号样式。

执行 `python manage.py migrate` 应用 `config.0004_userappearance` 和 `changelog.0003_personal_appearance`，后者补入本功能的更新日志。重启后端并发布前端完整构建，无需新依赖。验证：`python manage.py test config.test_appearance --settings=MyWebsiteBackend.test_settings`。

### 个人主题库

`config.UserTheme`（`config_usertheme`）按账号保存独立的名称与配色快照（基础 `theme` 和三项颜色），不包含字号、布局和动效。保存自定义配色时，在同一事务中新增主题并更新当前外观；对账号加锁后，以配色指纹去重，同一账号的主题名称与配色指纹均唯一。修改旧配色会产生新主题，不覆盖旧快照。

`GET/POST/DELETE /users/appearance/` 的返回值增加账号所属的 `themes` 列表，每项为 `id`、`name`、`palette`。POST 可选 `theme_name`，最多 60 字，不允许控制字符；留空按用户语言自动命名。新增主题名称冲突时返回可读提示，当前外观与版本都不会部分更新。没有新配色时复用原主题；恢复默认保留主题库。

`DELETE /users/appearance/themes/<id>/` 接收当前 `{version}`，仅允许删除本人主题，保留当前应用的配色并增加外观版本。保留登录、CSRF、禁止缓存与冲突校验。前端个人主题卡片只应用经过校验的主题和颜色，名称按用户内容显示，不作为 HTML 解析。

部署执行 `python manage.py migrate`，应用 `config.0005_usertheme` 和 `changelog.0005_saved_personal_themes`。前者创建主题表，并将已有自定义颜色复制成个人主题，保留原来的外观与版本；后者记录本次变更。随后重启 Daphne、部署新 `dist`。「示例按钮」现在会显示点击提示和次数，仅演示交互，不保存外观。

## 验证

### 独立网站管理端

前端入口 `/#/manage/login`、后台概览 `/#/manage`；后端 API 前缀 `/management/`，部署后经过前端代理为 `/api/management/`。使用现有网站高级用户账号登录，不使用 Django 的 `is_staff` 或超级用户身份。每个管理请求均查询数据库检查 `is_advanced`，写入前在事务中再次锁定并验证操作人。普通用户不能通过伪造前端状态或直接调用接口获得管理权限。

包括用户管理、插件管理、文章与评论维护、反馈回复、网站配置和操作日志。用户可以新建和修改邮箱、语言、等级、密码；不开放用户删除和用户名修改，以保留内容关系及现有以用户名绑定的会话。密码只接受明文新密码并加密保存，不返回原密码或哈希；重置密码注销目标账号已有会话。禁止自行撤销高级权限；内置工具路径和终端/摄像头的高级限制不可改写。删除文章会级联删除评论，删除社区插件会级联删除安装记录，前端操作前要求确认。

部署前执行 `python manage.py migrate` 应用 `website_admin.0001_initial`。操作日志记录操作人、数据类型、记录标识、动作和变更字段名，不记录密码和凭据。原网站配置保存接口也改为高级用户权限并记录日志。数据库连接信息只读显示引擎与名称，连接参数继续在部署环境中维护。

### 全站登录拦截

前端进入任何功能页面前向 `/users/me/` 验证服务器会话，登录页和注册页除外；未登录或过期会返回登录页，登录后恢复安全的站内返回地址。功能接口及媒体下载通过 `users.middleware.WebsiteLoginMiddleware` 统一验证登录；外观、CSRF、语言和仅返回 `exists` 的用户名查重保留公开访问。管理后台保留 Django 自身的认证。聊天 WebSocket 必须有有效的服务器会话，URL 用户名不能替代登录凭证；收发消息时继续验证会话。此更新无新增数据库迁移，部署时需要同时更新前后端并重启后端。

### 账号语言与插件安装

执行 `python manage.py migrate` 添加 `users_user.language`，取值为 `zh-CN` 或 `en`，已有账号默认中文。`GET/POST /users/language/` 按当前会话读取和保存偏好，POST 保留 CSRF 校验，不接受其他用户的 ID。登录后使用账号的数据库设置，注册时继承登录前选择的语言；游客选择保存在当前服务端会话中。

登录页、导航栏与网站设置提供切换入口。界面文案、组件、提示和学习说明随语言切换；文章、聊天、用户名、社区插件介绍及书法练习字保留原文。

内置工具同样要求安装。`GET /plugins/access/` 返回账号的完整内置工具权限。`can_install` 表示可以安装，`can_use` 同时要求已安装、已发布及高级用户权限。前端按安装情况展示菜单并保护直接路由，后端中间件验证工具 API，终端 WebSocket 再次验证安装状态。卸载终端会请求关闭正在运行的会话；摄像头持续验证权限。无需重新安装已存在的安装记录。

测试使用独立的内存 SQLite、缓存和通道层，不访问部署数据库或 Redis：

```sh
python manage.py test ebooks terminal users.test_navigator_csrf video music config.tests --settings=MyWebsiteBackend.test_settings
```

前端：`npm test` 和 `npm run build`。本地开发默认连接 8084；可通过 `VITE_API_TARGET=http://127.0.0.1:其他端口` 指定独立测试后端。
