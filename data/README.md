# 小票数据

日常标注、OCR 和模型评估统一读取 **`data/images/`**，共 **154 张 RGB JPG**。

```text
data/
├── images/                     # 154 张可直接使用的小票图片
│   ├── photo_IMG_*.jpg          # 103 张已检查边界的拍摄裁剪图
│   └── pdf_page_001…051.jpg     # PDF 中的 51 张不同图片
├── raw/
│   └── testdata/               # 103 张原始 HEIC，保留手机原文件名
├── testset.pdf                 # 原始 PDF，52 页，保留供追溯
├── metadata/
│   ├── crop_manifest.json      # HEIC 来源、裁剪四角坐标、尺寸和哈希
│   └── pdf_manifest.json       # PDF 来源页码、尺寸、重复页映射和哈希
└── README.md
```

## 图片约定

- 拍摄图片沿用已确认的裁剪结果，仅移动和增加 `photo_` 前缀，没有重新压缩。
- PDF 每页只有一张小票图片，直接按其内嵌分辨率提取，排除 PDF 排版白边。没有再次缩放、裁剪或重绘票面内容。
- 两批均为 `.jpg`、RGB、JPEG quality=95、无色度降采样。保留各自的像素尺寸和长宽比例，不将窄长小票拉伸成固定尺寸。
- PDF 第 **52 页与第 51 页完全相同**，均对应 `pdf_page_051.jpg`；来源清单保留两页记录。
- 只合并了像素完全相同的 PDF 页。同一张实体小票的不同拍摄、重印或不同支付联仍保留，尚未完成实体小票级分组。划分训练、验证和测试集时，同一张实体小票必须放在同一划分。
- 原照片中的褪色、折皱、遮挡和画面外缺失仍保留。该目录尚不包含人工字段标注。

## 来源与复现

`metadata` 中的 `source` 路径相对于仓库根目录，`output` 路径相对于 `data/images/`。裁剪四角依次为左上、右上、右下、左下，坐标基于 EXIF 转正后的原始尺寸。

- `scripts/crop_test_receipts.py`：直接从 HEIC 在内存中完成原先的 JPEG 转换，再按保留坐标导出裁剪图。依赖 numpy、opencv-python、Pillow、pillow-heif。`--analyze` 会重新检测边界并在 `tmp/receipt_review/` 生成检查图；`--export` 按现有清单导出，不再额外生成 PDF 或预览。
- `scripts/extract_receipt_pdf.py`：从原 PDF 提取 JPG，并合并完全重复页。依赖 Pillow、pypdf。目标文件已存在时拒绝覆盖。

已清理未裁剪的中间 JPG、边界检查图、前后对比图、PDF 页面渲染图、重复导出的合并 PDF 和空中间目录。原始 HEIC、源 PDF、最终图片和来源清单保留。

本目录的数据默认被 `.gitignore` 忽略；当前 data 分支中已有 103 张 HEIC 被 Git 跟踪，忽略规则不影响已跟踪文件。本次未提交或推送数据。
