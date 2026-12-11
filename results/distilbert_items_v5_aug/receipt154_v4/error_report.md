# v5 模型错误分析（真实小票 452 条）

模型 `distilbert_items_v5_aug` 的训练数据不含真实小票。452 条可计分商品中预测正确 286 条，错误 166 条，准确率 63.3%。

错误原因由人工逐条归类，每条只归入最主要的一个原因。

## 1. 错误原因

|原因|条数|占全部错误|说明|
|---|---:|---:|---|
|重度缩写、截断或 OCR 错字|47|28%|关键词被缩成几个辅音、被行宽截断或被 OCR 读错|
|只有品牌名或店内代号|42|25%|文字里没有任何表示商品类型的词，只能靠认识品牌|
|菜名被食材词带偏|34|20%|菜名里的 pork、potato、corn、coke 等词把预测拉向了对应的食材或饮料类|
|文字清楚，但词汇没见过|23|14%|文字完整可读，训练数据里没有这类说法|
|落在相邻类别的边界上|20|12%|文字能读懂，但两个类别靠销售形态区分，文字上看不出来|

## 2. 各类别的错误

|真实类别|测试条数|错误条数|错误率|最常被错判成|
|---|---:|---:|---:|---|
|N01 水果|27|3|11%|非食品（1）、饮料（1）|
|N02 新鲜蔬菜|36|3|8%|冷冻蔬菜（2）、方便面罐头零食（1）|
|N03 冷冻蔬菜|16|3|19%|饮料（1）、水果（1）|
|N04 肉禽水产|36|12|33%|熟食餐食（5）、乳蛋豆腐（2）|
|N05 乳蛋豆腐|39|17|44%|非食品（5）、饮料（4）|
|N06 面包谷物|14|7|50%|乳蛋豆腐（2）、饮料（2）|
|N07 甜点冰淇淋|31|14|45%|面包谷物（6）、调味品（2）|
|N08 方便面罐头零食|21|16|76%|甜点冰淇淋（5）、调味品（4）|
|N09 饮料|38|5|13%|水果（2）、乳蛋豆腐（1）|
|N10 调味品|10|9|90%|方便面罐头零食（4）、肉禽水产（3）|
|N11 熟食餐食|124|53|43%|肉禽水产（24）、新鲜蔬菜（6）|
|N12 非食品|60|24|40%|熟食餐食（12）、乳蛋豆腐（2）|

## 3. 最常见的错判方向

|真实类别|预测类别|条数|例子|
|---|---|---:|---|
|熟食餐食|肉禽水产|24|`Twice Cooked Pork Szechuan Style`；`Napa Cabbage W. Dry Prawn`；`E24 Spicy Prawn Dry Pot (Spicy)`|
|非食品|熟食餐食|12|`Shuttlecock-Nylon (CRCE)`；`Shuttlecock-Feather (CRCE)`；`BOWL`|
|甜点冰淇淋|面包谷物|6|`PUDDING`；`Black Sesame Nuts Rice Ball`；`LKF Rice Ball Sesame Paste`|
|熟食餐食|新鲜蔬菜|6|`V07. Spicy And Sour Sliced Potatoes`；`Spicy And Sour Sliced Potatoes`；`Lnirces`|
|方便面罐头零食|甜点冰淇淋|5|`NISSIN CUP`；`MARUCHAN CUP 041789001250`|
|乳蛋豆腐|非食品|5|`GV RF 2 HG`；`SITE MERCH`；`GV RF HG`|
|熟食餐食|饮料|5|`JD SEC BSC 4`；`HOT DOG/COKE`；`LG Panini`|
|熟食餐食|方便面罐头零食|5|`G18.spicy Dry Pot With Frog Legs`；`LG Pasta ( 1 topping`；`LG Pasta`|
|肉禽水产|熟食餐食|5|`GG BEEF`；`UNAGI KABAYAKI`；`BUTTERFLY CHOPS`|
|方便面罐头零食|调味品|4|`NISSIN BLOCK 070662010030`；`NISSIN BL0CK 070662010020`；`HOR pREmIuM SoMEN`|
|熟食餐食|非食品|4|`ValueSpicyPep`；`GVHOMESTYLE`；`Nugget 10pc`|
|乳蛋豆腐|饮料|4|`GRADE A MED 18PK EG`；`GV NAT SR CM`|

