# 154 页小票商品人工复核单

共 60 条，按小票页码排列。点击“原图”核对购买行，然后在“我的裁定”填写 C01–C12、范围外、非商品或待复核。需要时填写修订商品名及依据。请保留每条的 item_id，方便将裁定对应回 JSONL。

[查看完整标注规范](../../docs/item_labeling_guidelines.md)

C01 新鲜水果 · C02 新鲜蔬菜 · C03 冷冻蔬菜 · C04 零售肉禽水产及加工肉 · C05 乳制品、鸡蛋与豆腐 · C06 粮谷、烘焙与甜食

C07 面条与速食主食 · C08 果汁、饮用水、汽水与酒水 · C09 调味品、涂抹酱与食用油 · C10 现制肉禽水产菜肴 · C11 现制主食、汤菜与套餐 · C12 非食品生活用品

## 01 · 第 3 页 · `page_0003-2`

[原图](images/page_0003.png) · [字段标注图](page_0003/field_boxes.png)

- Layout 商品文字：`BIRDS [Y`
- 原标注备注：Brand alone does not establish product or frozen storage.
- 我的裁定：排除这道题
- 修订商品名（选填）：
- 裁定依据：

## 02 · 第 13 页 · `page_0013-4`

[原图](images/page_0013.png) · [字段标注图](page_0013/field_boxes.png)

- Layout 商品文字：`Lunch`
- 原标注备注：Dining admission says Lunch; meal contents unspecified.
- 我的裁定：C11 套餐
- 修订商品名（选填）：
- 裁定依据：

## 03 · 第 14 页 · `page_0014-6`

[原图](images/page_0014.png) · [字段标注图](page_0014/field_boxes.png)

- Layout 商品文字：`Lunch`
- 原标注备注：Dining admission says Lunch; meal contents unspecified.
- 我的裁定：C11 套餐
- 修订商品名（选填）：
- 裁定依据：

## 04 · 第 19 页 · `page_0019-38`

[原图](images/page_0019.png) · [字段标注图](page_0019/field_boxes.png)

- Layout 商品文字：`Stewed Pork Belly 8 Vermicelli`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：C10 肉类菜肴
- 修订商品名（选填）：
- 裁定依据：

## 05 · 第 22 页 · `page_0022-19`

[原图](images/page_0022.png) · [字段标注图](page_0022/field_boxes.png)

- Layout 商品文字：`CHO KL 4PK`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：这个是酸奶，归入乳制品
- 修订商品名（选填）：
- 裁定依据：

## 06 · 第 22 页 · `page_0022-23`

[原图](images/page_0022.png) · [字段标注图](page_0022/field_boxes.png)

