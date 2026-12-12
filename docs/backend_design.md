# 后端接入商品分类模型 v12

`main` 分支上已经有可运行的后端（`src/receipt_api.py`、`receipt_service.py` 等）和前端，启动方法和接口见 `main` 上的 `docs/backend.md`。本文只说明**怎样把其中的旧分类器 v1.1 换成最终版本 v12**。模型和成绩见 [experiment_summary.md](experiment_summary.md)。

## 1. 需要改什么

| 位置 | 现在 | 改成 |
|---|---|---|
| `receipt_classifier.py` | 只输入商品名，标签必须是 C01–C12 | 输入整张小票的商品、店名和价格，标签为 N01–N12（第 2 节） |
| `receipt_service.py` | 逐个传商品名；默认模型是 v1.1 | 传店名原文和价格（第 3 节）；默认模型改为 v12 |
| `receipt_assembly.py` | 类别为 C01–C12，版本 `receipt-12-v2` | 类别为 N01–N12，并换一个新的版本号，如 `receipt-12-v4` |
| 前端 `categories.ts`、`types.ts`、`api.ts`、`domain.ts`、`demo.ts` 及测试 | C01–C12，`receipt-12-v2` | 与后端一致（第 4 节） |
| `requirements-backend.txt` | 没有 `pyarrow` | 加上 `pyarrow`，分类脚本导入时需要 |

## 2. 分类代码

部署种子 443 的模型，它在验证集上的 Macro-F1 是三个种子中最高的。

```python
import sys
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

sys.path.insert(0, "scripts/classification")
from build_store_input import model_text, segmenter
from item_prices import Prices
from postprocess_items import Brands, StoreTypes, adjust


class ItemClassifier:
    def __init__(self, model_dir="models/distilbert_items_v12_s443"):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
        self.model = AutoModelForSequenceClassification.from_pretrained(
            model_dir, local_files_only=True).eval().to(self.device)
        self.segment, self.brands, self.prices = segmenter(), Brands(), Prices()
        self.stores = StoreTypes(Path("data/store_types/store_keywords_learned.json"))

    @torch.inference_mode()
    def __call__(self, store, items):
        """store: 小票上所有 MERCHANT 文字；items: [{"text": 商品名, "price": 金额或 None}]"""
        if not items:
            return []
        texts = [model_text(i["text"], store, self.segment) for i in items]
        batch = self.tokenizer(texts, padding=True, truncation=True, max_length=96,
                               return_tensors="pt").to(self.device)
        probs = self.model(**batch).logits.float().softmax(1).cpu().tolist()
        receipt = dict(merchant=store, items=[dict(i, probs=p) for i, p in zip(items, probs)])
        return [dict(category=r["label"], confidence=max(r["probs"]))
                for r in adjust(receipt, self.brands, self.stores, prices=self.prices)]
```

从仓库根目录启动，代码中的路径都是相对路径。

**验收标准：** 452 条测试商品应答对 340 条。已在 transformers 4.57.3 和 torch 2.3.1 上通过；后端使用的 torch 2.6.0 还没有测过。

**运行时需要的文件：**

| 文件 | 用途 |
|---|---|
| `models/distilbert_items_v12_s443/`（约 257 MB，不进 Git，另行传给组员） | 分类模型 |
| `data/brand_table/brands.json` | 品牌词典 |
| `data/store_types/store_keywords_learned.json` | 店铺关键词 |
| `data/price_table/prices.json` | 各类别的价格规律 |
| `data/classification_v3_space/word_counts.json` | 恢复店名中缺失的空格 |

## 3. 传给模型的内容

- **商品：** 一次传入整张小票的全部商品。小票上下文需要参考其他商品，不能逐条调用。
- **店名：** 传小票上**全部** `MERCHANT` 文字，按顺序用空格拼接。不要用 `receipt["store"]`：它在有多个候选时为空，154 页中只有 24 页有值。
- **价格：** 单位是元，不是美分，没有时传 `None`。建议用 `item_prices.page_prices` 从 `ocr.json` 读取，与测试时一致。它需要 0–1000 的归一化坐标，而后端商品的 `box` 是像素，要先换算。

## 4. 12 个类别

新旧编号不是一一对应，**不能只改前缀**。例如旧 C06 拆成了 N06 和 N07，旧 C10、C11 合并成了 N11。完整定义见 [label_scheme_v4.md](label_scheme_v4.md)。

| 编号 | 中文 | 建议的英文名 |
|---|---|---|
| N01 | 新鲜水果 | Fruit |
| N02 | 新鲜蔬菜 | Vegetables |
| N03 | 冷冻蔬菜 | Frozen vegetables |
| N04 | 肉禽水产 | Meat & seafood |
| N05 | 乳制品、鸡蛋与豆腐 | Dairy, eggs & tofu |
| N06 | 面包、谷物与粮食 | Bread & grains |
| N07 | 甜点、糖果与冰淇淋 | Sweets & ice cream |
| N08 | 方便面、面食、罐头与零食 | Noodles, canned food & snacks |
| N09 | 饮料 | Drinks |
| N10 | 调味品、酱料与食用油 | Condiments & oils |
| N11 | 熟食与餐食 | Prepared meals |
| N12 | 非食品 | Non-food |

浏览器中已保存的旧小票仍是 C 编号，更换后会显示不出类别，需要清空或转换。

## 5. 接入时会遇到的问题

以下数字来自把 `main` 上的配对代码用在现有 154 页识别结果上。

1. **大部分商品配不到金额。** 517 行真实商品中只有 51 行有金额，而前端要求每件商品都有金额才能确认小票。主要有三个原因：
   - `money()` 不接受带税标的金额，如 `2.37 N`。
   - `T`、`F`、`1` 等文字被识别为 `QUANTITY`，代码因此放弃了这一行的金额。
   - 相邻两行靠得太近，一个金额同时对上了两件商品。
2. **约一半的行不是商品。** 共 1,156 行，真实商品占 517 行。去掉不含连续两个英文字母的行后剩 982 行，真实商品一行不少。
3. **“需核对”标记会覆盖几乎所有商品。** 没有金额，或金额的标签是 `ITEM_PRICE_UNSPECIFIED`，都会触发核对提示，而绝大多数商品金额都是这个标签。建议把“类别不确定”和“金额不确定”分开标记。
4. **置信度阈值建议从 0.70 提高到 0.85。** 测试集上 69% 的商品达到 0.85，其中 91.1% 分类正确。

## 6. 隐私

小票可能含姓名、卡号后四位、地址和店员邮箱。图片和识别结果只保存在本地，不要提交到公开仓库，日志中也不要记录小票文字。
