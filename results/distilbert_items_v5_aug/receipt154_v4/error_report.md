# Error analysis of the v5 model (452 real receipt items)

The training data of the model `distilbert_items_v5_aug` contains no real receipts. Of the 452 scorable items, 286 are predicted correctly and 166 wrongly, an accuracy of 63.3%.

The error reasons were assigned by hand, one by one, and each error has only its single main reason.

## 1. Error reasons

|Reason|Items|Share of all errors|Description|
|---|---:|---:|---|
|Heavy abbreviation, truncation or OCR typo|47|28%|Keywords are shortened to a few consonants, cut off by the line width or misread by OCR|
|Only a brand name or internal store code|42|25%|The text has no word for the product type, so only knowing the brand helps|
|Dish name misled by an ingredient word|34|20%|Words in the dish name such as pork, potato, corn or coke pull the prediction toward the matching ingredient or drinks category|
|Clear text, but unseen vocabulary|23|14%|The text is complete and readable, but the training data has no such wording|
|On the boundary of neighboring categories|20|12%|The text can be understood, but the two categories differ by form of sale, which the text does not show|

## 2. Errors per category

|True category|Test items|Errors|Error rate|Most often mistaken for|
|---|---:|---:|---:|---|
|N01 Fruit|27|3|11%|Non-food (1); Drinks (1)|
|N02 Fresh vegetables|36|3|8%|Frozen vegetables (2); Instant noodles, canned food and snacks (1)|
|N03 Frozen vegetables|16|3|19%|Drinks (1); Fruit (1)|
|N04 Meat, poultry and seafood|36|12|33%|Prepared food and meals (5); Dairy, eggs and tofu (2)|
|N05 Dairy, eggs and tofu|39|17|44%|Non-food (5); Drinks (4)|
|N06 Bread and grains|14|7|50%|Dairy, eggs and tofu (2); Drinks (2)|
|N07 Desserts and ice cream|31|14|45%|Bread and grains (6); Condiments (2)|
|N08 Instant noodles, canned food and snacks|21|16|76%|Desserts and ice cream (5); Condiments (4)|
|N09 Drinks|38|5|13%|Fruit (2); Dairy, eggs and tofu (1)|
|N10 Condiments|10|9|90%|Instant noodles, canned food and snacks (4); Meat, poultry and seafood (3)|
|N11 Prepared food and meals|124|53|43%|Meat, poultry and seafood (24); Fresh vegetables (6)|
|N12 Non-food|60|24|40%|Prepared food and meals (12); Dairy, eggs and tofu (2)|

## 3. Most common directions of error

|True category|Predicted category|Items|Examples|
|---|---|---:|---|
|Prepared food and meals|Meat, poultry and seafood|24|`Twice Cooked Pork Szechuan Style`; `Napa Cabbage W. Dry Prawn`; `E24 Spicy Prawn Dry Pot (Spicy)`|
|Non-food|Prepared food and meals|12|`Shuttlecock-Nylon (CRCE)`; `Shuttlecock-Feather (CRCE)`; `BOWL`|
|Desserts and ice cream|Bread and grains|6|`PUDDING`; `Black Sesame Nuts Rice Ball`; `LKF Rice Ball Sesame Paste`|
|Prepared food and meals|Fresh vegetables|6|`V07. Spicy And Sour Sliced Potatoes`; `Spicy And Sour Sliced Potatoes`; `Lnirces`|
|Instant noodles, canned food and snacks|Desserts and ice cream|5|`NISSIN CUP`; `MARUCHAN CUP 041789001250`|
|Dairy, eggs and tofu|Non-food|5|`GV RF 2 HG`; `SITE MERCH`; `GV RF HG`|
|Prepared food and meals|Drinks|5|`JD SEC BSC 4`; `HOT DOG/COKE`; `LG Panini`|
|Prepared food and meals|Instant noodles, canned food and snacks|5|`G18.spicy Dry Pot With Frog Legs`; `LG Pasta ( 1 topping`; `LG Pasta`|
|Meat, poultry and seafood|Prepared food and meals|5|`GG BEEF`; `UNAGI KABAYAKI`; `BUTTERFLY CHOPS`|
|Instant noodles, canned food and snacks|Condiments|4|`NISSIN BLOCK 070662010030`; `NISSIN BL0CK 070662010020`; `HOR pREmIuM SoMEN`|
|Prepared food and meals|Non-food|4|`ValueSpicyPep`; `GVHOMESTYLE`; `Nugget 10pc`|
|Dairy, eggs and tofu|Drinks|4|`GRADE A MED 18PK EG`; `GV NAT SR CM`|