- Layout 商品文字：`ACE COUNTRY`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：这个是超市面包，按照之前的规则，应该分到哪类
- 修订商品名（选填）：ACE Bakery Country White Bread
- 裁定依据：
- 官网核对（C06）：你确认是超市面包。Walmart 列有 ACE Country White，票面条码 890497000290 也与同款面包相符，按烘焙商品归类。 [Walmart · ACE Bakery](https://www.walmart.com/c/brand/ace-bakery)

## 07 · 第 24 页 · `page_0024-16`

[原图](images/page_0024.png) · [字段标注图](page_0024/field_boxes.png)

- Layout 商品文字：`SITE MERCH`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：C05乳制品，这个也是酸奶
- 修订商品名（选填）：Chobani 覆盆子柠檬希腊酸奶
- 裁定依据：
- 官网核对（C05）：Walmart 票面 818290015980 的前 11 位补 UPC 校验位得 818290015983，可在其他零售商交叉核实到 Chobani 酸奶。保留你的乳制品裁定。[Cub 商品页及 UPC](https://www.cub.com/store/cub/products/87256861-chobani-20g-protein-rasp-lemon-yogrt)

## 08 · 第 24 页 · `page_0024-24`

[原图](images/page_0024.png) · [字段标注图](page_0024/field_boxes.png)

- Layout 商品文字：`QUAKER`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：这个是麦片，C06
- 修订商品名（选填）：
- 裁定依据：

## 09 · 第 24 页 · `page_0024-43`

[原图](images/page_0024.png) · [字段标注图](page_0024/field_boxes.png)

- Layout 商品文字：`JD SEC BSC 4`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：这个是超市卖的早餐三明治，按照分类规则分配
- 修订商品名（选填）：Jimmy Dean Sausage, Egg & Cheese Biscuit（4 个装）
- 裁定依据：
- 官网核对（C07）：JD / SEC / BSC / 4 对应品牌、馅料、饼种和件数；官网说明为冷冻包装、微波加热食用的早餐三明治。 [Walmart](https://www.walmart.com/ip/133687986)

## 10 · 第 30 页 · `page_0030-11`

[原图](images/page_0030.png) · [字段标注图](page_0030/field_boxes.png)

- Layout 商品文字：`COUNTY MARKET ITALI`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：这个是超市卖的面包
- 修订商品名（选填）：County Market Italian Bread
- 裁定依据：
- 官网核对（C06）：你确认是面包，门店自有品牌及 Italian 品名也吻合。包装规格未从小票核实。 [County Market](https://shop.mycountymarket.com/store/my-county-market/products/28668576-my-county-market-italian-bread-22-oz)

## 11 · 第 33 页 · `page_0033-5`

[原图](images/page_0033.png) · [字段标注图](page_0033/field_boxes.png)

- Layout 商品文字：`GENERALMILLS`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：target的巧克力味早餐谷物球 C06
- 修订商品名（选填）：General Mills Cocoa Puffs
- 裁定依据：
- 官网核对（C06）：Target 商品编号 231-00-0983 对应巧克力味早餐谷物。 [Target](https://www.target.com/p/-/A-81875680)

## 12 · 第 33 页 · `page_0033-10`

[原图](images/page_0033.png) · [字段标注图](page_0033/field_boxes.png)

- Layout 商品文字：`VEG`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：冷冻西兰花块 C03
- 修订商品名（选填）：Good & Gather Frozen Cut Broccoli
- 裁定依据：
- 官网核对（C03）：Target 商品编号 270-00-0303 对应冷冻西兰花。 [Target](https://www.target.com/p/-/A-79397107)

## 13 · 第 34 页 · `page_0034-35`

[原图](images/page_0034.png) · [字段标注图](page_0034/field_boxes.png)

- Layout 商品文字：`SITE MERCH`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：酸奶C05
- 修订商品名（选填）：
- 裁定依据：
- 官网核对：本页 SITE MERCH 的编号 194346566680 与第 24 页同名条目的编号不同，未查到本页编号对应的 Walmart 商品。保留你的原裁定。

## 14 · 第 36 页 · `page_0036-27`

[原图](images/page_0036.png) · [字段标注图](page_0036/field_boxes.png)

- Layout 商品文字：`POTATDES`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：马铃薯，新鲜蔬菜C02
- 修订商品名（选填）：
- 裁定依据：

## 15 · 第 39 页 · `page_0039-16`

[原图](images/page_0039.png) · [字段标注图](page_0039/field_boxes.png)

- Layout 商品文字：`GVHOMESTYLE`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：冷冻华夫饼，速食主食C07
- 修订商品名（选填）：Great Value Homestyle Waffles
- 裁定依据：
- 官网核对（C07）：两页票面缩写和编号一致；Walmart 列有同品牌 Homestyle 冷冻华夫饼，C07 沿用你的速食主食裁定。[Walmart 冷冻华夫饼目录](https://www.walmart.com/browse/food/frozen-waffles-pancakes-french-toast/976759_976791_1001417_6708603)

## 16 · 第 43 页 · `page_0043-3`

[原图](images/page_0043.png) · [字段标注图](page_0043/field_boxes.png)

- Layout 商品文字：`SCALN PNCK (BUTR)`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：黄油味葱油饼，速食主食
- 修订商品名（选填）：Scallion Pancake (Butter)
- 裁定依据：
- 官网核对（C07）：H Mart 同名黄油葱油饼以冷藏包装销售，符合你对零售方便主食的裁定。 [H Mart](https://www.hmart.com/scallion-pancake--butter--17-6-oz--500g-/p)

## 17 · 第 51 页 · `page_0051-15`

[原图](images/page_0051.png) · [字段标注图](page_0051/field_boxes.png)

- Layout 商品文字：`GVHOMESTYLE`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：C07
- 修订商品名（选填）：Great Value Homestyle Waffles
- 裁定依据：
- 官网核对（C07）：两页票面缩写和编号一致；Walmart 列有同品牌 Homestyle 冷冻华夫饼，C07 沿用你的速食主食裁定。[Walmart 冷冻华夫饼目录](https://www.walmart.com/browse/food/frozen-waffles-pancakes-french-toast/976759_976791_1001417_6708603)

## 18 · 第 60 页 · `page_0060-3`

[原图](images/page_0060.png) · [字段标注图](page_0060/field_boxes.png)

- Layout 商品文字：`2RDBUL`
- 原标注备注：Energy drink; scope beyond named C08 beverage types needs adjudication.
- 我的裁定：红牛饮料，C08
- 修订商品名（选填）：
- 裁定依据：

## 19 · 第 65 页 · `page_0065-2`

[原图](images/page_0065.png) · [字段标注图](page_0065/field_boxes.png)

- Layout 商品文字：`GATORADE`
- 原标注备注：Sports drink; C08 scope needs adjudication.
- 我的裁定：Cool Blue饮料C08
- 修订商品名（选填）：Gatorade Cool Blue
- 裁定依据：
- 官网核对（C08）：Target 编号 203-80-0216 核实为运动饮料。C08 沿用你在本条填写的口径。 [Target](https://www.target.com/p/-/A-84932422)

## 20 · 第 65 页 · `page_0065-5`

[原图](images/page_0065.png) · [字段标注图](page_0065/field_boxes.png)

- Layout 商品文字：`GOLD MEDAL`
- 原标注备注：GOLD MEDAL alone does not establish product type.
- 我的裁定：小麦面粉，是否属于C06
- 修订商品名（选填）：Gold Medal All Purpose Flour
- 裁定依据：
- 官网核对（C06）：Target 编号 261-06-0065 对应通用面粉，标注规范明确将面粉归入 C06。 [Target](https://www.target.com/p/-/A-13016243)

## 21 · 第 69 页 · `page_0069-3`

[原图](images/page_0069.png) · [字段标注图](page_0069/field_boxes.png)

- Layout 商品文字：`4item`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：这是一个套餐C11
- 修订商品名（选填）：
- 裁定依据：

## 22 · 第 71 页 · `page_0071-6`

[原图](images/page_0071.png) · [字段标注图](page_0071/field_boxes.png)

- Layout 商品文字：`Dinner`
- 原标注备注：Dining admission says Dinner; meal contents unspecified.
- 我的裁定：这个是套餐C11
- 修订商品名（选填）：
- 裁定依据：

## 23 · 第 73 页 · `page_0073-11`

[原图](images/page_0073.png) · [字段标注图](page_0073/field_boxes.png)

- Layout 商品文字：`C12 Country Style Vegetable & Pork Casserole`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：这个属于现制肉类菜肴C10
- 修订商品名（选填）：
- 裁定依据：

## 24 · 第 79 页 · `page_0079-3`

[原图](images/page_0079.png) · [字段标注图](page_0079/field_boxes.png)

- Layout 商品文字：`Lemon Garlic Scampi Shrimp`
- 原标注备注：Dish name does not settle pasta versus seafood entree.
- 我的裁定：
- 修订商品名（选填）：
- 裁定依据：

## 25 · 第 91 页 · `page_0091-16`

[原图](images/page_0091.png) · [字段标注图](page_0091/field_boxes.png)

- Layout 商品文字：`GG BEANS`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：范围外
- 修订商品名（选填）：Good & Gather 低钠有机黑豆罐头
- 裁定依据：在C07的规则里加入罐头，这种属于C07
- 官网核对（范围外）：Target 编号 212-12-0742 对应已煮熟的罐装黑豆。现有类别未涵盖普通豆类罐头。 [Target](https://www.target.com/p/-/A-78654032)

## 26 · 第 93 页 · `page_0093-12`

[原图](images/page_0093.png) · [字段标注图](page_0093/field_boxes.png)

- Layout 商品文字：`Goo &Gather`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：C04
- 修订商品名（选填）：Good & Gather 墨西哥辣椒切达奶酪鸡肉香肠
- 裁定依据：
- 官网核对（C04）：Target 编号 210-12-0183 精确匹配；商品主体为零售加工肉。 [Target](https://www.target.com/p/-/A-78901008)

## 27 · 第 98 页 · `page_0098-4`

[原图](images/page_0098.png) · [字段标注图](page_0098/field_boxes.png)

- Layout 商品文字：`SIMPLY`
- 原标注备注：Brand without product type.
- 我的裁定：在C07里加入零食，膨化食品属于零食，分到C07
- 修订商品名（选填）：Cheetos Simply White Cheddar Puffs
- 裁定依据：
- 官网核对（范围外）：Target 编号 071-05-0223 对应咸味膨化零食，超出现行 12 类对粮谷、烘焙与甜食的定义。 [Target](https://www.target.com/p/-/A-13328568)

## 28 · 第 99 页 · `page_0099-9`

[原图](images/page_0099.png) · [字段标注图](page_0099/field_boxes.png)

- Layout 商品文字：`EG`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：排除
- 修订商品名（选填）：
- 裁定依据：
- 官网核对：原图商品行只能辨认出残缺编号与 EG 字样，无法可靠匹配同一商品。

## 29 · 第 99 页 · `page_0099-16`

[原图](images/page_0099.png) · [字段标注图](page_0099/field_boxes.png)

- Layout 商品文字：`YUU`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：排除
- 修订商品名（选填）：
- 裁定依据：
- 官网核对（非商品）：候选框落在原票下半部的退货说明 WHEN YOU RETURN …，YUU 是说明中的 YOU。

## 30 · 第 100 页 · `page_0100-4`

[原图](images/page_0100.png) · [字段标注图](page_0100/field_boxes.png)

- Layout 商品文字：`TROP FRUIT`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：C01
- 修订商品名（选填）：新鲜绿奇异果
- 裁定依据：
- 官网核对（C01）：Target 编号 267-06-0002 精确对应整颗新鲜绿奇异果。 [Target](https://www.target.com/p/-/A-15013632)

## 31 · 第 101 页 · `page_0101-8`

[原图](images/page_0101.png) · [字段标注图](page_0101/field_boxes.png)

- Layout 商品文字：`Chinese Drink`
- 原标注备注：Chinese Drink does not specify beverage type.
- 我的裁定：算到C08
- 修订商品名（选填）：
- 裁定依据：

## 32 · 第 102 页 · `page_0102-9`

[原图](images/page_0102.png) · [字段标注图](page_0102/field_boxes.png)

- Layout 商品文字：`Chinese Drink`
- 原标注备注：Chinese Drink does not specify beverage type.
- 我的裁定：C08
- 修订商品名（选填）：
- 裁定依据：

## 33 · 第 106 页 · `page_0106-11`

[原图](images/page_0106.png) · [字段标注图](page_0106/field_boxes.png)

- Layout 商品文字：`Chinese Drink`
- 原标注备注：Chinese Drink does not specify beverage type.
- 我的裁定：C08
- 修订商品名（选填）：
- 裁定依据：

## 34 · 第 109 页 · `page_0109-7`

[原图](images/page_0109.png) · [字段标注图](page_0109/field_boxes.png)

- Layout 商品文字：`LIFEWAY`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：C05
- 修订商品名（选填）：Lifeway 覆盆子低脂开菲尔发酵乳
- 裁定依据：
- 官网核对（C05）：Target 编号 284-10-3603 精确对应奶制开菲尔。 [Target](https://www.target.com/p/-/A-46774664)

## 35 · 第 110 页 · `page_0110-11`

[原图](images/page_0110.png) · [字段标注图](page_0110/field_boxes.png)

- Layout 商品文字：`Chinese Drink`
- 原标注备注：Chinese Drink does not specify beverage type.
- 我的裁定：C08
- 修订商品名（选填）：
- 裁定依据：

## 36 · 第 111 页 · `page_0111-16`

[原图](images/page_0111.png) · [字段标注图](page_0111/field_boxes.png)

- Layout 商品文字：`UNAGI KABAYAKI`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：C04
- 修订商品名（选填）：蒲烧鳗鱼（零售水产）
- 裁定依据：
- 官网核对（C04）：H Mart 将同名鳗鱼列为冷冻、加热食用的水产。品类可确认，原票未给出品牌或重量。 [H Mart](https://www.hmart.com/unagi-kabayaki-9-oz-255-g--1/p)

## 37 · 第 111 页 · `page_0111-40`

[原图](images/page_0111.png) · [字段标注图](page_0111/field_boxes.png)

- Layout 商品文字：`JINGA JPN STY SWD`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：这个是预制菜，罐头，应该属于新界定的C07
- 修订商品名（选填）：Jinga Japanese Style Seaweed Salad
- 裁定依据：
- 官网核对：品牌与缩写能对应日式海藻沙拉；商品页未明确本单属于现场制作还是预包装凉菜，留给你裁定。 [H Mart](https://sameday.hmart.com/store/hmart/products/20245258-jinga-japanese-style-seaweed-salad-each)

## 38 · 第 113 页 · `page_0113-5`

[原图](images/page_0113.png) · [字段标注图](page_0113/field_boxes.png)

- Layout 商品文字：`Mozz Fries`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：属于C11现制主食
- 修订商品名（选填）：
- 裁定依据：

## 39 · 第 114 页 · `page_0114-36`

[原图](images/page_0114.png) · [字段标注图](page_0114/field_boxes.png)

- Layout 商品文字：`Stewed Pork Belly & Vermicelli`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：现制肉类菜肴C10
- 修订商品名（选填）：
- 裁定依据：

## 40 · 第 116 页 · `page_0116-10`

[原图](images/page_0116.png) · [字段标注图](page_0116/field_boxes.png)

- Layout 商品文字：`Chinese Drink`
- 原标注备注：Chinese Drink does not specify beverage type.
- 我的裁定：C08
- 修订商品名（选填）：
- 裁定依据：

## 41 · 第 119 页 · `page_0119-12`

[原图](images/page_0119.png) · [字段标注图](page_0119/field_boxes.png)

- Layout 商品文字：`LEWIS MIXED SEED`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：C06
- 修订商品名（选填）：Lewis Bake Shop Multi-Seed Bread
- 裁定依据：
- 官网核对（C06）：County Market 收据 PLU 2412601814 补前导零及校验位得 024126018145，与多籽面包条码一致。门店目录未找到精确商品页，品名由品牌方核对。[条码对照](https://www.aqua-calc.com/calculate/food-price/substance/multi--blank-seed-blank-special-blank-recipe-blank-bread-coma-and-blank-upc-column--blank-024126018145) [Lewis Bake Shop](https://lewisbakeshop.com/product/multi-seed-half-loaf/)

## 42 · 第 120 页 · `page_0120-37`

[原图](images/page_0120.png) · [字段标注图](page_0120/field_boxes.png)

- Layout 商品文字：`Stewed Pork Belly & Vermicelli`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：C10
- 修订商品名（选填）：
- 裁定依据：

## 43 · 第 123 页 · `page_0123-2`

[原图](images/page_0123.png) · [字段标注图](page_0123/field_boxes.png)

- Layout 商品文字：`HOT CHICKEN`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：C07
- 修订商品名（选填）：Nissin Hot & Spicy Chicken Bowl Noodles
- 裁定依据：
- 官网核对（C07）：Target 编号 212-30-1643 对应鸡肉味碗装即食面。 [Target](https://www.target.com/p/-/A-47090982)

## 44 · 第 123 页 · `page_0123-8`

[原图](images/page_0123.png) · [字段标注图](page_0123/field_boxes.png)

- Layout 商品文字：`BIBIGO`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：C07
- 修订商品名（选填）：Bibigo 韩式烧烤味即食拌面
- 裁定依据：
- 官网核对（C07）：Target 编号 212-30-3172 精确对应即食面。 [Target](https://www.target.com/p/-/A-94925358)

## 45 · 第 124 页 · `page_0124-11`

[原图](images/page_0124.png) · [字段标注图](page_0124/field_boxes.png)

- Layout 商品文字：`Chinese Drink`
- 原标注备注：Chinese Drink does not specify beverage type.
- 我的裁定：C08
- 修订商品名（选填）：
- 裁定依据：

## 46 · 第 125 页 · `page_0125-11`

[原图](images/page_0125.png) · [字段标注图](page_0125/field_boxes.png)

- Layout 商品文字：`Chinese Drink`
- 原标注备注：Chinese Drink does not specify beverage type.
- 我的裁定：C08
- 修订商品名（选填）：
- 裁定依据：

## 47 · 第 127 页 · `page_0127-9`

[原图](images/page_0127.png) · [字段标注图](page_0127/field_boxes.png)

- Layout 商品文字：`Chinese Drink`
- 原标注备注：Chinese Drink does not specify beverage type.
- 我的裁定：C08
- 修订商品名（选填）：
- 裁定依据：

## 48 · 第 128 页 · `page_0128-47`

[原图](images/page_0128.png) · [字段标注图](page_0128/field_boxes.png)

- Layout 商品文字：`CHEF SPECIAL`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：这种算作C11，现制作主食
- 修订商品名（选填）：
- 裁定依据：
- 官网核对：County Market 有多个 Chef Special 寿司柜台商品；页面未把本条编号与具体内容对应，无法确定是以饭为主的寿司还是其他组合。 [County Market 同名示例](https://shop.mycountymarket.com/store/my-county-market/products/18575265-sushi-kabar-chef-special-7-5-oz)

## 49 · 第 128 页 · `page_0128-50`

[原图](images/page_0128.png) · [字段标注图](page_0128/field_boxes.png)

- Layout 商品文字：`CHEF SPECIAL`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：
- 修订商品名（选填）：
- 裁定依据：
- 官网核对：County Market 有多个 Chef Special 寿司柜台商品；页面未把本条编号与具体内容对应，无法确定是以饭为主的寿司还是其他组合。 [County Market 同名示例](https://shop.mycountymarket.com/store/my-county-market/products/18575265-sushi-kabar-chef-special-7-5-oz)

## 50 · 第 129 页 · `page_0129-8`

[原图](images/page_0129.png) · [字段标注图](page_0129/field_boxes.png)

- Layout 商品文字：`CRISPY BATTERED HOT`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：排除
- 修订商品名（选填）：
- 裁定依据：
- 官网核对：原票能确认是热食柜台的称重商品，CRISPY BATTERED HOT 未写出主体食材。

## 51 · 第 130 页 · `page_0130-10`

[原图](images/page_0130.png) · [字段标注图](page_0130/field_boxes.png)

- Layout 商品文字：`Chinese Drink`
- 原标注备注：Chinese Drink does not specify beverage type.
- 我的裁定：
- 修订商品名（选填）：
- 裁定依据：

## 52 · 第 131 页 · `page_0131-35`

[原图](images/page_0131.png) · [字段标注图](page_0131/field_boxes.png)

- Layout 商品文字：`CHEF SPECIAL`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：
- 修订商品名（选填）：
- 裁定依据：
- 官网核对：County Market 有多个 Chef Special 寿司柜台商品；页面未把本条编号与具体内容对应，无法确定是以饭为主的寿司还是其他组合。 [County Market 同名示例](https://shop.mycountymarket.com/store/my-county-market/products/18575265-sushi-kabar-chef-special-7-5-oz)

## 53 · 第 131 页 · `page_0131-39`

[原图](images/page_0131.png) · [字段标注图](page_0131/field_boxes.png)

- Layout 商品文字：`CHEF SPECIAL`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：
- 修订商品名（选填）：
- 裁定依据：
- 官网核对：County Market 有多个 Chef Special 寿司柜台商品；页面未把本条编号与具体内容对应，无法确定是以饭为主的寿司还是其他组合。 [County Market 同名示例](https://shop.mycountymarket.com/store/my-county-market/products/18575265-sushi-kabar-chef-special-7-5-oz)

## 54 · 第 131 页 · `page_0131-45`

[原图](images/page_0131.png) · [字段标注图](page_0131/field_boxes.png)

- Layout 商品文字：`CHEF SPECIAL`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：
- 修订商品名（选填）：
- 裁定依据：
- 官网核对：County Market 有多个 Chef Special 寿司柜台商品；页面未把本条编号与具体内容对应，无法确定是以饭为主的寿司还是其他组合。 [County Market 同名示例](https://shop.mycountymarket.com/store/my-county-market/products/18575265-sushi-kabar-chef-special-7-5-oz)

## 55 · 第 132 页 · `page_0132-7`

[原图](images/page_0132.png) · [字段标注图](page_0132/field_boxes.png)

- Layout 商品文字：`GTS GOLDEN PINEAPPLE`
- 原标注备注：Kombucha; alcohol content and applicable beverage rule unclear.
- 我的裁定：茶类饮品属于C08
- 修订商品名（选填）：GT’s SYNERGY Golden Pineapple Kombucha
- 裁定依据：
- 官网核对：票面分区和品牌官网均确认是发酵茶饮。现有规则未明确康普茶归属，留给你裁定。 [GT’s 品牌官网](https://gtslivingfoods.com/products/gts-kombucha-golden-pineapple)

## 56 · 第 139 页 · `page_0139-5`

[原图](images/page_0139.png) · [字段标注图](page_0139/field_boxes.png)

- Layout 商品文字：`TODAYS FARM JUMBO`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：C05
- 修订商品名（选填）：Today’s Farm 特大号鸡蛋
- 裁定依据：
- 官网核对（C05）：H Mart 同品牌 Jumbo 商品为鸡蛋；足以判定品类，原票未显示有机认证、蛋壳颜色或件数。 [H Mart](https://sameday.hmart.com/store/hmart/products/20095143-today-s-farm-organic-jumbo-brown-egg-each)

## 57 · 第 141 页 · `page_0141-6`

[原图](images/page_0141.png) · [字段标注图](page_0141/field_boxes.png)

- Layout 商品文字：`Sc Sreen Pepper Beef Flv`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：这个属于方便面，C07
- 修订商品名（选填）：
- 裁定依据：
- 官网核对：Fresh International Market 的门店目录未匹配到同名商品；票上只辨认出青椒牛肉风味，未写明是面、调料还是其他商品。 [Champaign 门店目录](https://www.mercato.com/shop/fresh-international-market-champaign)

## 58 · 第 146 页 · `page_0146-2`

[原图](images/page_0146.png) · [字段标注图](page_0146/field_boxes.png)

- Layout 商品文字：`THEAST ATANG`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：排除
- 修订商品名（选填）：
- 裁定依据：

## 59 · 第 148 页 · `page_0148-3`

[原图](images/page_0148.png) · [字段标注图](page_0148/field_boxes.png)

- Layout 商品文字：`JML GOLDEN BEEF`
- 原标注备注：Specific product, sale format or category boundary requires review.
- 我的裁定：方便面C07
- 修订商品名（选填）：
- 裁定依据：
- 官网核对：H Mart 的 JML 目录列有多种牛肉味方便面，但未找到能与 GOLDEN BEEF 唯一对应的款式。 [H Mart 品牌目录](https://www.hmart.com/jml?map=ft)

## 60 · 第 150 页 · `page_0150-5`

[原图](images/page_0150.png) · [字段标注图](page_0150/field_boxes.png)

- Layout 商品文字：`Lnirces`
- 已核对的原图名称：3 Entrees
- 原标注备注：Original 3 Entrees; specific meal composition unclear.
- 我的裁定：现制套餐C11
- 修订商品名（选填）：
- 裁定依据：