## 4. 各原因在各类别中的分布

|真实类别|菜名被食材词带偏|只有品牌名或店内代号|重度缩写、截断或 OCR 错字|落在相邻类别的边界上|文字清楚，但词汇没见过|
|---|---:|---:|---:|---:|---:|
|N01 水果|||2||1|
|N02 新鲜蔬菜|||1|2||
|N03 冷冻蔬菜|||3|||
|N04 肉禽水产||1|6|4|1|
|N05 乳蛋豆腐||8|9|||
|N06 面包谷物||6|1|||
|N07 甜点冰淇淋||1|2|8|3|
|N08 方便面罐头零食||12|1|1|2|
|N09 饮料||2|3|||
|N10 调味品||2|4|1|2|
|N11 熟食餐食|34|2|5|4|8|
|N12 非食品||8|10||6|

## 5. 错误商品清单

相同文字、相同预测的商品合并为一行。“核实名称”是复核时确认的真实商品名，没有则留空。置信度是模型对错误预测的把握。

### 重度缩写、截断或 OCR 错字（47 条）

|小票文字|核实名称|真实类别|预测类别|置信度|条数|页码|
|---|---|---|---|---:|---:|---|
|`TROP FRUIT`|新鲜绿奇异果|水果|饮料|0.56|1|100|
|`BACK`|GRAPES BLACK|水果|非食品|0.45|1|20|
|`Prine Carottse 21b`||新鲜蔬菜|方便面罐头零食|0.39|1|141|
|`GV BFLOR 12`||冷冻蔬菜|水果|0.42|1|39|
|`GV BFL0R 12 078742237320`||冷冻蔬菜|饮料|0.53|1|16|
|`BFLOR 12`||冷冻蔬菜|非食品|0.59|1|51|
|`GV BACN`||肉禽水产|水果|0.51|1|9|
|`CHOICE PETITE SIRLIO`||肉禽水产|冷冻蔬菜|0.65|1|117|
|`GV 60-80 RW`||肉禽水产|乳蛋豆腐|0.27|1|16|
|`OM CHS HOT D`||肉禽水产|乳蛋豆腐|0.85|1|24|
|`BONLS RIBEVE CHP`||肉禽水产|方便面罐头零食|0.97|1|129|
|`CHOICE BNLS CHUCK DE`||肉禽水产|熟食餐食|0.45|1|122|
|`GV WH0LE GAL 078742159030`||乳蛋豆腐|冷冻蔬菜|0.97|1|16|
|`CHO KL 4PK`||乳蛋豆腐|甜点冰淇淋|0.88|1|22|
|`GRADE A MED 18PK EG`||乳蛋豆腐|饮料|0.39|3|28、31、122|
|`GV NAT SR CM`||乳蛋豆腐|饮料|0.80|1|149|
|`GVGRK LT VAN 078742049930`||乳蛋豆腐|熟食餐食|0.24|1|8|
|`GV RF 2 HG`||乳蛋豆腐|非食品|0.73|1|22|
|`GV RF HG`||乳蛋豆腐|非食品|0.23|1|24|
|`COUNTY MARKET ITALI`|County Market Italian Bread|面包谷物|乳蛋豆腐|0.68|1|30|
|`FD LOAF`||甜点冰淇淋|面包谷物|0.89|1|91|
|`6PK SQUARE RED VELVE`||甜点冰淇淋|饮料|0.32|1|131|
|`DOR 10G`|Doritos Chili Limon Tortilla Chips|方便面罐头零食|非食品|0.51|1|59|
|`OLD ORCH GRAPEFT`||饮料|乳蛋豆腐|0.37|1|42|
|`GG W TER`||饮料|面包谷物|0.64|1|95|
|`2RDBUL`||饮料|调味品|0.39|1|60|
|`SMK STBY PRE`||调味品|肉禽水产|0.92|1|23|
|`SSMKR APLE`||调味品|肉禽水产|0.92|2|39、51|
|`LKK PD OYSTER SC`||调味品|方便面罐头零食|0.66|1|37|
|`Lnirces`|3 Entrees|熟食餐食|新鲜蔬菜|0.44|1|150|
|`4item`||熟食餐食|甜点冰淇淋|0.34|1|69|
|`JD SEC BSC 4`|Jimmy Dean Sausage, Egg & Cheese Biscuit（4 个装）|熟食餐食|饮料|0.96|1|24|
|`JINGA JPN STY SWD`|Jinga Japanese Style Seaweed Salad|熟食餐食|调味品|0.43|1|111|
|`ValueSpicyPep`|ValueSpicyPep Sub|熟食餐食|非食品|0.90|1|21|
|`BOWI.`||非食品|水果|0.28|1|39|
|`HD&SHLDRS CLASSI`||非食品|肉禽水产|0.63|1|128|
|`DV INT RE CD`||非食品|乳蛋豆腐|0.36|1|34|
|`SPARKLE 6 DR WHTE PA`||非食品|甜点冰淇淋|0.53|1|131|
|`003040999 FEBRI E`||非食品|方便面罐头零食|0.56|1|58|
|`AMITY WMNS FLP`||非食品|饮料|0.33|1|140|
|`BH ROLL`||非食品|熟食餐食|0.98|1|149|
|`BW I ROLL`||非食品|熟食餐食|0.98|1|149|
|`BWI ROLL`||非食品|熟食餐食|0.98|1|149|
|`S EVRDY BASKET FILTE`||非食品|熟食餐食|0.40|1|119|