## 4. Distribution of the reasons over the categories

|True category|Dish name misled by an ingredient word|Only a brand name or internal store code|Heavy abbreviation, truncation or OCR typo|On the boundary of neighboring categories|Clear text, but unseen vocabulary|
|---|---:|---:|---:|---:|---:|
|N01 Fruit|||2||1|
|N02 Fresh vegetables|||1|2||
|N03 Frozen vegetables|||3|||
|N04 Meat, poultry and seafood||1|6|4|1|
|N05 Dairy, eggs and tofu||8|9|||
|N06 Bread and grains||6|1|||
|N07 Desserts and ice cream||1|2|8|3|
|N08 Instant noodles, canned food and snacks||12|1|1|2|
|N09 Drinks||2|3|||
|N10 Condiments||2|4|1|2|
|N11 Prepared food and meals|34|2|5|4|8|
|N12 Non-food||8|10||6|

## 5. List of misclassified items

Items with the same text and the same prediction are merged into one row. "Verified name" is the real product name confirmed during the review, left empty if there is none. Confidence is how sure the model is of its wrong prediction.

### Heavy abbreviation, truncation or OCR typo (47 items)

|Receipt text|Verified name|True category|Predicted category|Confidence|Items|Pages|
|---|---|---|---|---:|---:|---|
|`TROP FRUIT`|Fresh green kiwifruit|Fruit|Drinks|0.56|1|100|
|`BACK`|GRAPES BLACK|Fruit|Non-food|0.45|1|20|
|`Prine Carottse 21b`||Fresh vegetables|Instant noodles, canned food and snacks|0.39|1|141|
|`GV BFLOR 12`||Frozen vegetables|Fruit|0.42|1|39|
|`GV BFL0R 12 078742237320`||Frozen vegetables|Drinks|0.53|1|16|
|`BFLOR 12`||Frozen vegetables|Non-food|0.59|1|51|
|`GV BACN`||Meat, poultry and seafood|Fruit|0.51|1|9|
|`CHOICE PETITE SIRLIO`||Meat, poultry and seafood|Frozen vegetables|0.65|1|117|
|`GV 60-80 RW`||Meat, poultry and seafood|Dairy, eggs and tofu|0.27|1|16|
|`OM CHS HOT D`||Meat, poultry and seafood|Dairy, eggs and tofu|0.85|1|24|
|`BONLS RIBEVE CHP`||Meat, poultry and seafood|Instant noodles, canned food and snacks|0.97|1|129|
|`CHOICE BNLS CHUCK DE`||Meat, poultry and seafood|Prepared food and meals|0.45|1|122|
|`GV WH0LE GAL 078742159030`||Dairy, eggs and tofu|Frozen vegetables|0.97|1|16|
|`CHO KL 4PK`||Dairy, eggs and tofu|Desserts and ice cream|0.88|1|22|
|`GRADE A MED 18PK EG`||Dairy, eggs and tofu|Drinks|0.39|3|28, 31, 122|
|`GV NAT SR CM`||Dairy, eggs and tofu|Drinks|0.80|1|149|
|`GVGRK LT VAN 078742049930`||Dairy, eggs and tofu|Prepared food and meals|0.24|1|8|
|`GV RF 2 HG`||Dairy, eggs and tofu|Non-food|0.73|1|22|
|`GV RF HG`||Dairy, eggs and tofu|Non-food|0.23|1|24|
|`COUNTY MARKET ITALI`|County Market Italian Bread|Bread and grains|Dairy, eggs and tofu|0.68|1|30|
|`FD LOAF`||Desserts and ice cream|Bread and grains|0.89|1|91|
|`6PK SQUARE RED VELVE`||Desserts and ice cream|Drinks|0.32|1|131|
|`DOR 10G`|Doritos Chili Limon Tortilla Chips|Instant noodles, canned food and snacks|Non-food|0.51|1|59|
|`OLD ORCH GRAPEFT`||Drinks|Dairy, eggs and tofu|0.37|1|42|
|`GG W TER`||Drinks|Bread and grains|0.64|1|95|
|`2RDBUL`||Drinks|Condiments|0.39|1|60|
|`SMK STBY PRE`||Condiments|Meat, poultry and seafood|0.92|1|23|
|`SSMKR APLE`||Condiments|Meat, poultry and seafood|0.92|2|39, 51|
|`LKK PD OYSTER SC`||Condiments|Instant noodles, canned food and snacks|0.66|1|37|
|`Lnirces`|3 Entrees|Prepared food and meals|Fresh vegetables|0.44|1|150|
|`4item`||Prepared food and meals|Desserts and ice cream|0.34|1|69|
|`JD SEC BSC 4`|Jimmy Dean Sausage, Egg & Cheese Biscuit (4-pack)|Prepared food and meals|Drinks|0.96|1|24|
|`JINGA JPN STY SWD`|Jinga Japanese Style Seaweed Salad|Prepared food and meals|Condiments|0.43|1|111|
|`ValueSpicyPep`|ValueSpicyPep Sub|Prepared food and meals|Non-food|0.90|1|21|
|`BOWI.`||Non-food|Fruit|0.28|1|39|
|`HD&SHLDRS CLASSI`||Non-food|Meat, poultry and seafood|0.63|1|128|
|`DV INT RE CD`||Non-food|Dairy, eggs and tofu|0.36|1|34|
|`SPARKLE 6 DR WHTE PA`||Non-food|Desserts and ice cream|0.53|1|131|
|`003040999 FEBRI E`||Non-food|Instant noodles, canned food and snacks|0.56|1|58|
|`AMITY WMNS FLP`||Non-food|Drinks|0.33|1|140|
|`BH ROLL`||Non-food|Prepared food and meals|0.98|1|149|
|`BW I ROLL`||Non-food|Prepared food and meals|0.98|1|149|
|`BWI ROLL`||Non-food|Prepared food and meals|0.98|1|149|
|`S EVRDY BASKET FILTE`||Non-food|Prepared food and meals|0.40|1|119|

