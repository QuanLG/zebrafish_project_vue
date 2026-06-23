# 斑马鱼实验数据统计分析平台

基于 Django + Vue 3 的斑马鱼生物信息学分析平台，提供 ROS 荧光视频 IOD 分析、多指标统计图表、抗氧化报告生成三大核心功能。

## 技术栈

### 后端

| 技术 | 版本 | 用途 |
|------|------|------|
| Django | 4.2 | Web 框架 |
| Django REST Framework | 3.17 | REST API |
| SimpleJWT | 5.3 | JWT 认证 |
| pandas / numpy / scipy | — | 数据处理与统计检验 |
| matplotlib / seaborn | — | 科学图表生成 |
| OpenCV / scikit-image | — | 荧光视频帧 IOD 分析 |
| python-docx / docxtpl | — | Word 报告生成 |
| drf-yasg | 1.21 | Swagger 接口文档 |

### 前端

| 技术 | 版本 | 用途 |
|------|------|------|
| Vue 3 | ^3.4 | 前端框架（Composition API） |
| Vite | ^5.4 | 构建工具 |
| Pinia | ^2.1 | 状态管理 |
| Vue Router | ^4.3 | 路由 |
| Element Plus | ^2.7 | UI 组件库 |
| Axios | ^1.7 | HTTP 请求 |

### 环境

- **Python**: 3.10（Conda 环境 `analysis_project`）
- **Node.js**: 建议 v18+
- **数据库**: SQLite（开发）/ PostgreSQL（生产推荐）

## 项目结构

```
zebrafish_project_vue/
├── backend/                     # Django 后端
│   ├── config/                  # 项目配置（settings / urls / throttles）
│   ├── user_management/         # 用户认证与管理
│   ├── multi_stats/             # 多指标统计分析
│   ├── ros_iod/                 # ROS 荧光视频 IOD 分析
│   ├── antioxidant_report/      # 抗氧化报告生成
│   ├── usage_tracker/           # 匿名使用追踪
│   └── shared/                  # 公共工具（响应封装、权限校验、ZIP 处理）
├── frontend/                    # Vue 3 前端
│   └── src/
│       ├── api/                 # HTTP 请求层（axios 实例 + 接口函数）
│       ├── stores/              # Pinia 状态管理
│       ├── router/              # 路由配置 + 导航守卫
│       ├── components/          # 共享组件
│       ├── views/               # 页面（auth / home / ros / stats / antioxidant / user）
│       ├── utils/               # Token 存储
│       └── assets/styles/       # 全局样式
├── environment.yml              # Conda 环境配置
├── .env.example                 # 环境变量模板
└── README.md
```

## 功能模块

### 1. ROS/IOD 荧光视频分析

上传含分组子文件夹的视频 ZIP 包 → 选择分析文件夹 → 单帧预览 → 批量 IOD 分析 → 下载结果

- 基于 OpenCV 的视频帧提取与 IOD（Integral Optical Density）计算
- 多线程并发处理（文件夹级 + 视频级两级并行）
- 生成 IOD 统计 Excel 与分析图像

### 2. 多指标统计图表

上传 Excel 数据 → 样本筛选 → 选择分组与比较组 → 生成统计图表 → 下载

- 支持 T 检验 / Mann-Whitney U 秩和检验
- 自动生成两两比较组合
- 柱状图 / 散点图 / 柱状叠加点图，20 种调色板
- 显著性标记（\* / \*\* / \*\*\*）

### 3. 抗氧化报告生成

上传 ROS 分析结果 ZIP → 配置实验信息 → 样本筛选 → 统计分析 → 编辑结论 → 生成 Word 报告 → 下载

- 自动识别分组类型（正常对照 / 模型对照 / 阳性对照 / 实验组）
- 斑马鱼荧光图像合并与刻度尺标注
- 基于模板的 Word 报告生成（docxtpl）

### 4. 用户管理

- 注册 / 登录（支持用户名或邮箱）/ JWT Token 刷新 / 登出
- 角色管理：管理员 / 研究员 / 操作员 / 观察者
- 个人信息修改、密码修改
- 登录日志、操作日志、个人信息变更记录
- 管理员：用户列表、详情、编辑、删除、批量状态更新

## 快速开始

### 1. 环境准备

```bash
# 创建 Conda 环境
conda env create -f environment.yml
conda activate analysis_project

# 安装 drf-yasg（如未自动安装）
pip install drf-yasg==1.21.15

# 安装前端依赖
cd frontend
npm install
cd ..
```

### 2. 配置环境变量

```bash
# 复制环境变量模板（开发环境可直接使用默认值）
cp .env.example .env
```

### 3. 初始化数据库

```bash
cd backend
python manage.py migrate
python manage.py createsuperuser   # 创建管理员账户
```

### 4. 启动开发服务

```bash
# 终端 1：启动 Django 后端（端口 8000）
cd backend
python manage.py runserver

# 终端 2：启动 Vue 前端（端口 5173，自动代理 API 到 8000）
cd frontend
npm run dev
```

### 5. 访问

| 地址 | 说明 |
|------|------|
| http://localhost:5173 | 前端页面 |
| http://localhost:8000/admin/ | Django 管理后台 |
| http://localhost:8000/api/docs/ | Swagger 接口文档（交互式） |
| http://localhost:8000/api/redoc/ | ReDoc 接口文档 |

### 6. 生产构建

```bash
# 构建前端
cd frontend
npm run build

# 收集静态文件
cd ../backend
python manage.py collectstatic
```

生产环境下 Django 直接服务 `frontend/dist/` 中的静态资源，通过 SPA fallback 路由支持 Vue Router 的 History 模式。

## API 接口

全部 35 个 REST API 端点，详见 Swagger 文档（启动后端后访问 `/api/docs/`）。

### 认证方式

- JWT Bearer Token：`Authorization: Bearer <access_token>`
- Access Token 有效期 15 分钟，Refresh Token 有效期 7 天
- 匿名用户每个分析模块限免 1 次使用，登录用户不限次数

### 响应格式

所有接口返回统一格式：

```json
{
  "code": 200,
  "message": "success",
  "data": { ... }
}
```

## 环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `DJANGO_SECRET_KEY` | Django 密钥 | `django-insecure-dev-key...` |
| `DJANGO_DEBUG` | 调试模式 | `True` |
| `DJANGO_ALLOWED_HOSTS` | 允许的主机 | `localhost,127.0.0.1` |
| `ENABLE_SWAGGER` | 启用接口文档 | 跟随 DEBUG |
| `JWT_SIGNING_KEY` | JWT 签名密钥 | 同 SECRET_KEY |

## License

MIT License
