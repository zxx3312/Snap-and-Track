# DistilBERT 训练数据标签复核

本版以 `data/classification_v1_1` 为底稿，按[真实小票人工复核单](../../runs/paddle_layout_20261209_202137_053ddb/receipt154_review_60.md)的裁定更新。训练和验证仍来自 WildReceipt 与 Open Food Facts。154 页小票仅用于定义类别口径。

|变动|训练|验证|
|---|---:|---:|
|原有商品数|3750|666|
|原有商品改标|256|45|
|暂缓使用误导性输入|1|0|
|从旧版 withheld 中恢复|1|0|
|从 WildReceipt 待复核商品区纳入|38|9|
|当前商品数|3788|675|

## 口径与依据

- C07 包含普通罐装食品、零售预制菜、包装咸味零食和包装方便主食。训练集中 20 条原 C03、4 条原 C06 调整为 C07。例如，高粱花椰菜膨化球的主体是高粱粉；罗勒鸡肉红米饭是一份配好的零售主食。巧克力豆饼干、早餐谷物和普通干米继续按 C06 处理。轻调味且仍以冷冻蔬菜为主体的商品继续按 C03 处理。
- 同一商品可能同时具有冷冻和罐装目录标签。七种混合蔬菜有零售资料确认是罐头，归 C07。Pictsweet 整根四季豆的条码在冷冻食品清单中有记录，归 C03。[混合蔬菜](https://www.hy-vee.com/aisles-online/p/2970337/thats-smart-mixed-vegetables) · [四季豆条码与冷冻食品清单](https://www.azdhs.gov/documents/prevention/azwic/foods/frozen-vegetables.pdf#page=27)
- 按最新人工裁定，明确属于食品罐头的商品全部归 C07，包括金枪鱼、沙丁鱼及火鸡罐头。按目录明确的罐头分类、包装或原票品名判断；发现袋装、杯装、冷藏托盘等相反证据时单独检查。食用油、调味粉使用金属容器不改变其商品主体。
- C08 纳入独立出售的即饮茶、运动饮料和能量饮料。恢复的 WildReceipt 样本都能对应原始商品标注区域；排除茶包、可能为套餐的 afternoon tea、未确认独立销售的续杯，以及与食品混淆的关键词匹配。发酵乳饮料保留 C05。
- C10、C11 按销售形态区分。已核对训练中的这两类品名。原先因独立计价、套餐组成不清而暂缓的记录没有仅凭“Set”或“Dinner”重新纳入。本次 C10 和 C11 的训练条数仍为 59 和 109。
- 一条英文输入写作 Sushi Rice Cooked，但相同条码对应需烹煮的大米。该条退出监督训练。[同条码商品和烹煮说明](https://www.foodland-express.com/sushi-rice/sushi-rice-obento-1-kg/)

## 校验与使用

按新规则筛查两个原始划分中的全部 4416 条数据，回查 25 条 withheld 及 5440 条未映射 WildReceipt 区域；仅对本次规则涉及且证据明确的候选作变动。目录记录核对本地商品名称、原始分类标签，疑难项再核对同条码配料或零售资料。筛查不等于逐张原图人工复标。

[逐条变更记录](label_changes.jsonl)保存原标签、新标签、划分、来源定位及依据。[数据清单](manifest.json)保存类别分布和划分文件哈希。训练入口应指定 `--data data/classification_v2`。已重建 `distilbert_dataset`，通过训练脚本自带的标签顺序、逐行分词、输入掩码、商品名与来源组隔离校验。

## 鱼罐头分类核查

以下目录条目虽带罐头分类，但名称、包装或份量资料提供相反证据，本次保留零售肉类或水产类别。

|划分|来源|商品|
|---|---|---|
|train|food:0048000005571|Infusions cracked black pepper tuna infused with evoo|
|train|food:0048000003010|Chicken of the sea, to-go cups chunk white tuna in water|
|train|food:0854533003058|Wild caught albacore tuna|
|train|food:0034800002001|Wild Caught Sardines in Extra Virgin Olive Oil|
|train|food:0096619560271|TUNA STEAK|
|train|food:0036800471696|Wild Skipjack Light Tuna No Salt Added|
|train|food:0080000495235|Albacore white tuna in water pouch|
|train|food:0048000005519|Lemon & thyme wild caught tuna infused with extra virgin olive oil, herbs & spices|
|train|food:0041220768950|Light tuna lemon pepper|
|train|food:50171248|No Drain Fridge Pot Tuna Steak with a Little Sunflower Oil|
|train|food:0086600240145|Bumble bee, prime fillet, albacore tuna with chipotle & olive oil|
|train|food:4099100095777|Sweet and spicy chunk light tuna|
|train|food:9310768115689|Wild caught tuna in oil|
|train|food:0080000518026|Lightly marinated premium chunk light tuna, bold, tapatio with lime|
|train|food:0080000514240|Chunk Tuna In Water|
|train|food:0086600240909|Seasoned tuna|
|train|food:0688267571343|Light tuna|
|train|food:0086600240718|Sriracha seasoned tuna|
|train|food:9310768115719|Wild Caught Tuna Smoked Flavour|
|train|food:0080000495228|Wild Caught Albacore White Tuna In Water|
|train|food:0086600240121|Bumble bee, albacore tuna with jalapenos & olive oil|
|train|food:0194346154166|Spicy Thai Chili Chunk Light Tuna|
|train|food:0051933362574|Portside seafood co lemon & pepper light tuna|
|validation|food:5000169170052|Free Range Pork Chipolata|
