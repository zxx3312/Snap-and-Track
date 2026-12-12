# Snap-and-Track 前端需求与实现边界

## 已确认范围

- 从 `origin/main` 创建 `feature/receipt-frontend`，基线为 OCR 合并后的 `c82b62f`。
- 英文界面，保留商品原始文本。单用户、无需登录。
- 四个页面：上传首页、核对编辑、消费统计、历史记录。不做模型说明页。
- 核心流程：上传 / 示例 → 核对与修改 → 确认保存 → 统计 / 历史。

## 后端现状与影响

`src/receipt_ocr.py` 已完成 PaddleOCR → LayoutLMv3，输出 OCR 像素框、归一化字段框、字段候选、复核标记以及每页 `elapsed_seconds`。它还不是 HTTP 服务。`field_candidates` 不是交易明细，`ITEM_PRICE_UNSPECIFIED` 不能作为最终行金额。

现已增加 `src/receipt_api.py` 与 `src/receipt_service.py`：提供异步 HTTP 任务、保守的商品金额配对和分类器连接。启动方法与限制见 [backend.md](backend.md)。示例工作区仍使用合成数据；未配置后端时，个人工作区使用人工录入。真实识别失败会明确报错。154 张原始小票不能直接导入金额统计，必须经过配对和人工确认。

## 页面与验收标准

| 页面 | 本阶段行为 |
| --- | --- |
| Upload | 拖拽 / 选取 JPG、PNG、HEIC、PDF，手机相机入口；3 个合成示例；最近记录；真实识别使用任务状态，示例进度明确标注为模拟 |
| Review | 图片缩放、拖动、框与行双向选择；店名、日期、小计、税、总额可编辑；商品增删、名称/价格/类别修改；低分优先；金额差异提示；草稿与确认保存 |
| Insights | 本周、本月、自定义日期；仅已确认记录；总支出、票数、最高消费类别；12 类横向条形图；按周/月趋势及类别筛选；类别明细链接回原票 |
| History | 店名搜索、日期/类别/确认状态筛选；缩略图、日期、金额、商品数；重新编辑、删除确认、CSV 导出 |

## 数据约定

- `receipt_id`、`item_id` 稳定；`schema_version` 和 `category_schema_version` 独立。
- `source` 区分 `demo`、`manual`、`model`。两套工作区互不计入对方统计。
- 日期为当地日历 `YYYY-MM-DD`；货币本阶段为 USD。金额以整数 cents 保存，界面显示 dollars，避免浮点累加误差。
- 缺失金额 / 类别 / 分数 / 坐标为 `null`，不能伪造成 0 或高置信度。
- `original_name`、`predicted_category`、`confidence` 保留原始输出；可编辑 `name`、`final_category`。每次保存记录纠错历史（旧值、新值、时间），包括增删行。
- `box` 为原图像素 `[x1,y1,x2,y2]`，必须携带图像尺寸；后端将归一化框转换到实际预览图的坐标系。PDF / HEIC 由后端生成 PNG 预览；没有后端时保留文件并提供打开原件，不伪造位置框。
- 本地使用 IndexedDB 保存元数据及原始文件 Blob。数据只存在当前浏览器；CSV 可导出，清除网站数据会清空记录。
- 初版按用户提供的 C01–C12 定义实现，记录版本为 `receipt-12-v2`。整合新分类分支后，新小票及新示例改用 [N01–N12 v4 定义](label_scheme_v4.md)，记录版本为 `receipt-12-v4`。旧记录不改写，仍用旧类别编辑并在统计中单独显示。C06/C07 的拆分类别以及 v1.1 C04 的鱼罐头边界不能自动猜测，推理兼容层将这些分类留空并提示用户选择。

## 统计口径与核对

总支出使用已确认小票的 `total_cents`（含税）。类别图使用商品行金额（不含税），趋势在未选类别时采用小票总额、选类别时采用该类别商品金额。图表明确标明口径，避免类别金额与含税总额被误认为相等。

缺失关键字段、商品名/价格/类别时可以保存草稿，不能确认。商品金额与小计、小计+税与总额不一致时，必须显式确认差异后才允许保存为已确认。用户编辑已确认记录后重新确认。置信度 < 0.70 或未知时标记需核对；分数不是已校准正确率。

## 已实现的推理 API

设置 `VITE_API_BASE_URL` 后启用真实识别：

1. `POST /receipt-jobs`，multipart `file` → `{ "job_id": "..." }`。
2. `GET /receipt-jobs/:id` → `{ "status": "queued|running|complete|failed", "stage": "ocr|fields|pairing|classification", "error"?: "...", "receipt"?: Receipt }`。
3. `complete` 必须提供契约中的完整 Receipt；未知或缺失字段显式为空。不得将候选字段直接包装成最终商品。多页 PDF 暂不支持批量结果，服务端须明确拒绝多页文件，或让用户逐页上传。
4. 前端每 1.5 秒查询状态，支持取消、网络失败提示及 5 分钟超时。已知任务 ID 时请求 `DELETE /receipt-jobs/:id` 协作取消；当前模型调用会先结束。新增 `cancelled` 状态。预览图通过 API 获取并写入 IndexedDB，后端关闭后仍可查看。

Receipt 的可执行类型见 `frontend/src/types.ts`。保存/列表/删除编辑后小票仍由本地 repository 实现；将来可用 `GET /receipts`、`GET /receipts/:id`、`PUT /receipts/:id`、`DELETE /receipts/:id` 替换 repository；这些历史记录路由尚未实现。推理任务的原始文件和预测另存于后端 `runs/web/jobs/`。

## 实现顺序与验证

数据契约和本地存储 → 上传与编辑 → 示例和框联动 → 统计 → 历史及导出 → 桌面/窄屏验收。

验证重点：纠错不覆盖模型预测；只有确认数据参与统计；样例隔离；金额 cents 计算；日期边界；CSV 引号与公式注入处理；刷新后持久化；文件格式失败时可恢复；生产构建通过。真实 OCR 速度和未见小票端到端准确率需后端连通后再实测。