### 只有品牌名或店内代号（42 条）

|小票文字|核实名称|真实类别|预测类别|置信度|条数|页码|
|---|---|---|---|---:|---:|---|
|`Goo &Gather`|Good & Gather 墨西哥辣椒切达奶酪鸡肉香肠|肉禽水产|甜点冰淇淋|0.38|1|93|
|`FAIRLIFE`||乳蛋豆腐|水果|0.26|1|126|
|`ORG VALLY UHT WHOLE`||乳蛋豆腐|新鲜蔬菜|0.38|2|133、134|
|`Sargeno`||乳蛋豆腐|方便面罐头零食|0.94|1|95|
|`Sargento`||乳蛋豆腐|方便面罐头零食|0.40|1|91|
|`LIFEWAY`|Lifeway 覆盆子低脂开菲尔发酵乳|乳蛋豆腐|非食品|0.98|1|109|
|`SITE MERCH`|Chobani 覆盆子柠檬希腊酸奶|乳蛋豆腐|非食品|0.41|2|24、34|
|`POST SOLD CRISE`|POST GOLD CRISP|面包谷物|乳蛋豆腐|0.64|1|20|
|`OrEo PUFFS`||面包谷物|方便面罐头零食|0.35|1|51|
|`Oreo PUFFS`||面包谷物|方便面罐头零食|0.35|1|39|
|`ACE COUNTRY`|ACE Bakery Country White Bread|面包谷物|饮料|0.45|1|22|
|`LEWIS MIXED SEED`|Lewis Bake Shop Multi-Seed Bread|面包谷物|饮料|0.44|1|119|
|`GOLD MEDAL`|Gold Medal All Purpose Flour|面包谷物|非食品|0.25|1|65|
|`288070477 HAAGEN DAZS`||甜点冰淇淋|方便面罐头零食|0.44|1|105|
|`MARUCHAN CUP 041789001250`||方便面罐头零食|甜点冰淇淋|0.89|1|16|
|`NISSIN CUP`||方便面罐头零食|甜点冰淇淋|0.66|4|16、16、16、23|
|`BIBIGO`|Bibigo 韩式烧烤味即食拌面|方便面罐头零食|饮料|0.57|1|123|
|`RITZ`||方便面罐头零食|饮料|0.79|1|24|
|`NISSIN`||方便面罐头零食|调味品|0.46|1|123|
|`NISSIN BL0CK 070662010020`||方便面罐头零食|调味品|0.51|1|16|
|`NISSIN BLOCK 070662010030`||方便面罐头零食|调味品|0.60|1|16|
|`HOT CHICKEN`|Nissin Hot & Spicy Chicken Bowl Noodles|方便面罐头零食|熟食餐食|0.98|1|123|
|`SIMPLY`|Cheetos Simply White Cheddar Puffs|方便面罐头零食|非食品|0.25|1|98|
|`GTS GOLDEN PINEAPPLE`|GT’s SYNERGY Golden Pineapple Kombucha|饮料|水果|0.93|1|132|
|`TR0PICANA`||饮料|水果|0.53|1|92|
|`SKIPPY RD FA 037600104990`||调味品|方便面罐头零食|0.56|2|39、51|
|`GVHOMESTYLE`|Great Value Homestyle Waffles|熟食餐食|非食品|0.36|2|39、51|
|`HANES ATHLET`||非食品|新鲜蔬菜|0.59|1|57|
|`Studo Artfct`||非食品|乳蛋豆腐|0.52|1|92|
|`Deal worthy`||非食品|面包谷物|0.18|1|57|
|`Scotch`||非食品|饮料|0.74|1|89|
|`Ro0m Essntls`||非食品|调味品|0.24|1|96|
|`253060031 up & L`||非食品|熟食餐食|0.58|1|59|
|`253060323 up & Lp S9`||非食品|熟食餐食|0.78|1|59|
|`JAPONESQUE`||非食品|熟食餐食|0.69|1|154|

