# 图片识别重命名系统

基于 LLM Vision API 的图片内容识别与批量重命名工具。上传图片后自动调用 AI 识别内容，按自定义格式重命名，支持打包下载。

## 功能

- 批量上传图片，自动调用 LLM Vision API 识别内容
- 自定义重命名格式，支持括号说明（传给 AI 理解）和修饰符
- 识别进度实时显示，支持并发识别
- 识别结果可手动修正，物理文件同步改名
- ZIP 打包下载
- 用户管理（管理员添加/角色/重置密码）
- 使用量统计（任务数/图片数/上传下载大小）
- Docker 一键部署

## 格式模板语法

### 基本字段

```
{发货日期}-{客户名称}-{条码编号}-{总计}
```

### 括号说明

括号内的说明会传给 AI 作为提取指令：

```
{条码编号（前面部分）}    → AI 只返回条码编号的前面部分
{客户名称（简称）}        → AI 返回客户简称
{收货日期}               → 自动识别新字段
```

### 修饰符

| 修饰符 | 说明 | 示例 |
|--------|------|------|
| `|before:X` | 取 X 前面的部分 | `{条码编号|before: }` → 空格前的部分 |
| `|after:X` | 取 X 后面的部分 | `{日期|after:-}` → 横杠后的部分 |
| `|nosymbols` | 去掉所有符号 | `{条码编号|nosymbols}` → `S01636145` |

### 完整示例

```
{发货日期}-{客户名称}-{条码编号（前面部分）}-{总计}-{收货日期}
→ 2026-04-13-广东金田制品有限公司-S01636145-6000-2026.4.15.jpg
```

## 技术栈

- **后端**: Flask + SQLAlchemy + JWT + OpenAI Python SDK
- **前端**: React + Vite + Ant Design
- **数据库**: SQLite
- **部署**: Docker Compose (Nginx + Gunicorn)

## 项目结构

```
├── backend/
│   ├── app.py              # Flask 入口
│   ├── config.py           # 配置（环境变量）
│   ├── models/             # 数据模型
│   ├── routes/             # API 路由
│   ├── services/           # LLM 识别 + 重命名服务
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/                # React 页面与组件
│   ├── nginx.conf          # 反向代理配置
│   ├── Dockerfile
│   └── vite.config.js
├── data/                   # 持久化数据（Docker 挂载）
│   ├── db/                 # SQLite 数据库
│   └── images/             # 图片文件
├── docker-compose.yml
└── .env                    # 环境变量配置
```

## 部署

### Docker Compose（推荐）

1. 修改 `.env` 配置：

```bash
# 必须修改
LLM_MODEL=your-model-name          # 你的模型名称
SECRET_KEY=random-secret-key        # 随机密钥
JWT_SECRET_KEY=random-jwt-secret    # JWT 密钥

# 按需修改
LLM_API_BASE=http://192.168.0.100:1234  # LLM API 地址
LLM_API_KEY=lm-studio                    # API 密钥
LLM_CONCURRENCY=3                        # 并发识别数
```

2. 构建并启动：

```bash
docker-compose up -d --build
```

3. 访问 `http://your-server`，默认管理员账号：`admin` / `admin123`

### 本地开发

```bash
# 后端
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python run.py

# 前端
cd frontend
npm install
npm run dev
```

## API

| 方法 | 路径 | 说明 | 认证 |
|------|------|------|------|
| POST | /api/auth/login | 登录 | 否 |
| POST | /api/auth/change-password | 修改密码 | 是 |
| POST | /api/tasks | 创建任务（上传图片） | 是 |
| GET | /api/tasks | 任务列表 | 是 |
| GET | /api/tasks/:id | 任务详情 | 是 |
| POST | /api/tasks/:id/recognize | 重新识别 | 是 |
| PUT | /api/tasks/:id/images/:imgId | 修正识别结果 | 是 |
| GET | /api/tasks/:id/download | 打包下载 | 是 |
| DELETE | /api/tasks/:id | 删除任务 | 是 |
| GET | /api/tasks/images/:path | 图片预览 | 否 |
| GET | /api/tasks/usage | 个人使用量 | 是 |
| GET | /api/tasks/history | 操作记录 | 是 |
| GET/PUT | /api/settings/format | 命名格式设置 | 是 |
| POST | /api/admin/users | 添加用户 | 管理员 |
| PUT | /api/admin/users/:id/role | 修改角色 | 管理员 |
| POST | /api/admin/users/:id/reset-password | 重置密码 | 管理员 |
| DELETE | /api/admin/users/:id | 删除用户 | 管理员 |
| GET | /api/admin/usage | 全局使用量 | 管理员 |
| GET | /api/admin/logs | 全局日志 | 管理员 |

## 环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| LLM_API_BASE | http://192.168.0.100:1234 | LLM API 地址 |
| LLM_API_KEY | lm-studio | API 密钥 |
| LLM_MODEL | default-model | 模型名称 |
| LLM_CONCURRENCY | 3 | 并发识别数 |
| ALLOW_REGISTRATION | false | 是否允许自助注册 |
| SECRET_KEY | - | Flask 密钥 |
| JWT_SECRET_KEY | - | JWT 密钥 |
| JWT_EXPIRATION_HOURS | 24 | Token 有效期 |
| DATA_DIR | /app/data | 数据目录 |
| IMAGE_DIR | /app/data/images | 图片目录 |
| FLASK_PORT | 5000 | 后端端口 |
| FRONTEND_PORT | 3000 | 前端开发服务端口 |
| BACKEND_URL | http://localhost:5001 | 后端地址（前端代理目标） |

## 数据持久化

`data/` 目录通过 Docker volume 挂载，包含：

- `data/db/rename.db` - SQLite 数据库
- `data/images/{task_id}/` - 按任务 ID 存储的图片文件

删除任务只移除数据库记录，图片文件保留在磁盘。
