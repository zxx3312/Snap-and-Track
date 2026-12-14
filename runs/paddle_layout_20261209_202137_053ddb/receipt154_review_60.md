# Manual review sheet for items on the 154 receipt pages

60 items, ordered by receipt page number. Click "Original image" to check the purchase line, then fill in "My decision" with C01–C12, out of scope, not an item, or needs review. If needed, fill in the corrected item name and the basis. Keep the item_id of each entry so that the decisions can be matched back to the JSONL.

[View the full labeling guidelines](../../docs/item_labeling_guidelines.md)

C01 Fresh fruit · C02 Fresh vegetables · C03 Frozen vegetables · C04 Retail meat, poultry, seafood and processed meat · C05 Dairy, eggs and tofu · C06 Grains, baked goods and sweets

C07 Noodles and convenience staples · C08 Juice, drinking water, soda and alcohol · C09 Condiments, spreads and cooking oil · C10 Freshly prepared meat, poultry and seafood dishes · C11 Freshly prepared staples, soups and set meals · C12 Non-food household goods

## 01 · Page 3 · `page_0003-2`

[Original image](images/page_0003.png) · [Field annotation image](page_0003/field_boxes.png)

- Layout item text: `BIRDS [Y`
- Original annotation note: Brand alone does not establish product or frozen storage.
- My decision: exclude this item
- Corrected item name (optional):
- Basis for decision:

## 02 · Page 13 · `page_0013-4`

[Original image](images/page_0013.png) · [Field annotation image](page_0013/field_boxes.png)

- Layout item text: `Lunch`
- Original annotation note: Dining admission says Lunch; meal contents unspecified.
- My decision: C11 set meal
- Corrected item name (optional):
- Basis for decision:

## 03 · Page 14 · `page_0014-6`

[Original image](images/page_0014.png) · [Field annotation image](page_0014/field_boxes.png)

- Layout item text: `Lunch`
- Original annotation note: Dining admission says Lunch; meal contents unspecified.
- My decision: C11 set meal
- Corrected item name (optional):
- Basis for decision:

## 04 · Page 19 · `page_0019-38`

[Original image](images/page_0019.png) · [Field annotation image](page_0019/field_boxes.png)

- Layout item text: `Stewed Pork Belly 8 Vermicelli`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: C10 meat dish
- Corrected item name (optional):
- Basis for decision:

## 05 · Page 22 · `page_0022-19`

[Original image](images/page_0022.png) · [Field annotation image](page_0022/field_boxes.png)

- Layout item text: `CHO KL 4PK`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: this is yogurt, goes to dairy
- Corrected item name (optional):
- Basis for decision:

## 06 · Page 22 · `page_0022-23`

[Original image](images/page_0022.png) · [Field annotation image](page_0022/field_boxes.png)