### Only a brand name or internal store code (42 items)

|Receipt text|Verified name|True category|Predicted category|Confidence|Items|Pages|
|---|---|---|---|---:|---:|---|
|`Goo &Gather`|Good & Gather Jalapeno Cheddar Chicken Sausage|Meat, poultry and seafood|Desserts and ice cream|0.38|1|93|
|`FAIRLIFE`||Dairy, eggs and tofu|Fruit|0.26|1|126|
|`ORG VALLY UHT WHOLE`||Dairy, eggs and tofu|Fresh vegetables|0.38|2|133, 134|
|`Sargeno`||Dairy, eggs and tofu|Instant noodles, canned food and snacks|0.94|1|95|
|`Sargento`||Dairy, eggs and tofu|Instant noodles, canned food and snacks|0.40|1|91|
|`LIFEWAY`|Lifeway Raspberry Low-Fat Kefir|Dairy, eggs and tofu|Non-food|0.98|1|109|
|`SITE MERCH`|Chobani Raspberry Lemon Greek Yogurt|Dairy, eggs and tofu|Non-food|0.41|2|24, 34|
|`POST SOLD CRISE`|POST GOLD CRISP|Bread and grains|Dairy, eggs and tofu|0.64|1|20|
|`OrEo PUFFS`||Bread and grains|Instant noodles, canned food and snacks|0.35|1|51|
|`Oreo PUFFS`||Bread and grains|Instant noodles, canned food and snacks|0.35|1|39|
|`ACE COUNTRY`|ACE Bakery Country White Bread|Bread and grains|Drinks|0.45|1|22|
|`LEWIS MIXED SEED`|Lewis Bake Shop Multi-Seed Bread|Bread and grains|Drinks|0.44|1|119|
|`GOLD MEDAL`|Gold Medal All Purpose Flour|Bread and grains|Non-food|0.25|1|65|
|`288070477 HAAGEN DAZS`||Desserts and ice cream|Instant noodles, canned food and snacks|0.44|1|105|
|`MARUCHAN CUP 041789001250`||Instant noodles, canned food and snacks|Desserts and ice cream|0.89|1|16|
|`NISSIN CUP`||Instant noodles, canned food and snacks|Desserts and ice cream|0.66|4|16, 16, 16, 23|
|`BIBIGO`|Bibigo Korean BBQ Instant Stir Noodles|Instant noodles, canned food and snacks|Drinks|0.57|1|123|
|`RITZ`||Instant noodles, canned food and snacks|Drinks|0.79|1|24|
|`NISSIN`||Instant noodles, canned food and snacks|Condiments|0.46|1|123|
|`NISSIN BL0CK 070662010020`||Instant noodles, canned food and snacks|Condiments|0.51|1|16|
|`NISSIN BLOCK 070662010030`||Instant noodles, canned food and snacks|Condiments|0.60|1|16|
|`HOT CHICKEN`|Nissin Hot & Spicy Chicken Bowl Noodles|Instant noodles, canned food and snacks|Prepared food and meals|0.98|1|123|
|`SIMPLY`|Cheetos Simply White Cheddar Puffs|Instant noodles, canned food and snacks|Non-food|0.25|1|98|
|`GTS GOLDEN PINEAPPLE`|GT’s SYNERGY Golden Pineapple Kombucha|Drinks|Fruit|0.93|1|132|
|`TR0PICANA`||Drinks|Fruit|0.53|1|92|
|`SKIPPY RD FA 037600104990`||Condiments|Instant noodles, canned food and snacks|0.56|2|39, 51|
|`GVHOMESTYLE`|Great Value Homestyle Waffles|Prepared food and meals|Non-food|0.36|2|39, 51|
|`HANES ATHLET`||Non-food|Fresh vegetables|0.59|1|57|
|`Studo Artfct`||Non-food|Dairy, eggs and tofu|0.52|1|92|
|`Deal worthy`||Non-food|Bread and grains|0.18|1|57|
|`Scotch`||Non-food|Drinks|0.74|1|89|
|`Ro0m Essntls`||Non-food|Condiments|0.24|1|96|
|`253060031 up & L`||Non-food|Prepared food and meals|0.58|1|59|
|`253060323 up & Lp S9`||Non-food|Prepared food and meals|0.78|1|59|
|`JAPONESQUE`||Non-food|Prepared food and meals|0.69|1|154|

