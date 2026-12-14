# Label changes of the 154-page test set, v2

Use receipt154_item_reference_v2.jsonl and filter the classification test input by score_classifier = true; the input field is layout_text. gold_label is the reference category.

## Test conventions for this batch

- C07 now includes ordinary canned food, retail ready-made dishes and packaged salty snacks. Canned black beans follow the new conclusion in the "Basis for decision" of item 25. Baked cookies, sweets and breakfast cereal are still handled under C06.
- C08 includes tea drinks, kombucha, sports drinks and energy drinks; Chinese Drink sold separately at the same store keeps the category in the review sheet. Dairy kefir belongs to C05, and drinks in a set meal that are not sold separately are still handled with the set meal.
- C10 includes the mainly meat dish of vermicelli with meat decided in this batch; C11 includes the dining hall meals, the sushi counter Chef Special and the freshly made pasta confirmed in this batch.

## Changes outside the original 60 items

|Page|Item|Original handling|New handling|Basis|
|---:|---|---|---|---|
|59|DOR 10G|Out of scope|C07, scorable|DPCI 071-05-1626, a packaged salty snack like item 27. [Target tortilla chips](https://www.target.com/p/-/A-52535120)|
|33|GG|Missed, category unknown|Missed, C06, end-to-end evaluation only|DPCI 212-34-0440 is confirmed as dry jasmine rice. [Target jasmine rice](https://www.target.com/p/-/A-90253057)|

## Distribution of scorable items

|Category|v1|v2|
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
|Total|396|452|

## Decisions item by item

The items with an empty decision field in the original sheet (24, 49, 51, 52, 53, 54) were filled in from the menu or from decisions on similar items. Items 53 and 54 were inferred from the counter and product type; the specific variety is not confirmed.

|No.|item_id|Layout text|Conclusion|Basis or original decision|
|---:|---|---|---|---|
|1|page_0003-2|BIRDS [Y|Exclude|Exclude this item|
|2|page_0013-4|Lunch|C11|C11 set meal|
|3|page_0014-6|Lunch|C11|C11 set meal|
|4|page_0019-38|Stewed Pork Belly 8 Vermicelli|C10|C10 meat dish|
|5|page_0022-19|CHO KL 4PK|C05|This is yogurt, goes to dairy|
|6|page_0022-23|ACE COUNTRY|C06|This is supermarket bread; which category should it go to under the earlier rules|
|7|page_0024-16|SITE MERCH|C05|C05 dairy, this is also yogurt|
|8|page_0024-24|QUAKER|C06|This is cereal, C06|
|9|page_0024-43|JD SEC BSC 4|C07|This is a breakfast sandwich sold in a supermarket; assign it by the category rules|
|10|page_0030-11|COUNTY MARKET ITALI|C06|This is bread sold in a supermarket|
|11|page_0033-5|GENERALMILLS|C06|Chocolate breakfast cereal puffs from target, C06|
|12|page_0033-10|VEG|C03|Frozen broccoli cuts C03|
|13|page_0034-35|SITE MERCH|C05|Yogurt C05; by manual decision, the product number on this page has not been verified independently.|
|14|page_0036-27|POTATDES|C02|Potatoes, fresh vegetables C02|
|15|page_0039-16|GVHOMESTYLE|C07|Frozen waffles, convenience staples C07|
|16|page_0043-3|SCALN PNCK (BUTR)|C07|Butter-flavored scallion pancake, convenience staple|
|17|page_0051-15|GVHOMESTYLE|C07|C07|
|18|page_0060-3|2RDBUL|C08|Red Bull drink, C08|
|19|page_0065-2|GATORADE|C08|Cool Blue drink C08|
|20|page_0065-5|GOLD MEDAL|C06|Wheat flour, does it belong to C06|
|21|page_0069-3|4item|C11|This is a set meal C11|
|22|page_0071-6|Dinner|C11|This is a set meal C11|
|23|page_0073-11|C12 Country Style Vegetable & Pork Casserole|C10|This is a freshly prepared meat dish C10|
|24|page_0079-3|Lemon Garlic Scampi Shrimp|C11|The store menu lists it as wide noodles with shrimp, so it goes to C11 as freshly made pasta. https://www.noodles.com/sites/default/files/2024-12/Noodles-Ingredient-Statement-1224_r3.pdf#page=7|
|25|page_0091-16|GG BEANS|C07|Add canned food to the C07 rule; this belongs to C07|
|26|page_0093-12|Goo &Gather|C04|C04|
|27|page_0098-4|SIMPLY|C07|Add snacks to C07; puffed food is a snack and goes to C07|
|28|page_0099-9|EG|Exclude|Exclude|
|29|page_0099-16|YUU|Exclude|Exclude|
|30|page_0100-4|TROP FRUIT|C01|C01|
|31|page_0101-8|Chinese Drink|C08|Count as C08|
|32|page_0102-9|Chinese Drink|C08|C08|
|33|page_0106-11|Chinese Drink|C08|C08|
|34|page_0109-7|LIFEWAY|C05|C05|
|35|page_0110-11|Chinese Drink|C08|C08|
|36|page_0111-16|UNAGI KABAYAKI|C04|C04|
|37|page_0111-40|JINGA JPN STY SWD|C07|This is a ready-made dish, canned; it should belong to the newly defined C07|
|38|page_0113-5|Mozz Fries|C11|Belongs to C11 freshly prepared staples|
|39|page_0114-36|Stewed Pork Belly & Vermicelli|C10|Freshly prepared meat dish C10|
|40|page_0116-10|Chinese Drink|C08|C08|
|41|page_0119-12|LEWIS MIXED SEED|C06|C06|
|42|page_0120-37|Stewed Pork Belly & Vermicelli|C10|C10|
|43|page_0123-2|HOT CHICKEN|C07|C07|
|44|page_0123-8|BIBIGO|C07|C07|
|45|page_0124-11|Chinese Drink|C08|C08|
|46|page_0125-11|Chinese Drink|C08|C08|
|47|page_0127-9|Chinese Drink|C08|C08|
|48|page_0128-47|CHEF SPECIAL|C11|This counts as C11, a freshly prepared staple|
|49|page_0128-50|CHEF SPECIAL|C11|Same page and same PLU 67793756671; keeps the C11 of item 48.|
|50|page_0129-8|CRISPY BATTERED HOT|Exclude|Exclude|
|51|page_0130-10|Chinese Drink|C08|Chinese Drink with the same name at the same store; keeps the C08 of the other eight items in this batch.|
|52|page_0131-35|CHEF SPECIAL|C11|Same counter and same PLU 67793756671 as item 48; keeps C11.|
|53|page_0131-39|CHEF SPECIAL|C11|Chef Special from the sushi counter of the same store; goes to C11 by the decision on such freshly prepared staples in item 48. PLU 85065600578 is different, and the specific ingredients were not inferred.|
|54|page_0131-45|CHEF SPECIAL|C11|Chef Special from the sushi counter of the same store; goes to C11 by the decision on such freshly prepared staples in item 48. PLU 85065600598 is different, and the specific ingredients were not inferred.|
|55|page_0132-7|GTS GOLDEN PINEAPPLE|C08|Tea drinks belong to C08|
|56|page_0139-5|TODAYS FARM JUMBO|C05|C05|
|57|page_0141-6|Sc Sreen Pepper Beef Flv|C07|This is instant noodles, C07|
|58|page_0146-2|THEAST ATANG|Exclude|Exclude|
|59|page_0148-3|JML GOLDEN BEEF|C07|Instant noodles C07|
|60|page_0150-5|Lnirces|C11|Freshly prepared set meal C11|