### 菜名被食材词带偏（34 条）

|小票文字|核实名称|真实类别|预测类别|置信度|条数|页码|
|---|---|---|---|---:|---:|---|
|`Spicy And Sour Sliced Potatoes`||熟食餐食|新鲜蔬菜|0.56|1|49|
|`V07. Spicy And Sour Sliced Potatoes`||熟食餐食|新鲜蔬菜|0.49|4|40、45、48、50|
|`SEASONEDI CORN`||熟食餐食|冷冻蔬菜|0.91|1|129|
|`VEGETABLE CRUNCHY RO`||熟食餐食|冷冻蔬菜|0.68|1|131|
|`B1 Crispy Pork In Sweet & Sour Glaze`||熟食餐食|肉禽水产|0.49|1|81|
|`Braised Pork Feet`||熟食餐食|肉禽水产|0.93|1|82|
|`Breaded Tilapia In Sweet & Sour Sauce`||熟食餐食|肉禽水产|0.93|1|73|
|`Classica Herbal Beef Bone Broth`||熟食餐食|肉禽水产|0.63|5|52、53、54、102、106|
|`D6 Chef Special Fish Fillet In Spicy Sauce`||熟食餐食|肉禽水产|0.83|2|80、81|
|`E24 Spicy Prawn Dry Pot (Spicy)`||熟食餐食|肉禽水产|0.46|2|19、114|
|`Ib Classica Herbal Beef Bone Broth`||熟食餐食|肉禽水产|0.70|5|101、110、116、124、130|
|`Lemon Garlic Scampi Shrimp`||熟食餐食|肉禽水产|0.68|1|79|
|`Napa Cabbage W. Dry Prawn`||熟食餐食|肉禽水产|0.76|3|19、114、120|
|`Spicy Crispy Dried Anchovies(spicy)`||熟食餐食|肉禽水产|0.68|1|85|
|`Twice Cooked Pork Szechuan Style`||熟食餐食|肉禽水产|0.91|1|18|
|`Value Ham&Salami Suh`||熟食餐食|肉禽水产|0.88|1|46|
|`HOT DOG/COKE`||熟食餐食|饮料|0.84|2|72、88|
|`Beef w.Chili Oil Sauce`||熟食餐食|调味品|0.83|1|18|

### 文字清楚，但词汇没见过（23 条）

