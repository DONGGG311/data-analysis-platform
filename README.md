# 数据分析平台

一个基于 Flask 的轻量级数据分析 Web 应用，支持 CSV 文件上传、数据预览、描述性统计、频数分布可视化以及数据导出。

## 功能概览

- **文件上传** — 上传 CSV 文件，自动校验格式与编码（UTF-8 / GBK），空文件和格式错误有友好提示
- **历史记录** — 所有上传记录保存在 SQLite 中，按时间倒序展示，支持点击进入预览
- **数据预览** — 前 10 行以 HTML 表格展示，同时显示总行数、总列数、列名等元信息
- **统计分析** — 选择任意一列，计算描述性统计（计数、均值、标准差、最小值、四分位数、最大值），支持数值列自动分 10 个区间做频数分布
- **柱状图可视化** — 频数分布以 Chart.js 柱状图渲染
- **数据导出** — 可将当前处理后的完整数据导出为 CSV 文件下载

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端框架 | Flask 3.0 |
| 数据处理 | pandas 2.2, NumPy |
| 数据库 | SQLite（Python 内置，零配置） |
| 前端 | Jinja2 模板引擎（模板继承） |
| UI | Bootstrap 5（CDN） |
| 图表 | Chart.js 4.4（CDN） |

## 目录结构

```
.
├── app.py                  # Flask 应用主入口
├── requirements.txt        # Python 依赖
├── data_platform.db        # SQLite 数据库文件（首次上传后自动生成）
├── README.md               # 项目说明
├── templates/
│   ├── base.html           # 基础模板（导航栏 + Bootstrap + Chart.js CDN）
│   ├── index.html          # 首页（文件上传表单）
│   ├── history.html        # 历史记录页
│   └── results.html        # 数据预览 + 统计分析 + 导出
└── static/                 # 静态资源目录
```

## 环境准备

1. Python 3.8+

2. 安装 Python 依赖：

   ```bash
   pip install -r requirements.txt
   ```

   `requirements.txt` 中仅包含 3 个后端依赖（flask、pandas、numpy），Bootstrap 和 Chart.js 通过 CDN 引入无需安装。

> SQLite 是 Python 标准库内置模块，无需额外安装任何数据库软件或驱动。

## 运行

```bash
python app.py
```

启动后访问 [http://127.0.0.1:5000/](http://127.0.0.1:5000/) 即可使用。

应用以 debug 模式运行，代码修改后自动重载。

首次上传 CSV 时会自动在项目目录下创建 `data_platform.db` 文件，所有数据均持久化存储在本地。

## 路由说明

| 路由 | 方法 | 说明 |
|------|------|------|
| `/` | GET | 首页，文件上传表单 |
| `/upload` | POST | 上传 CSV，校验后写入 SQLite |
| `/history` | GET | 历史上传记录列表 |
| `/preview/<id>` | GET | 从数据库加载数据并预览 |
| `/analyze` | POST | 按 record_id + 列名做统计分析，返回 JSON |
| `/export/<id>` | GET | 导出完整数据为 CSV 文件下载 |

## 数据表结构

首次上传时自动创建 `uploads` 表：

```sql
CREATE TABLE uploads (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    filename    TEXT    NOT NULL,
    upload_time TEXT    NOT NULL,
    data_json   TEXT    NOT NULL
);
```

每次上传 CSV 时将 DataFrame 以 JSON 格式存入 `data_json` 字段。

## 使用流程

1. 打开首页，选择一个 `.csv` 文件，点击「上传分析」
2. 上传成功后自动跳转到历史记录页，可看到所有已上传的文件
3. 点击任意记录的「预览分析」，进入数据预览页
4. 在预览页查看前 10 行数据，选择一列并点击「分析」查看描述性统计和频数分布柱状图
5. 点击「导出为 CSV」可将完整数据下载到本地
