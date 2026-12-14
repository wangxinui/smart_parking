# 智慧停车管理系统

基于 Django 5.2 + MySQL + [hyperlpr3](https://github.com/zeusees/HyperLPR3)（ONNX 车牌识别）实现的 Web 管理系统，提供车辆入场/出场自动识别、月卡管理、计费规则在线编辑、停车记录台账、异常处理、数据看板等完整功能。前端使用 Bootstrap 5 + ECharts，静态资源和模型权重全部本地化，支持离线运行。

---

## 技术栈

| 类别 | 技术 |
| ---- | ---- |
| 后端 | Python 3.10、Django 5.2 |
| 数据库 | MySQL 8.0（Django 连接 mysqlclient） |
| 车牌识别 | hyperlpr3 0.1.3 + onnxruntime 1.23.2（ONNX 权重本地加载） |
| 图像处理 | OpenCV、Pillow、NumPy |
| Excel | openpyxl（月卡批量导入、停车记录导出） |
| 前端 | Bootstrap 5、ECharts 5、原生 JS（全部本地化，无 CDN 依赖） |
| 其它 | 自定义用户模型（角色 admin / cashier）、图片验证码、AjaxErrorMiddleware |

---

## 目录结构

```
smart_parking/
├── manage.py                     # Django 入口
├── requirements.txt              # 依赖清单
├── smart_parking/                # 项目配置包
│   ├── settings.py              # 数据库/时区/模型路径等
│   ├── urls.py                  # 根路由
│   ├── middleware.py             # AjaxErrorMiddleware（兜底 500 → 200 + status=false）
│   ├── wsgi.py / asgi.py
├── accounts/                     # App1：用户认证
│   ├── models.py                # User(AbstractUser + role: admin/cashier)
│   ├── views.py                 # login / logout / captcha_image（PIL 生成 4 位彩色验证码）
│   ├── forms.py / urls.py / admin.py / migrations/
├── vehicles/                     # App2：车辆档案 + 月卡
│   ├── models.py                # Vehicle(plate_number 唯一) / MonthlyCard
│   ├── views.py                 # 车辆 CRUD + 月卡 CRUD + Excel 批量导入
│   ├── forms.py                 # VehicleForm（车牌正则 PLATE_RE 校验） / MonthlyCardForm（日期校验）
│   ├── urls.py / admin.py / migrations/
├── parking/                      # App3：停车业务核心
│   ├── models.py                # ParkingRecord(7 状态) / BillingRule(唯一启用) / ParkingLot / Anomaly(5 类型) / OperationLog
│   ├── views.py                 # 入场/出场页面 + 识别/结算/异常/计费规则 API + 记录导出
│   ├── forms.py                 # BillingRuleForm（6 字段）
│   ├── urls.py / admin.py / migrations/
├── dashboard/                     # App4：数据看板
│   ├── views.py                 # 6 指标卡 + 3 ECharts 图表
│   └── urls.py
├── utils/                        # 纯函数工具
│   ├── billing.py               # calculate_fee() 免费/分段/15分向上取整/日封顶/跨天 split_by_day()
│   ├── plate.py                 # recognize() hyperlpr3 懒加载单例，ONNX 本地推理
│   └── response.py              # ok() / fail() / form_errors()
├── models/hyperlpr3/20230229/onnx/   # ONNX 权重（3 个 .onnx + 1 个 rpv3 .onnx）
├── static/                       # 本地化的 Bootstrap5 / ECharts
├── templates/                    # 模板目录（全局）
│   ├── base.html                # 母版 + 导航下拉 + 按角色显示菜单
│   ├── accounts/login.html
│   ├── parking/entry.html       # 摄像头抓拍 + 本地图片上传识别
│   ├── parking/exit.html        # 摄像头 + 补录入场时间
│   ├── parking/billing_rule.html
│   ├── parking/records.html
│   ├── parking/anomalies.html
│   ├── vehicles/vehicle_list.html
│   ├── vehicles/monthly_list.html
│   ├── dashboard/index.html
│   └── partials/pagination.html
└── media/                        # 上传的图片/媒体（Django MEDIA_ROOT）
```

---

## 功能清单

### 用户认证
- 自定义 User 模型（继承 AbstractUser，新增 `role` 字段：`admin` / `cashier`）
- 登录/登出 + PIL 生成的 4 位彩色图片验证码
- 登录态校验（所有业务页强制 `@login_required`）

### 车辆档案与月卡
- 车辆 CRUD + 按车牌/车主搜索 + 前端 Ajax 局部刷新
- 车牌格式正则校验（新能源车牌兼容）
- 月卡 CRUD + 有效期校验 + Excel 批量导入（自动跳过重复有效月卡）
- `vehicle.has_active_monthly_card()` 统一判定是否存在有效月卡

### 车辆入场 / 出场
- **入场页**：摄像头抓拍 + 本地图片上传，两个入口共用同一识别管线
- **出场页**：摄像头抓拍 + 无入场记录时手动补录入场时间
- **车牌识别**：hyperlpr3 懒加载单例，置信度低于 0.8 标记 `low_confidence`
- **入场幂等**：同车牌 60 秒内重复请求返回首条记录，避免重复入场
- **重复入场 / 车位满 / 低置信度** → 自动创建 `Anomaly` 记录
- **月卡车辆**出场自动免单（状态 `monthly_free`）
- **免费时长内**出场状态 `free`（0 元）
- **有入场记录**自动结算；**无入场记录**但有手动补录时间则补录后结算，否则创建 `Anomaly(no_entry)`

### 计费规则（在线可编辑）
独立页面 `/parking/billing-rule/`，管理员可实时修改以下 6 个参数：
| 字段 | 含义 | 默认值 |
| ---- | ---- | ------ |
| `free_minutes` | 免费时长（分钟） | 15 |
| `first_hour_minutes` | 首段时长（分钟） | 60 |
| `first_hour_price` | 首段费用（元） | 5 |
| `subsequent_hour_price` | 后续每小时单价（元） | 2 |
| `round_unit_minutes` | 计费取整单位（分钟，向上取整） | 15 |
| `daily_cap` | 日封顶（元） | 30 |

算法见 `utils/billing.py`：先按自然日 `split_by_day()` 拆分，每日封顶，日内部按 `ceil(时长/取整单位) × 取整单位 / 60 × 单价` 向上取整计费。

### 停车记录台账
- 多条件筛选（车牌 / 状态 / 时间范围）
- openpyxl 导出 xlsx
- 分页展示（`partials/pagination.html`）

### 异常台账
- 5 种异常类型：`no_entry` / `duplicate_entry` / `lot_full` / `low_confidence` / `other`
- 标记处理记录、处理人、处理时间

### 数据看板
- 6 个指标卡：今日入场 / 今日出场 / 在场车辆 / 车位占用率 / 今日收入 / 待处理异常
- 3 个 ECharts 图表：7 日收入折线 / 车型饼图 / 24 小时进场柱状

### 其它
- 关键操作自动写入 `OperationLog`
- `AjaxErrorMiddleware` 兜底：未捕获异常统一返回 `{status: false, error: "xxx"}`
- Ajax 接口统一返回 `200 + status` 字段（成功/失败都走 200，字段级错误放在 `errors: {field: [messages]}`）

---

## 环境准备

| 依赖 | 版本 | 备注 |
| ---- | ---- | ---- |
| Python | 3.10 | 已在 `E:\Anaconda\envs\hrms3_10\python.exe` 安装 |
| MySQL Server | 8.0+ | 本项目连接参数：`root` / `root123` / `127.0.0.1:3306` |
| ONNX Runtime | 1.23.2 | GPU/CPU 均可，hyperlpr3 基于此推理 |

### 数据库准备

```sql
CREATE DATABASE smart_parking DEFAULT CHARSET utf8mb4;
```

### ONNX 权重

项目已将 hyperlpr3 的 ONNX 权重本地化到 `models/hyperlpr3/20230229/onnx/`，无需联网下载。目录结构：

```
models/hyperlpr3/20230229/onnx/
├── litemodel_cls_96x_r1.onnx        # 车牌字符分类
├── rpv3_mdict_160_r3.onnx           # 车牌字典
├── y5fu_320x_sim.onnx               # 车牌检测 (320)
└── y5fu_640x_sim.onnx               # 车牌检测 (640)
```

如果换机器部署，只需保持此相对路径即可（`settings.PLATE_MODEL_DIR = BASE_DIR / 'models' / 'hyperlpr3'`）。

---

## 安装与启动

```powershell
# 1. 进入项目目录
cd d:\class\smart_parking

# 2. 激活 conda 环境（或直接使用完整 Python 路径）
conda activate hrms3_10
# 或：& "E:\Anaconda\envs\hrms3_10\python.exe"

# 3. 安装依赖（Windows 下 mysqlclient 需要先装 Visual C++ Redistributable）
pip install -r requirements.txt

# 4. 设置数据库密码（可选，不设置则默认 root / 空密码）
$env:SP_DB_PASSWORD = 'root123'
# 其它可覆盖的环境变量：SP_DB_NAME / SP_DB_USER / SP_DB_HOST / SP_DB_PORT

# 5. 迁移建库
python manage.py migrate

# 6. 创建超级用户（首次部署）
python manage.py createsuperuser

# 7. 启动开发服务器
python manage.py runserver 127.0.0.1:8000
```

### 一键启动（本项目实际命令）

```powershell
cd d:\class\smart_parking
$env:SP_DB_PASSWORD = 'root123'
& "E:\Anaconda\envs\hrms3_10\python.exe" manage.py runserver 127.0.0.1:8000
```

浏览器访问：`http://127.0.0.1:8000/`

---

## 默认账号

| 账号 | 密码 | 角色 |
| ---- | ---- | ---- |
| `admin` | `admin123` | 超级管理员（能访问所有功能） |
| `cashier` | `cashier123` | 普通收银员（当前版本权限未严格隔离） |

---

## 主要接口一览

所有页面路由均需登录（`@login_required`），AJAX 接口统一返回 `{status, data, error, errors}`。

### 页面路由

| URL | 说明 |
| --- | ---- |
| `/login/` | 登录页 |
| `/captcha/` | 图片验证码 |
| `/` | 数据看板首页 |
| `/vehicles/` | 车辆档案列表 |
| `/vehicles/monthly/` | 月卡列表（含 Excel 导入弹窗） |
| `/parking/entry/` | 车辆入场页 |
| `/parking/exit/` | 车辆出场页 |
| `/parking/billing-rule/` | 计费规则编辑页 |
| `/parking/records/` | 停车记录台账 |
| `/parking/anomalies/` | 异常台账 |

### AJAX 接口

| URL | 方法 | 说明 |
| --- | ---- | ---- |
| `/parking/api/recognize/` | POST(FormData) | 上传图片返回识别车牌 |
| `/parking/api/entry/` | POST(JSON) | 车辆入场（幂等 60s） |
| `/parking/api/exit/` | POST(JSON) | 车辆出场结算 |
| `/parking/api/billing-rule/` | GET/POST | 获取 / 保存计费规则 |
| `/parking/api/records/export/` | GET | 按筛选条件导出 xlsx |
| `/parking/api/anomaly/handle/` | POST | 处理异常 |
| `/vehicles/api/vehicle/save/` | POST | 新增 / 修改车辆 |
| `/vehicles/api/vehicle/delete/` | POST | 删除车辆 |
| `/vehicles/api/monthly/save/` | POST | 新增 / 修改月卡 |
| `/vehicles/api/monthly/delete/` | POST | 删除月卡 |
| `/vehicles/api/monthly/import/` | POST(FormData) | Excel 批量导入月卡 |

### AJAX 返回结构示例

成功：
```json
{ "status": true, "data": { "fee": 6.0, "state": "paid" } }
```

失败（业务错误）：
```json
{ "status": false, "error": "该车牌正在场内" }
```

失败（字段级校验错误，带 `errors` 字段用于前端回填）：
```json
{ "status": false, "errors": { "first_hour_price": ["首段费用不能为负数"] } }
```

---

## 计费算法说明

核心代码在 `utils/billing.py`，一次完整结算分三步：

1. **split_by_day(start, end)** — 若跨自然日，按每天 24 点拆成多段，分别计费后求和。
2. **day_fee(seg_start, seg_end, rule)** — 单日段计费：
   - 免费时长内（`free_minutes`）→ 0 元
   - 超过免费分钟数后，先按首段（`first_hour_minutes` / `first_hour_price`）计算
   - 剩余分钟数按后续单价（`subsequent_hour_price`）以 `round_unit_minutes` 为单位向上取整
   - 当日费用封顶 `daily_cap`
3. **calculate_fee(start, end, rule)** — 总入口：调 `split_by_day()` 后对每段调 `day_fee()`。

边界用例（默认规则下）：

| 停车时长 | 费用 | 状态 |
| -------- | ---- | ---- |
| 10 min | 0 元 | 免费时长内 |
| 15 min | 0 元 | 刚好免费边界 |
| 30 min | 5 元 | 首段 |
| 60 min | 5 元 | 首段结束 |
| 1 h 15 min | 6 元 | 首段 5 + 后续 15min × 2 元/h |
| 2 h | 11 元 | 首段 5 + 后续 3 × 15min 段 |
| 3 h | 17 元 | 首段 5 + 后续 6 × 15min 段 |
| 25 h（跨天） | 封顶 30 元 × 2 天 | 按自然日分段 |

---

## 关键设计决策

- **离线优先**：Bootstrap 5 / ECharts / hyperlpr3 权重全部本地化，项目可在完全离线环境下运行。
- **时区关闭（`USE_TZ=False`）**：单机本地部署，按 `Asia/Shanghai` 自然日存储 naive datetime，便于跨天计费与按日聚合计费。
- **Ajax 200 + status 统一返回**：前端只认 `status: true/false`，500 异常由 `AjaxErrorMiddleware` 兜底转 200，避免重复写 try/catch。
- **入场幂等（60 s）**：摄像头/图片上传场景容易重复点击，短时间内同车牌返回首条记录。
- **月卡判定统一入口**：`vehicle.has_active_monthly_card()` 封装在模型方法里，出场结算只需调一次。
- **低置信度识别不静默丢弃**：置信度 < 阈值仍返回识别结果，但标记并自动创建异常，让收费员人工确认。

---

## 项目架构图（文字版）

```
                    ┌─────────────────────────┐
                    │        浏览器 / 用户      │
                    └────────────┬────────────┘
                                 │ HTTP / Ajax
                    ┌────────────▼────────────┐
                    │      Django Views       │  4 个 App + Utils
                    │  accounts / vehicles /  │
                    │  parking / dashboard    │
                    └──────┬──────────┬───────┘
                           │          │
              ┌────────────▼┐   ┌────▼──────────┐
              │  utils/      │   │   MySQL 8.0   │
              │ billing.py   │   │ smart_parking │
              │ plate.py     │   │ 7 张表         │
              │ response.py  │   └───────────────┘
              └──────┬───────┘
                     │
         ┌───────────▼───────────┐
         │ hyperlpr3 + onnxruntime│
         │ ONNX 权重（本地加载）   │
         └───────────────────────┘
```

---

## 常见问题

### mysqlclient 安装失败（Windows）

Windows 下编译 mysqlclient 需要 Visual C++ Redistributable。推荐先安装：
```
pip install mysqlclient==2.3.0
```
如仍失败，先去微软官网安装 [Microsoft Visual C++ 2015-2022 Redistributable](https://learn.microsoft.com/zh-cn/cpp/windows/latest-supported-vc-redist)。

### `ModuleNotFoundError: No module named 'hyperlpr3'`

确认使用的是 Python 3.10 的 conda 环境（`hrms3_10`），hyperlpr3 仅在该环境中安装过：
```powershell
& "E:\Anaconda\envs\hrms3_10\python.exe" -c "import hyperlpr3; print(hyperlpr3.__version__)"
```

### 车牌识别结果乱码 / 识别不到

hyperlpr3 首次调用会懒加载 ONNX 权重，请确认目录 `models/hyperlpr3/20230229/onnx/` 下有 4 个 `.onnx` 文件。也可在 settings 中调高 `PLATE_CONFIDENCE_THRESHOLD`（默认 0.8）。

### 启动时报 `Unknown database 'smart_parking'`

先执行 `create database smart_parking default charset utf8mb4;`，再 `python manage.py migrate`。

---

## 后续可扩展方向

- [ ] 角色权限严格隔离：`role_required(['admin'])` 装饰器限制计费规则、车辆删除等敏感接口
- [ ] 操作日志独立展示页面
- [ ] 月卡到期提醒（定时任务 / Celery Beat）
- [ ] 车辆进场提醒 WebSocket 推送
- [ ] Docker / Docker Compose 一键部署
- [ ] 识别置信度阈值可在线配置（当前硬编码在 settings）
