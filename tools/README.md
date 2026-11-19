# MariaDB 11 到 MySQL 8 的博客数据库转换

`convert_mariadb_dump.py` 使用 Python 标准库，针对本项目已确认的不兼容项转换备份文件，不连接或修改数据库：

- 建表语句的 `utf8mb4_uca1400_ai_ci` 转成 `utf8mb4_unicode_520_ci`。
- 原生 `uuid` 字段转成 Django 在 MySQL 使用的 `char(32)`，对应 INSERT 值解析后转成 32 位十六进制字符串；不会替换正文或文件路径中的 UUID。
- TEXT/BLOB/JSON 字段的字符串常量默认值加括号，保留默认图片等内容。
- 移除第一行 MariaDB 客户端沙箱指令。

## 导出和转换

在树莓派暂停应用写入，使用原 MariaDB 导出。`-p` 提示输入源数据库密码。

```sh
sudo mariadb-dump -u root -p \
  --single-transaction --quick \
  --complete-insert --skip-extended-insert --skip-hex-blob \
  --skip-comments --default-character-set=utf8mb4 \
  my_website > ~/my_website_for_mysql8.sql

python3 convert_mariadb_dump.py \
  ~/my_website_for_mysql8.sql ~/my_website_mysql8_fixed.sql
```

源文件保持不变。输出文件不得预先存在。必须看到 `Conversion finished` 且命令退出成功才可使用输出；转换失败产生的输出不完整，不能导入。脚本要求完整列名、单行 INSERT 和字符串 UUID，不符合要求会报错。

上传转换后的 SQL，在宝塔新建空库后导入，避免与此前失败产生的半成品表混用。检查导入日志无错误，比较源库与目标库所有重要表的精确 `COUNT(*)`、UUID、外键、中文和实际页面行为，再切换 Django 的数据库连接。原文件、实体上传目录和原数据库继续保留以便回退。

本工具不是通用数据库转换器，不处理任意存储过程、事件或其他 MariaDB 扩展，也不替代实际 MySQL 8 导入验证。未映射到 Django 的旧表 `music` 会通过完整业务库 SQL 备份保留。

## 验证

在后端目录执行 `python -m unittest tools.test_convert_mariadb_dump -v`，覆盖 UUID 值转换、引号和逗号、默认图片保留、正文不被替换、输出保护和不兼容导出格式的拒绝。