### Dish name misled by an ingredient word (34 items)

|Receipt text|Verified name|True category|Predicted category|Confidence|Items|Pages|
|---|---|---|---|---:|---:|---|
|`Spicy And Sour Sliced Potatoes`||Prepared food and meals|Fresh vegetables|0.56|1|49|
|`V07. Spicy And Sour Sliced Potatoes`||Prepared food and meals|Fresh vegetables|0.49|4|40, 45, 48, 50|
|`SEASONEDI CORN`||Prepared food and meals|Frozen vegetables|0.91|1|129|
|`VEGETABLE CRUNCHY RO`||Prepared food and meals|Frozen vegetables|0.68|1|131|
|`B1 Crispy Pork In Sweet & Sour Glaze`||Prepared food and meals|Meat, poultry and seafood|0.49|1|81|
|`Braised Pork Feet`||Prepared food and meals|Meat, poultry and seafood|0.93|1|82|
|`Breaded Tilapia In Sweet & Sour Sauce`||Prepared food and meals|Meat, poultry and seafood|0.93|1|73|
|`Classica Herbal Beef Bone Broth`||Prepared food and meals|Meat, poultry and seafood|0.63|5|52, 53, 54, 102, 106|
|`D6 Chef Special Fish Fillet In Spicy Sauce`||Prepared food and meals|Meat, poultry and seafood|0.83|2|80, 81|
|`E24 Spicy Prawn Dry Pot (Spicy)`||Prepared food and meals|Meat, poultry and seafood|0.46|2|19, 114|
|`Ib Classica Herbal Beef Bone Broth`||Prepared food and meals|Meat, poultry and seafood|0.70|5|101, 110, 116, 124, 130|
|`Lemon Garlic Scampi Shrimp`||Prepared food and meals|Meat, poultry and seafood|0.68|1|79|
|`Napa Cabbage W. Dry Prawn`||Prepared food and meals|Meat, poultry and seafood|0.76|3|19, 114, 120|
|`Spicy Crispy Dried Anchovies(spicy)`||Prepared food and meals|Meat, poultry and seafood|0.68|1|85|
|`Twice Cooked Pork Szechuan Style`||Prepared food and meals|Meat, poultry and seafood|0.91|1|18|
|`Value Ham&Salami Suh`||Prepared food and meals|Meat, poultry and seafood|0.88|1|46|
|`HOT DOG/COKE`||Prepared food and meals|Drinks|0.84|2|72, 88|
|`Beef w.Chili Oil Sauce`||Prepared food and meals|Condiments|0.83|1|18|

### Clear text, but unseen vocabulary (23 items)

