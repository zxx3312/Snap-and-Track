# 154 页测试集标签变更 v2

使用 receipt154_item_reference_v2.jsonl，按 score_classifier = true 筛选分类测试输入，输入字段为 layout_text。gold_label 为参考类别。

## 本批测试口径

- C07 新增普通罐装食品、零售预制菜及包装咸味零食。黑豆罐头采用第 25 条“裁定依据”的新结论。原有烘焙饼干、甜食及早餐谷物仍依 C06 处理。
- C08 纳入茶饮、康普茶、运动和能量饮料；同店单卖的 Chinese Drink 沿用审核表的归类。乳制开菲尔归 C05，套餐中未独立销售的饮品继续随套餐处理。
- C10 包括本次裁定的以肉为主的粉丝配肉菜；C11 包括本次确认的食堂套餐、寿司柜台 Chef Special 和现制意面。

## 原 60 条之外的变动

|页|商品|原处理|新处理|依据|
|---:|---|---|---|---|
|59|DOR 10G|范围外|C07，可计分|DPCI 071-05-1626，与第 27 条同属包装咸味零食。[Target 玉米片](https://www.target.com/p/-/A-52535120)|
|33|GG|漏提，类别未知|漏提，C06，仅端到端评估|DPCI 212-34-0440 确认是干茉莉香米。[Target 香米](https://www.target.com/p/-/A-90253057)|

## 可计分条目分布

|类别|v1|v2|
|---|---:|---:|
|C01|26|27|
|C02|35|36|
|C03|15|16|
|C04|34|36|
|C05|34|39|
|C06|40|46|
|C07|13|25|
|C08|26|38|
|C09|10|10|
|C10|36|40|
|C11|67|79|
|C12|60|60|
|合计|396|452|

## 逐项裁定

原表六个裁定栏为空的条目（24、49、51、52、53、54）按菜单或同类裁定补齐。第 53、54 条按柜台和商品类型类推，具体品种未确认。

|编号|item_id|Layout 文字|结论|依据或原裁定|
|---:|---|---|---|---|
|1|page_0003-2|BIRDS [Y|排除|排除这道题|
|2|page_0013-4|Lunch|C11|C11 套餐|
|3|page_0014-6|Lunch|C11|C11 套餐|
|4|page_0019-38|Stewed Pork Belly 8 Vermicelli|C10|C10 肉类菜肴|
|5|page_0022-19|CHO KL 4PK|C05|这个是酸奶，归入乳制品|
|6|page_0022-23|ACE COUNTRY|C06|这个是超市面包，按照之前的规则，应该分到哪类|
|7|page_0024-16|SITE MERCH|C05|C05乳制品，这个也是酸奶|
|8|page_0024-24|QUAKER|C06|这个是麦片，C06|
|9|page_0024-43|JD SEC BSC 4|C07|这个是超市卖的早餐三明治，按照分类规则分配|
|10|page_0030-11|COUNTY MARKET ITALI|C06|这个是超市卖的面包|
|11|page_0033-5|GENERALMILLS|C06|target的巧克力味早餐谷物球 C06|
|12|page_0033-10|VEG|C03|冷冻西兰花块 C03|
|13|page_0034-35|SITE MERCH|C05|酸奶C05；按人工裁定，本页商品编号尚未独立核实。|
|14|page_0036-27|POTATDES|C02|马铃薯，新鲜蔬菜C02|
|15|page_0039-16|GVHOMESTYLE|C07|冷冻华夫饼，速食主食C07|
|16|page_0043-3|SCALN PNCK (BUTR)|C07|黄油味葱油饼，速食主食|
|17|page_0051-15|GVHOMESTYLE|C07|C07|
|18|page_0060-3|2RDBUL|C08|红牛饮料，C08|
|19|page_0065-2|GATORADE|C08|Cool Blue饮料C08|
|20|page_0065-5|GOLD MEDAL|C06|小麦面粉，是否属于C06|
|21|page_0069-3|4item|C11|这是一个套餐C11|
|22|page_0071-6|Dinner|C11|这个是套餐C11|
|23|page_0073-11|C12 Country Style Vegetable & Pork Casserole|C10|这个属于现制肉类菜肴C10|
|24|page_0079-3|Lemon Garlic Scampi Shrimp|C11|门店菜单列明为宽面配虾，按现制意面归 C11。https://www.noodles.com/sites/default/files/2024-12/Noodles-Ingredient-Statement-1224_r3.pdf#page=7|
|25|page_0091-16|GG BEANS|C07|在C07的规则里加入罐头，这种属于C07|
|26|page_0093-12|Goo &Gather|C04|C04|
|27|page_0098-4|SIMPLY|C07|在C07里加入零食，膨化食品属于零食，分到C07|
|28|page_0099-9|EG|排除|排除|
|29|page_0099-16|YUU|排除|排除|
|30|page_0100-4|TROP FRUIT|C01|C01|
|31|page_0101-8|Chinese Drink|C08|算到C08|
|32|page_0102-9|Chinese Drink|C08|C08|
|33|page_0106-11|Chinese Drink|C08|C08|
|34|page_0109-7|LIFEWAY|C05|C05|
|35|page_0110-11|Chinese Drink|C08|C08|
|36|page_0111-16|UNAGI KABAYAKI|C04|C04|
|37|page_0111-40|JINGA JPN STY SWD|C07|这个是预制菜，罐头，应该属于新界定的C07|
|38|page_0113-5|Mozz Fries|C11|属于C11现制主食|
|39|page_0114-36|Stewed Pork Belly & Vermicelli|C10|现制肉类菜肴C10|
|40|page_0116-10|Chinese Drink|C08|C08|
|41|page_0119-12|LEWIS MIXED SEED|C06|C06|
|42|page_0120-37|Stewed Pork Belly & Vermicelli|C10|C10|
|43|page_0123-2|HOT CHICKEN|C07|C07|
|44|page_0123-8|BIBIGO|C07|C07|
|45|page_0124-11|Chinese Drink|C08|C08|
|46|page_0125-11|Chinese Drink|C08|C08|
|47|page_0127-9|Chinese Drink|C08|C08|
|48|page_0128-47|CHEF SPECIAL|C11|这种算作C11，现制作主食|
|49|page_0128-50|CHEF SPECIAL|C11|同页同 PLU 67793756671，沿用第 48 条的 C11。|
|50|page_0129-8|CRISPY BATTERED HOT|排除|排除|
|51|page_0130-10|Chinese Drink|C08|同店同名 Chinese Drink，沿用本批其余八条的 C08。|
|52|page_0131-35|CHEF SPECIAL|C11|与第 48 条同柜台、同 PLU 67793756671，沿用 C11。|
|53|page_0131-39|CHEF SPECIAL|C11|同店寿司柜台 Chef Special，按第 48 条对这类现制主食的裁定归 C11；PLU 85065600578 有别，未推断具体配料。|
|54|page_0131-45|CHEF SPECIAL|C11|同店寿司柜台 Chef Special，按第 48 条对这类现制主食的裁定归 C11；PLU 85065600598 有别，未推断具体配料。|
|55|page_0132-7|GTS GOLDEN PINEAPPLE|C08|茶类饮品属于C08|
|56|page_0139-5|TODAYS FARM JUMBO|C05|C05|
|57|page_0141-6|Sc Sreen Pepper Beef Flv|C07|这个属于方便面，C07|
|58|page_0146-2|THEAST ATANG|排除|排除|
|59|page_0148-3|JML GOLDEN BEEF|C07|方便面C07|
|60|page_0150-5|Lnirces|C11|现制套餐C11|