|小票文字|核实名称|真实类别|预测类别|置信度|条数|页码|
|---|---|---|---|---:|---:|---|
|`CARA CARA 3 LB`||水果|甜点冰淇淋|0.40|1|118|
|`EYE OF ROUND /SHAB`||肉禽水产|非食品|0.98|1|111|
|`MONAKA STRWBERY`||甜点冰淇淋|水果|0.98|1|111|
|`MT MOCHI GREEN TEA`||甜点冰淇淋|饮料|0.99|1|111|
|`MT MOCHI VANAILLA`||甜点冰淇淋|熟食餐食|0.82|1|111|
|`EE MEDIUM SHELLS`||方便面罐头零食|肉禽水产|0.51|1|31|
|`HOR pREmIuM SoMEN`||方便面罐头零食|调味品|0.66|1|38|
|`GV GRD CUMIN 078742259170`||调味品|冷冻蔬菜|0.77|1|34|
|`EE CORN OIL`||调味品|方便面罐头零食|0.59|1|30|
|`Northeast Malatang`||熟食餐食|水果|0.69|1|127|
|`Nugget`||熟食餐食|乳蛋豆腐|0.23|1|113|
|`Bi bim bab`||熟食餐食|甜点冰淇淋|0.96|1|12|
|`McDouble M) Deal`||熟食餐食|甜点冰淇淋|0.25|1|112|
|`G18.spicy Dry Pot With Frog Legs`||熟食餐食|方便面罐头零食|0.76|1|40|
|`LG Panini`||熟食餐食|饮料|0.84|1|86|
|`MoDouble Ml Deal`||熟食餐食|饮料|0.51|1|103|
|`Nugget 10pc`||熟食餐食|非食品|0.61|1|107|
|`GOODWIPES`||非食品|水果|0.62|1|118|
|`BOWL`||非食品|熟食餐食|0.96|1|51|
|`Shuttlecock-Feather (CRCE)`||非食品|熟食餐食|0.85|2|2、67|
|`Shuttlecock-Nylon (CRCE)`||非食品|熟食餐食|0.55|1|2|
|`Squash Ball (CRCE)`||非食品|熟食餐食|0.97|1|68|

### 落在相邻类别的边界上（20 条）

|小票文字|核实名称|真实类别|预测类别|置信度|条数|页码|
|---|---|---|---|---:|---:|---|
|`BEANS GREEN`||新鲜蔬菜|冷冻蔬菜|0.83|1|122|
|`LEAF LET GREEN`||新鲜蔬菜|冷冻蔬菜|0.75|1|119|
|`BUTTERFLY CHOPS`||肉禽水产|熟食餐食|0.97|1|117|
|`GG BEEF`||肉禽水产|熟食餐食|0.52|1|91|
|`PORK RIB CHOPS`||肉禽水产|熟食餐食|0.96|1|129|
|`UNAGI KABAYAKI`|蒲烧鳗鱼（零售水产）|肉禽水产|熟食餐食|0.78|1|111|
|`Black Sesame Nuts Rice Ball`||甜点冰淇淋|面包谷物|0.72|1|66|
|`LKF Rice Ball Sesame Paste`||甜点冰淇淋|面包谷物|0.83|2|66、66|
|`PUDDING`||甜点冰淇淋|面包谷物|0.47|1|8|
|`SORBET`||甜点冰淇淋|面包谷物|0.66|1|118|
|`Coconut Jelly`||甜点冰淇淋|调味品|0.92|2|80、81|
|`TWSTD CHURRO`||甜点冰淇淋|熟食餐食|0.67|1|88|
|`GG BEANS`|Good & Gather 低钠有机黑豆罐头|方便面罐头零食|新鲜蔬菜|0.71|1|91|
|`Lee Chicken Broth Mix 8oz`||调味品|熟食餐食|0.72|1|41|
|`LG Pasta`||熟食餐食|方便面罐头零食|0.97|3|75、76、87|
|`LG Pasta ( 1 topping`||熟食餐食|方便面罐头零食|0.95|1|74|