- Layout item text: `ACE COUNTRY`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: this is supermarket bread; which category should it go to under the earlier rules
- Corrected item name (optional): ACE Bakery Country White Bread
- Basis for decision:
- Official website check (C06): you confirmed that it is supermarket bread. Walmart lists ACE Country White, and the barcode 890497000290 on the receipt also matches the same bread, so it is classified as a baked product. [Walmart · ACE Bakery](https://www.walmart.com/c/brand/ace-bakery)

## 07 · Page 24 · `page_0024-16`

[Original image](images/page_0024.png) · [Field annotation image](page_0024/field_boxes.png)

- Layout item text: `SITE MERCH`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: C05 dairy, this is also yogurt
- Corrected item name (optional): Chobani Raspberry Lemon Greek Yogurt
- Basis for decision:
- Official website check (C05): adding the UPC check digit to the first 11 digits of 818290015980 on the Walmart receipt gives 818290015983, which can be cross-checked at other retailers as Chobani yogurt. Your dairy decision is kept. [Cub product page and UPC](https://www.cub.com/store/cub/products/87256861-chobani-20g-protein-rasp-lemon-yogrt)

## 08 · Page 24 · `page_0024-24`

[Original image](images/page_0024.png) · [Field annotation image](page_0024/field_boxes.png)

- Layout item text: `QUAKER`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: this is cereal, C06
- Corrected item name (optional):
- Basis for decision:

## 09 · Page 24 · `page_0024-43`

[Original image](images/page_0024.png) · [Field annotation image](page_0024/field_boxes.png)

- Layout item text: `JD SEC BSC 4`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: this is a breakfast sandwich sold in a supermarket; assign it by the category rules
- Corrected item name (optional): Jimmy Dean Sausage, Egg & Cheese Biscuit (4-pack)
- Basis for decision:
- Official website check (C07): JD / SEC / BSC / 4 correspond to the brand, filling, biscuit type and count; the official website describes a frozen, microwaveable breakfast sandwich. [Walmart](https://www.walmart.com/ip/133687986)

## 10 · Page 30 · `page_0030-11`

[Original image](images/page_0030.png) · [Field annotation image](page_0030/field_boxes.png)

- Layout item text: `COUNTY MARKET ITALI`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: this is bread sold in a supermarket
- Corrected item name (optional): County Market Italian Bread
- Basis for decision:
- Official website check (C06): you confirmed that it is bread, and the store brand and the Italian product name also match. The package size was not verified from the receipt. [County Market](https://shop.mycountymarket.com/store/my-county-market/products/28668576-my-county-market-italian-bread-22-oz)

## 11 · Page 33 · `page_0033-5`

[Original image](images/page_0033.png) · [Field annotation image](page_0033/field_boxes.png)

- Layout item text: `GENERALMILLS`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: chocolate breakfast cereal puffs from target C06
- Corrected item name (optional): General Mills Cocoa Puffs
- Basis for decision:
- Official website check (C06): Target item number 231-00-0983 corresponds to chocolate breakfast cereal. [Target](https://www.target.com/p/-/A-81875680)

## 12 · Page 33 · `page_0033-10`

[Original image](images/page_0033.png) · [Field annotation image](page_0033/field_boxes.png)

- Layout item text: `VEG`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: frozen broccoli cuts C03
- Corrected item name (optional): Good & Gather Frozen Cut Broccoli
- Basis for decision:
- Official website check (C03): Target item number 270-00-0303 corresponds to frozen broccoli. [Target](https://www.target.com/p/-/A-79397107)

## 13 · Page 34 · `page_0034-35`

[Original image](images/page_0034.png) · [Field annotation image](page_0034/field_boxes.png)

- Layout item text: `SITE MERCH`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: yogurt C05
- Corrected item name (optional):
- Basis for decision:
- Official website check: the number 194346566680 of SITE MERCH on this page differs from the number of the entry with the same name on page 24, and no Walmart product was found for the number on this page. Your original decision is kept.

## 14 · Page 36 · `page_0036-27`

[Original image](images/page_0036.png) · [Field annotation image](page_0036/field_boxes.png)

- Layout item text: `POTATDES`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: potatoes, fresh vegetables C02
- Corrected item name (optional):
- Basis for decision:

## 15 · Page 39 · `page_0039-16`

[Original image](images/page_0039.png) · [Field annotation image](page_0039/field_boxes.png)

- Layout item text: `GVHOMESTYLE`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: frozen waffles, convenience staples C07
- Corrected item name (optional): Great Value Homestyle Waffles
- Basis for decision:
- Official website check (C07): the abbreviation and number are the same on both receipt pages; Walmart lists Homestyle frozen waffles of the same brand, and C07 follows your convenience staples decision. [Walmart frozen waffle listing](https://www.walmart.com/browse/food/frozen-waffles-pancakes-french-toast/976759_976791_1001417_6708603)

## 16 · Page 43 · `page_0043-3`

[Original image](images/page_0043.png) · [Field annotation image](page_0043/field_boxes.png)

- Layout item text: `SCALN PNCK (BUTR)`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: butter-flavored scallion pancake, convenience staple
- Corrected item name (optional): Scallion Pancake (Butter)
- Basis for decision:
- Official website check (C07): H Mart sells the butter scallion pancake of the same name in a refrigerated package, which fits your decision for retail convenience staples. [H Mart](https://www.hmart.com/scallion-pancake--butter--17-6-oz--500g-/p)

## 17 · Page 51 · `page_0051-15`

[Original image](images/page_0051.png) · [Field annotation image](page_0051/field_boxes.png)

- Layout item text: `GVHOMESTYLE`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: C07
- Corrected item name (optional): Great Value Homestyle Waffles
- Basis for decision:
- Official website check (C07): the abbreviation and number are the same on both receipt pages; Walmart lists Homestyle frozen waffles of the same brand, and C07 follows your convenience staples decision. [Walmart frozen waffle listing](https://www.walmart.com/browse/food/frozen-waffles-pancakes-french-toast/976759_976791_1001417_6708603)

## 18 · Page 60 · `page_0060-3`

[Original image](images/page_0060.png) · [Field annotation image](page_0060/field_boxes.png)

- Layout item text: `2RDBUL`
- Original annotation note: Energy drink; scope beyond named C08 beverage types needs adjudication.
- My decision: Red Bull drink, C08
- Corrected item name (optional):
- Basis for decision:

## 19 · Page 65 · `page_0065-2`

[Original image](images/page_0065.png) · [Field annotation image](page_0065/field_boxes.png)

- Layout item text: `GATORADE`
- Original annotation note: Sports drink; C08 scope needs adjudication.
- My decision: Cool Blue drink C08
- Corrected item name (optional): Gatorade Cool Blue
- Basis for decision:
- Official website check (C08): Target number 203-80-0216 is verified as a sports drink. C08 follows the convention you entered in this item. [Target](https://www.target.com/p/-/A-84932422)

## 20 · Page 65 · `page_0065-5`

[Original image](images/page_0065.png) · [Field annotation image](page_0065/field_boxes.png)

- Layout item text: `GOLD MEDAL`
- Original annotation note: GOLD MEDAL alone does not establish product type.
- My decision: wheat flour, does it belong to C06
- Corrected item name (optional): Gold Medal All Purpose Flour
- Basis for decision:
- Official website check (C06): Target number 261-06-0065 corresponds to all-purpose flour, and the labeling guidelines explicitly put flour in C06. [Target](https://www.target.com/p/-/A-13016243)

## 21 · Page 69 · `page_0069-3`

[Original image](images/page_0069.png) · [Field annotation image](page_0069/field_boxes.png)

- Layout item text: `4item`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: this is a set meal C11
- Corrected item name (optional):
- Basis for decision:

## 22 · Page 71 · `page_0071-6`

[Original image](images/page_0071.png) · [Field annotation image](page_0071/field_boxes.png)

- Layout item text: `Dinner`
- Original annotation note: Dining admission says Dinner; meal contents unspecified.
- My decision: this is a set meal C11
- Corrected item name (optional):
- Basis for decision:

## 23 · Page 73 · `page_0073-11`

[Original image](images/page_0073.png) · [Field annotation image](page_0073/field_boxes.png)

- Layout item text: `C12 Country Style Vegetable & Pork Casserole`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: this is a freshly prepared meat dish C10
- Corrected item name (optional):
- Basis for decision:

## 24 · Page 79 · `page_0079-3`

[Original image](images/page_0079.png) · [Field annotation image](page_0079/field_boxes.png)

- Layout item text: `Lemon Garlic Scampi Shrimp`
- Original annotation note: Dish name does not settle pasta versus seafood entree.
- My decision:
- Corrected item name (optional):
- Basis for decision:

## 25 · Page 91 · `page_0091-16`

[Original image](images/page_0091.png) · [Field annotation image](page_0091/field_boxes.png)

- Layout item text: `GG BEANS`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: out of scope
- Corrected item name (optional): Good & Gather Low-Sodium Organic Canned Black Beans
- Basis for decision: add canned food to the C07 rule; this belongs to C07
- Official website check (out of scope): Target number 212-12-0742 corresponds to cooked canned black beans. The existing categories do not cover ordinary canned beans. [Target](https://www.target.com/p/-/A-78654032)

## 26 · Page 93 · `page_0093-12`

[Original image](images/page_0093.png) · [Field annotation image](page_0093/field_boxes.png)

- Layout item text: `Goo &Gather`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: C04
- Corrected item name (optional): Good & Gather Jalapeno Cheddar Chicken Sausage
- Basis for decision:
- Official website check (C04): Target number 210-12-0183 matches exactly; the product is mainly retail processed meat. [Target](https://www.target.com/p/-/A-78901008)

## 27 · Page 98 · `page_0098-4`

[Original image](images/page_0098.png) · [Field annotation image](page_0098/field_boxes.png)

- Layout item text: `SIMPLY`
- Original annotation note: Brand without product type.
- My decision: add snacks to C07; puffed food is a snack and goes to C07
- Corrected item name (optional): Cheetos Simply White Cheddar Puffs
- Basis for decision:
- Official website check (out of scope): Target number 071-05-0223 corresponds to salty puffed snacks, which fall outside the definition of grains, baked goods and sweets in the current 12 categories. [Target](https://www.target.com/p/-/A-13328568)

## 28 · Page 99 · `page_0099-9`

[Original image](images/page_0099.png) · [Field annotation image](page_0099/field_boxes.png)

- Layout item text: `EG`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: exclude
- Corrected item name (optional):
- Basis for decision:
- Official website check: on the item line of the original image, only an incomplete number and the letters EG can be made out, so the same product cannot be matched reliably.

## 29 · Page 99 · `page_0099-16`

[Original image](images/page_0099.png) · [Field annotation image](page_0099/field_boxes.png)

- Layout item text: `YUU`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: exclude
- Corrected item name (optional):
- Basis for decision:
- Official website check (not an item): the candidate box falls on the return policy text WHEN YOU RETURN … in the lower half of the original receipt, and YUU is the YOU in that text.

## 30 · Page 100 · `page_0100-4`

[Original image](images/page_0100.png) · [Field annotation image](page_0100/field_boxes.png)

- Layout item text: `TROP FRUIT`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: C01
- Corrected item name (optional): Fresh green kiwifruit
- Basis for decision:
- Official website check (C01): Target number 267-06-0002 corresponds exactly to whole fresh green kiwifruit. [Target](https://www.target.com/p/-/A-15013632)

## 31 · Page 101 · `page_0101-8`

[Original image](images/page_0101.png) · [Field annotation image](page_0101/field_boxes.png)

- Layout item text: `Chinese Drink`
- Original annotation note: Chinese Drink does not specify beverage type.
- My decision: count as C08
- Corrected item name (optional):
- Basis for decision:

## 32 · Page 102 · `page_0102-9`

[Original image](images/page_0102.png) · [Field annotation image](page_0102/field_boxes.png)

- Layout item text: `Chinese Drink`
- Original annotation note: Chinese Drink does not specify beverage type.
- My decision: C08
- Corrected item name (optional):
- Basis for decision:

## 33 · Page 106 · `page_0106-11`

[Original image](images/page_0106.png) · [Field annotation image](page_0106/field_boxes.png)

- Layout item text: `Chinese Drink`
- Original annotation note: Chinese Drink does not specify beverage type.
- My decision: C08
- Corrected item name (optional):
- Basis for decision:

## 34 · Page 109 · `page_0109-7`

[Original image](images/page_0109.png) · [Field annotation image](page_0109/field_boxes.png)

- Layout item text: `LIFEWAY`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: C05
- Corrected item name (optional): Lifeway Raspberry Low-Fat Kefir
- Basis for decision:
- Official website check (C05): Target number 284-10-3603 corresponds exactly to dairy kefir. [Target](https://www.target.com/p/-/A-46774664)

## 35 · Page 110 · `page_0110-11`

[Original image](images/page_0110.png) · [Field annotation image](page_0110/field_boxes.png)

- Layout item text: `Chinese Drink`
- Original annotation note: Chinese Drink does not specify beverage type.
- My decision: C08
- Corrected item name (optional):
- Basis for decision:

## 36 · Page 111 · `page_0111-16`

[Original image](images/page_0111.png) · [Field annotation image](page_0111/field_boxes.png)

- Layout item text: `UNAGI KABAYAKI`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: C04
- Corrected item name (optional): Kabayaki eel (retail seafood)
- Basis for decision:
- Official website check (C04): H Mart lists the eel of the same name as frozen, heat-and-eat seafood. The category can be confirmed; the original receipt gives no brand or weight. [H Mart](https://www.hmart.com/unagi-kabayaki-9-oz-255-g--1/p)

## 37 · Page 111 · `page_0111-40`

[Original image](images/page_0111.png) · [Field annotation image](page_0111/field_boxes.png)

- Layout item text: `JINGA JPN STY SWD`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: this is a ready-made dish, canned; it should belong to the newly defined C07
- Corrected item name (optional): Jinga Japanese Style Seaweed Salad
- Basis for decision:
- Official website check: the brand and abbreviation match Japanese-style seaweed salad; the product page does not say whether this order was made on site or is a prepacked cold dish, so it is left for you to decide. [H Mart](https://sameday.hmart.com/store/hmart/products/20245258-jinga-japanese-style-seaweed-salad-each)

## 38 · Page 113 · `page_0113-5`

[Original image](images/page_0113.png) · [Field annotation image](page_0113/field_boxes.png)

- Layout item text: `Mozz Fries`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: belongs to C11 freshly prepared staples
- Corrected item name (optional):
- Basis for decision:

## 39 · Page 114 · `page_0114-36`

[Original image](images/page_0114.png) · [Field annotation image](page_0114/field_boxes.png)

- Layout item text: `Stewed Pork Belly & Vermicelli`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: freshly prepared meat dish C10
- Corrected item name (optional):
- Basis for decision:

## 40 · Page 116 · `page_0116-10`

[Original image](images/page_0116.png) · [Field annotation image](page_0116/field_boxes.png)

- Layout item text: `Chinese Drink`
- Original annotation note: Chinese Drink does not specify beverage type.
- My decision: C08
- Corrected item name (optional):
- Basis for decision:

## 41 · Page 119 · `page_0119-12`

[Original image](images/page_0119.png) · [Field annotation image](page_0119/field_boxes.png)

- Layout item text: `LEWIS MIXED SEED`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: C06
- Corrected item name (optional): Lewis Bake Shop Multi-Seed Bread
- Basis for decision:
- Official website check (C06): County Market receipt PLU 2412601814 with the leading zero and check digit added gives 024126018145, which matches the barcode of the multi-seed bread. No exact product page was found in the store catalog; the product name was checked with the brand. [Barcode reference](https://www.aqua-calc.com/calculate/food-price/substance/multi--blank-seed-blank-special-blank-recipe-blank-bread-coma-and-blank-upc-column--blank-024126018145) [Lewis Bake Shop](https://lewisbakeshop.com/product/multi-seed-half-loaf/)

## 42 · Page 120 · `page_0120-37`

[Original image](images/page_0120.png) · [Field annotation image](page_0120/field_boxes.png)

- Layout item text: `Stewed Pork Belly & Vermicelli`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: C10
- Corrected item name (optional):
- Basis for decision:

## 43 · Page 123 · `page_0123-2`

[Original image](images/page_0123.png) · [Field annotation image](page_0123/field_boxes.png)

- Layout item text: `HOT CHICKEN`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: C07
- Corrected item name (optional): Nissin Hot & Spicy Chicken Bowl Noodles
- Basis for decision:
- Official website check (C07): Target number 212-30-1643 corresponds to chicken-flavored instant bowl noodles. [Target](https://www.target.com/p/-/A-47090982)

## 44 · Page 123 · `page_0123-8`

[Original image](images/page_0123.png) · [Field annotation image](page_0123/field_boxes.png)

- Layout item text: `BIBIGO`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: C07
- Corrected item name (optional): Bibigo Korean BBQ Instant Stir Noodles
- Basis for decision:
- Official website check (C07): Target number 212-30-3172 corresponds exactly to instant noodles. [Target](https://www.target.com/p/-/A-94925358)

## 45 · Page 124 · `page_0124-11`

[Original image](images/page_0124.png) · [Field annotation image](page_0124/field_boxes.png)

- Layout item text: `Chinese Drink`
- Original annotation note: Chinese Drink does not specify beverage type.
- My decision: C08
- Corrected item name (optional):
- Basis for decision:

## 46 · Page 125 · `page_0125-11`

[Original image](images/page_0125.png) · [Field annotation image](page_0125/field_boxes.png)

- Layout item text: `Chinese Drink`
- Original annotation note: Chinese Drink does not specify beverage type.
- My decision: C08
- Corrected item name (optional):
- Basis for decision:

## 47 · Page 127 · `page_0127-9`

[Original image](images/page_0127.png) · [Field annotation image](page_0127/field_boxes.png)

- Layout item text: `Chinese Drink`
- Original annotation note: Chinese Drink does not specify beverage type.
- My decision: C08
- Corrected item name (optional):
- Basis for decision:

## 48 · Page 128 · `page_0128-47`

[Original image](images/page_0128.png) · [Field annotation image](page_0128/field_boxes.png)

- Layout item text: `CHEF SPECIAL`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: this counts as C11, a freshly prepared staple
- Corrected item name (optional):
- Basis for decision:
- Official website check: County Market has several Chef Special products at the sushi counter; the page does not link the number of this item to specific contents, so it cannot be determined whether it is rice-based sushi or another combination. [County Market example with the same name](https://shop.mycountymarket.com/store/my-county-market/products/18575265-sushi-kabar-chef-special-7-5-oz)

## 49 · Page 128 · `page_0128-50`

[Original image](images/page_0128.png) · [Field annotation image](page_0128/field_boxes.png)

- Layout item text: `CHEF SPECIAL`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision:
- Corrected item name (optional):
- Basis for decision:
- Official website check: County Market has several Chef Special products at the sushi counter; the page does not link the number of this item to specific contents, so it cannot be determined whether it is rice-based sushi or another combination. [County Market example with the same name](https://shop.mycountymarket.com/store/my-county-market/products/18575265-sushi-kabar-chef-special-7-5-oz)

## 50 · Page 129 · `page_0129-8`

[Original image](images/page_0129.png) · [Field annotation image](page_0129/field_boxes.png)

- Layout item text: `CRISPY BATTERED HOT`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: exclude
- Corrected item name (optional):
- Basis for decision:
- Official website check: the original receipt confirms that this is an item sold by weight at the hot food counter, but CRISPY BATTERED HOT does not name the main ingredient.

## 51 · Page 130 · `page_0130-10`

[Original image](images/page_0130.png) · [Field annotation image](page_0130/field_boxes.png)

- Layout item text: `Chinese Drink`
- Original annotation note: Chinese Drink does not specify beverage type.
- My decision:
- Corrected item name (optional):
- Basis for decision:

## 52 · Page 131 · `page_0131-35`

[Original image](images/page_0131.png) · [Field annotation image](page_0131/field_boxes.png)

- Layout item text: `CHEF SPECIAL`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision:
- Corrected item name (optional):
- Basis for decision:
- Official website check: County Market has several Chef Special products at the sushi counter; the page does not link the number of this item to specific contents, so it cannot be determined whether it is rice-based sushi or another combination. [County Market example with the same name](https://shop.mycountymarket.com/store/my-county-market/products/18575265-sushi-kabar-chef-special-7-5-oz)

## 53 · Page 131 · `page_0131-39`

[Original image](images/page_0131.png) · [Field annotation image](page_0131/field_boxes.png)

- Layout item text: `CHEF SPECIAL`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision:
- Corrected item name (optional):
- Basis for decision:
- Official website check: County Market has several Chef Special products at the sushi counter; the page does not link the number of this item to specific contents, so it cannot be determined whether it is rice-based sushi or another combination. [County Market example with the same name](https://shop.mycountymarket.com/store/my-county-market/products/18575265-sushi-kabar-chef-special-7-5-oz)

## 54 · Page 131 · `page_0131-45`

[Original image](images/page_0131.png) · [Field annotation image](page_0131/field_boxes.png)

- Layout item text: `CHEF SPECIAL`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision:
- Corrected item name (optional):
- Basis for decision:
- Official website check: County Market has several Chef Special products at the sushi counter; the page does not link the number of this item to specific contents, so it cannot be determined whether it is rice-based sushi or another combination. [County Market example with the same name](https://shop.mycountymarket.com/store/my-county-market/products/18575265-sushi-kabar-chef-special-7-5-oz)

## 55 · Page 132 · `page_0132-7`

[Original image](images/page_0132.png) · [Field annotation image](page_0132/field_boxes.png)

- Layout item text: `GTS GOLDEN PINEAPPLE`
- Original annotation note: Kombucha; alcohol content and applicable beverage rule unclear.
- My decision: tea drinks belong to C08
- Corrected item name (optional): GT’s SYNERGY Golden Pineapple Kombucha
- Basis for decision:
- Official website check: the receipt section and the official brand website both confirm that it is a fermented tea drink. The existing rules do not say where kombucha belongs, so it is left for you to decide. [GT’s official brand website](https://gtslivingfoods.com/products/gts-kombucha-golden-pineapple)

## 56 · Page 139 · `page_0139-5`

[Original image](images/page_0139.png) · [Field annotation image](page_0139/field_boxes.png)

- Layout item text: `TODAYS FARM JUMBO`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: C05
- Corrected item name (optional): Today’s Farm Jumbo Eggs
- Basis for decision:
- Official website check (C05): the H Mart Jumbo product of the same brand is eggs; this is enough to decide the category, but the original receipt does not show organic certification, shell color or count. [H Mart](https://sameday.hmart.com/store/hmart/products/20095143-today-s-farm-organic-jumbo-brown-egg-each)

## 57 · Page 141 · `page_0141-6`

[Original image](images/page_0141.png) · [Field annotation image](page_0141/field_boxes.png)

- Layout item text: `Sc Sreen Pepper Beef Flv`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: this is instant noodles, C07
- Corrected item name (optional):
- Basis for decision:
- Official website check: no product of the same name was found in the store catalog of Fresh International Market; only the green pepper beef flavor can be made out on the receipt, which does not say whether it is noodles, a seasoning or another product. [Champaign store catalog](https://www.mercato.com/shop/fresh-international-market-champaign)

## 58 · Page 146 · `page_0146-2`

[Original image](images/page_0146.png) · [Field annotation image](page_0146/field_boxes.png)

- Layout item text: `THEAST ATANG`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: exclude
- Corrected item name (optional):
- Basis for decision:

## 59 · Page 148 · `page_0148-3`

[Original image](images/page_0148.png) · [Field annotation image](page_0148/field_boxes.png)

- Layout item text: `JML GOLDEN BEEF`
- Original annotation note: Specific product, sale format or category boundary requires review.
- My decision: instant noodles C07
- Corrected item name (optional):
- Basis for decision:
- Official website check: the H Mart JML catalog lists several beef-flavored instant noodles, but none that uniquely matches GOLDEN BEEF. [H Mart brand catalog](https://www.hmart.com/jml?map=ft)

## 60 · Page 150 · `page_0150-5`

[Original image](images/page_0150.png) · [Field annotation image](page_0150/field_boxes.png)

- Layout item text: `Lnirces`
- Verified name on the original image: 3 Entrees
- Original annotation note: Original 3 Entrees; specific meal composition unclear.
- My decision: freshly prepared set meal C11
- Corrected item name (optional):
- Basis for decision:

