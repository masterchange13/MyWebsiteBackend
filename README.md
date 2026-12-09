# MyWebsiteBackend

新增网站更新日志 `changelog`，登录用户查看发布历史，高级用户通过管理端维护双语说明与实际变更日期。部署时执行 `python manage.py migrate` 创建表并导入两条初始记录，详情见 [网站更新日志](WEB_FEATURES.md#网站更新日志)。

新增科研学习应用 `research`，包括账号私有的论文笔记、研究计划、实验记录及六个学习单元的完成进度。部署和接口说明见 [科研学习](WEB_FEATURES.md#科研学习)。更新后执行 `python manage.py migrate`，重启 Daphne，并同步部署前端构建产物。

网站终端、电子书与 Navigator HTTPS/CSRF 配置见 [新增功能部署说明](WEB_FEATURES.md)。

系统监控支持自动识别树莓派、Windows 和 Linux，安装、平台设置及故障排查见 [系统监控部署说明](SYSTEM_MONITOR.md)。

Video 支持服务器 USB 摄像头及树莓派 CSI 摄像头，设备选择、依赖与代理配置见 [摄像头部署说明](VIDEO_CAMERA.md)。

Video 已拆为独立 Django app `video`，无需数据库迁移。音乐音频接口支持字节范围请求，拖动进度时返回指定位置的数据；前端音乐页和底部播放器共用可拖动的进度条。运行 `python manage.py test video music config.tests` 可验证摄像头及音频范围响应。
> 本项目作为MyWebsite项目的后端，原项目使用java spring框架开发，但是现在本人打算转行python开发，所以现在使用python的django框架进行重构

本项目涉及到ws协议，所以需要使用daphne来启动项目
```
daphne -b 0.0.0.0 -p 8084 MyWebsiteBackend.asgi:application
```