|Receipt text|Verified name|True category|Predicted category|Confidence|Items|Pages|
|---|---|---|---|---:|---:|---|
|`CARA CARA 3 LB`||Fruit|Desserts and ice cream|0.40|1|118|
|`EYE OF ROUND /SHAB`||Meat, poultry and seafood|Non-food|0.98|1|111|
|`MONAKA STRWBERY`||Desserts and ice cream|Fruit|0.98|1|111|
|`MT MOCHI GREEN TEA`||Desserts and ice cream|Drinks|0.99|1|111|
|`MT MOCHI VANAILLA`||Desserts and ice cream|Prepared food and meals|0.82|1|111|
|`EE MEDIUM SHELLS`||Instant noodles, canned food and snacks|Meat, poultry and seafood|0.51|1|31|
|`HOR pREmIuM SoMEN`||Instant noodles, canned food and snacks|Condiments|0.66|1|38|
|`GV GRD CUMIN 078742259170`||Condiments|Frozen vegetables|0.77|1|34|
|`EE CORN OIL`||Condiments|Instant noodles, canned food and snacks|0.59|1|30|
|`Northeast Malatang`||Prepared food and meals|Fruit|0.69|1|127|
|`Nugget`||Prepared food and meals|Dairy, eggs and tofu|0.23|1|113|
|`Bi bim bab`||Prepared food and meals|Desserts and ice cream|0.96|1|12|
|`McDouble M) Deal`||Prepared food and meals|Desserts and ice cream|0.25|1|112|
|`G18.spicy Dry Pot With Frog Legs`||Prepared food and meals|Instant noodles, canned food and snacks|0.76|1|40|
|`LG Panini`||Prepared food and meals|Drinks|0.84|1|86|
|`MoDouble Ml Deal`||Prepared food and meals|Drinks|0.51|1|103|
|`Nugget 10pc`||Prepared food and meals|Non-food|0.61|1|107|
|`GOODWIPES`||Non-food|Fruit|0.62|1|118|
|`BOWL`||Non-food|Prepared food and meals|0.96|1|51|
|`Shuttlecock-Feather (CRCE)`||Non-food|Prepared food and meals|0.85|2|2, 67|
|`Shuttlecock-Nylon (CRCE)`||Non-food|Prepared food and meals|0.55|1|2|
|`Squash Ball (CRCE)`||Non-food|Prepared food and meals|0.97|1|68|

### On the boundary of neighboring categories (20 items)

|Receipt text|Verified name|True category|Predicted category|Confidence|Items|Pages|
|---|---|---|---|---:|---:|---|
|`BEANS GREEN`||Fresh vegetables|Frozen vegetables|0.83|1|122|
|`LEAF LET GREEN`||Fresh vegetables|Frozen vegetables|0.75|1|119|
|`BUTTERFLY CHOPS`||Meat, poultry and seafood|Prepared food and meals|0.97|1|117|
|`GG BEEF`||Meat, poultry and seafood|Prepared food and meals|0.52|1|91|
|`PORK RIB CHOPS`||Meat, poultry and seafood|Prepared food and meals|0.96|1|129|
|`UNAGI KABAYAKI`|Kabayaki eel (retail seafood)|Meat, poultry and seafood|Prepared food and meals|0.78|1|111|
|`Black Sesame Nuts Rice Ball`||Desserts and ice cream|Bread and grains|0.72|1|66|
|`LKF Rice Ball Sesame Paste`||Desserts and ice cream|Bread and grains|0.83|2|66, 66|
|`PUDDING`||Desserts and ice cream|Bread and grains|0.47|1|8|
|`SORBET`||Desserts and ice cream|Bread and grains|0.66|1|118|
|`Coconut Jelly`||Desserts and ice cream|Condiments|0.92|2|80, 81|
|`TWSTD CHURRO`||Desserts and ice cream|Prepared food and meals|0.67|1|88|
|`GG BEANS`|Good & Gather Low-Sodium Organic Canned Black Beans|Instant noodles, canned food and snacks|Fresh vegetables|0.71|1|91|
|`Lee Chicken Broth Mix 8oz`||Condiments|Prepared food and meals|0.72|1|41|
|`LG Pasta`||Prepared food and meals|Instant noodles, canned food and snacks|0.97|3|75, 76, 87|
|`LG Pasta ( 1 topping`||Prepared food and meals|Instant noodles, canned food and snacks|0.95|1|74|
