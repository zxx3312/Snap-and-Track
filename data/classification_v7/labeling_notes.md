# v7 补充数据：WildReceipt 超市商品

`wildreceipt_added.jsonl` 是从 WildReceipt 超市、药妆店和综合零售店小票中人工标注的 572 条商品行。`data/classification_v7` 由 `data/classification_v5` 加上这些行组成，合并脚本为 `scripts/classification/add_wildreceipt_items.py`。

## 来源

- 按店名筛选英语小票：Walmart、Target、Costco、Sam's Club、Aldi、Kroger / King Soopers、Safeway、Albertsons、Publix、Meijer、H-E-B、Food Lion、Hannaford、Giant Eagle、ShopRite、Whole Foods、Trader Joe's、CVS、Walgreens、Rite Aid、Dollar Tree、Circle K、7-Eleven、Tesco、Morrisons、Waitrose、Sainsbury's、ASDA、Co-op、Coles、澳洲 Aldi，以及几家独立杂货店。
- WildReceipt 的 train 和 test 两部分都使用。重复照片按图片哈希去除，带小费行的小票跳过。
- 规范化文本已在 v5 中出现的行跳过（709 行），新候选内部的重复行也只保留一条。
- 共审阅 841 条候选：收录 572 条，剔除 269 条。

## 剔除的行

- 费用、押金、优惠券、付款行和部门代码，如 `DEPOSITFEE`、`MASTERCARD`、`-GrA`。
- 认不出具体商品的缩写，如 `GRMN6PK`、`TOTAL03`、`CCOMINIBF`。
- N01–N12 方案未覆盖、训练集里也没有先例的品类：冷冻或干制水果、植物奶、橄榄和腌菜、糖、小苏打和泡打粉、咖啡豆和茶包、谷物棒和蛋白棒、干豆类、高汤和汤、冲调饮料粉。
- 类别取决于保存状态、但状态无法确定的商品，如 `PETITSPOIS`、`FISHFINGERS`、`GVFRIES`。
- 店名误匹配进来的一家餐厅和一家自行车合作社。

## 边界商品的归类

| 商品类型 | 类别 | 依据 |
| --- | --- | --- |
| 鱼罐头、肉罐头、豆类和蔬菜罐头 | N08 | 方案规定罐头属于货架包装食品 |
| 原味或烘烤坚果、什锦果仁、爆米花 | N08 | 包装咸味零食 |
| 鹰嘴豆泥、莎莎酱、蘸酱、坚果酱、果酱、人造黄油、猪油 | N10 | 涂抹酱、酱料和油脂 |
| 墨西哥饼皮、卷饼皮、贝果、土豆饼 | N06 | 面包类 |
| 冷冻华夫饼、冷冻披萨、冷冻芝士通心粉、冷冻饺子、即食米饭 | N11 | 与测试集一致（`GVHOMESTYLE` 华夫饼标为 N11），也符合 v4 方案 |
| 盒装晚餐套装（Hamburger Helper） | N08 | 货架意面类商品 |
| 风味奶、蛋酒 | N05 | 现有数据把风味奶标为 N05 |
| 口香糖、薄荷糖、水果软糖、棉花糖 | N07 | 糖果 |
| 宠物食品和零食、鲜花、维生素和药品 | N12 | 本方案中属于非食品 |
| 超市自有品牌切碎西兰花（`ALBCHOPBROCCOLI`）、IQF 鸡柳 | N03、N04 | 以冷冻形式出售 |

## 网上核实的条目

| 小票文字 | 核实结果 | 类别 |
| --- | --- | --- |
| `38480ORGNCBSTHG`（Costco） | Costco 商品号 38480 是新鲜有机去骨去皮鸡腿肉 | N04 |
| `SCCAPEACH`、`SCCASTRBRY`、`SCCAKWSTBY`（Walmart） | Walmart 自有品牌 Clear American 气泡水，有这几种口味 | N09 |
| `PMGRBLUE1L`（Walmart） | 1 升饮料，同票有瓶子押金行；Walmart 有售 1 升 Clear American 蓝莓味 | N09 |
| `DGTHINPEPMUSHBCN` | DiGiorno 薄底产品都是冷冻披萨 | N11 |
| `AFICECREAMFN`（Target） | Archer Farms 是 Target 原自有品牌，出售冰淇淋 | N07 |
| `HTSCHNKGARLIC`、`35250CkrBrownRice100g`、`DOLEHRTDLGHT8`、`CAFESTEAMER` | 无法确认（意面酱还是番茄罐头不确定；或查不到商品） | 剔除 |

## 单词边界

WildReceipt 的商品行没有空格，如 `GVBRNSUGAR`。这批数据由标注者写出带空格的版本，存在 `spaced_item_text` 字段，如 `GV 2 RF MLK`。写法只允许插入空格，并用规范化文本比对确认字符未变。`build_receipt_style.py` 会优先使用这个字段，不再调用自动分词器，因为自动分词器切不开缩写。
