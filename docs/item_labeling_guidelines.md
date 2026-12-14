# Labeling guidelines for the 12 receipt item categories

## Current training set rules, v2

The new training set is in `data/classification_v2`; see the [training data review](../data/classification_v2/label_audit.md) for the decisions and changes. The updates below take priority over the v1.1 rules further down.

- **C07** includes canned food (canned tuna, sardines and other canned meat), packaged savory snacks sold on their own, retail prepared dishes and convenience staples. First confirm how the item is sold, then apply the canned food rule. Drink cans and metal containers of cooking oil or seasoning powder follow the category of their content.
- **C04** includes retail meat, poultry, seafood and processed meat that is not canned. Fresh, plain frozen, smoked or pouched fish is judged by the product and its packaging. When a canned tag in the catalog conflicts with the packaging of the product with the same barcode, check the information about the physical product first.
- **C08** adds ready-to-drink tea, kombucha, sports drinks and energy drinks. Dairy kefir is C05. Drinks inside a set meal that are not sold separately follow the set meal.
- **C10 / C11** are judged by the whole dish and the sales unit. The pork and glass noodle dish in the review sheet is mainly pork, so it is C10; canteen set meals, freshly made staples from the sushi counter and freshly made pasta are C11.

## v1.1 rules (historical)

These apply to WildReceipt receipt item lines and Open Food Facts catalog products. Every sold item that can be judged gets one C01–C12 label. The integer label in the model is the category number minus one, for example C01 is 0 and C12 is 11.

## How to judge a record

1. **Confirm what is being sold.** The unit is one product or one meal that the buyer actually bought. Discounts, taxes, subtotals, deposits, cooking requests and free set-meal description lines are excluded. Two items priced separately are labeled separately; OCR lines that are stuck together and cannot be split go to review.
2. **Find what the item mainly is.** Read the full name and product form first, then the flavor, ingredients and use. For example, peanut-flavored protein powder is protein powder, and a ramen seasoning packet is seasoning. Cheese-flavored crackers are labeled as crackers.
3. **Judge how it is sold.** Use the original product description, storage or heating instructions on the packaging, the receipt layout, sections and price relations to separate fresh, frozen, packaged convenience food and freshly prepared meals. Supermarkets also sell freshly prepared meals, and restaurants can sell packaged goods. The store name and single keywords are only clues.
4. **Label with the table below and write down the evidence.** If two categories are still reasonable, or the name conflicts with the source, mark it "needs review". If the product can be identified but no category covers it, mark it "out of scope". Neither status enters supervised training or uses a model category number.

## Category dictionary

| ID | Category | Included items and boundaries | Examples |
|---|---|---|---|
| C01 | Fresh fruit | Whole, cut or peeled fruit sold fresh; unseasoned fruit platters of fresh fruit are also included. Juice is C08 and jam is C09. Frozen or dried fruit is outside this category. | Loose bananas, fresh-cut mango |
| C02 | Fresh vegetables | Vegetables and edible mushrooms sold fresh or chilled, and cleaned vegetables that are not cooked. For vegetable words on restaurant receipts, confirm whether they are separately sold fresh vegetables or a side dish description. | Bagged baby spinach, fresh mushrooms |
| C03 | Frozen vegetables | Mainly vegetables, with evidence of quick freezing, frozen storage or reliable packaging information. Simple cutting, blanching or light seasoning is still included; complete meals with meat or staples are judged again as a whole product. | Frozen peas, frozen mixed vegetables |
| C04 | Retail meat, poultry, seafood and processed meat | Sold as retail ingredients or packaged meat products, including fresh meat, frozen fish, bacon, ham and canned tuna. Being smoked or cooked does not by itself make an item C10. | Supermarket pork chops, packaged smoked salmon |
| C05 | Dairy, eggs and tofu | Mainly milk, yogurt, cheese, cream or butter, eggs or tofu. Baked goods with milk are C06 and nut butter is C09. Plant milk substitutes are not included automatically. | Plain yogurt, eggs, boxed tofu |
| C06 | Grains, baked goods and sweets | Grains such as rice, oats and flour, and bread, cookies, cakes, chocolate and candy. Microwave rice is C07 and chocolate spread is C09. | Raw brown rice, croissants, sandwich cookies |
| C07 | Noodles and convenience staples | Noodles and pasta in retail packaging, and items clearly sold as convenience staples. Dry noodles are included even if they must be boiled; microwave rice and frozen pizza are treated as packaged convenience food. | Dry pasta, cup noodles, microwave brown rice |
| C08 | Juice, drinking water, soda and alcohol | Includes ready-to-drink juice, blends that are mainly juice, drinking water, sparkling water, soda (including sugar-free) and alcohol for drinking. Applies to retail bottles and cans and to drinks sold by the glass in restaurants. | Orange juice, mineral water, cola, beer, wine, whisky |
| C09 | Condiments, spreads and cooking oil | Products for seasoning, spreading or cooking, including seasoning blends, jam, nut butter and oil. When the product name contains a dish name, check whether the package holds seasoning or a complete meal. | Ramen seasoning powder, hazelnut cocoa spread, olive oil |
| C10 | Freshly prepared meat, poultry and seafood dishes | Mainly meat, poultry or seafood and sold as one dish on a menu; a little garnish or a usual side is still included. Complete staple meals clearly sold as a set, or served on rice, noodles or flatbread, are C11. | Grilled fish à la carte, black pepper pork chop, fried chicken pieces à la carte |
| C11 | Freshly prepared staples, soups and set meals | Freshly made rice and noodle dishes, burgers, sandwiches, pizza, soups, and items clearly sold as a set meal. Fried rice with meat and chicken burgers still count as staples. | Fresh beef noodles, chicken rice, chicken nugget and fries meal |
| C12 | Non-food household goods | Physical non-food products for personal care, cleaning or daily household use. Service fees, deposits, items that cannot be identified and food without a category must not be put here. | Shampoo, dental floss, paper towels, batteries |

## Cases where annotators may disagree

| Case | Common rule |
|---|---|
| Drinks and condiments | Lemonade soda, zero-sugar cola and a glass of beer ordered in a restaurant are all C08. Cooking wine clearly marked for cooking and red wine vinegar are C09. Soda syrup that must be diluted and protein drink powder are marked out of scope. If it only says "fruit drink" and the content or type is unclear, check the product description first. |
| Fresh and frozen | When the standard name only says `Broccoli Florets`, both storage states are reasonable. Check the packaging or the sales section first. If the name says fresh, the catalog says frozen and there is no other evidence, keep both candidates C02/C03 and send it to review. |
| Meat dish with sides, or a whole set meal | Label the whole item C11 if it is marked combo or meal deal, or the menu shows that it is sold as a set. Label it C10 if the menu confirms that the fish fillet is à la carte and fries are the usual side. With only `FishnChips` or `ChickenNuggets&Fries`, just an "&" or a single price, always send it to review. |
| Set meal line and its component lines | A set meal is priced once: label the parent line C11 and exclude dish description lines that are not sold separately. If the `SetPorkChop` line is sold and priced on its own, use the menu to decide between a pork chop set meal (C11) and a single pork chop (C10). With only the `Set` prefix, send it to review. |
| Packaged staples and freshly made staples | Packaging, brewing or heating instructions support C07; evidence of ordering or a hot food counter supports C11. An abbreviated ramen line from Whole Foods cannot be decided from the store name alone. "Heat and eat" on packaged cooked food does not put every non-staple meat product into C07. |
| Ready-to-eat grains and convenience staples | Instant oatmeal sold as breakfast cereal stays in C06; microwave rice sold as the staple of a meal is C07. `Ready Rice Whole Grain Brown` is C07. |
| Combined foods | If the overall form is clear, label the whole product, for example peanut butter sandwich cookies are C06. A retail pack of tuna with crackers is put on hold if it has no common category; the restaurant set meal rule applies only to meals. |
| Misleading names, abbreviations, or the same name for different products | Check the generic name, ingredients, packaging or original receipt for the barcode. If `Hit Drinking Chocolate` is confirmed to be sandwich cookies, it can be C06; if the English input would mislead, mark it "input needs fixing", keep the original text and record why it was changed. The same printed name can mean different products in different transactions, so review before removing duplicates. |

## Review records and entry into training

Each review record keeps the original item name, store or barcode, source location, current label, candidate label, evidence and status. Prefer original evidence that points to the same sold product. Catalog tags and model predictions can be used for screening, but must not decide the label directly when they conflict with what the product is.

| Status | What happens to the training data |
|---|---|
| Decided | The evidence supports a single category and the input is usable; it enters training. |
| Needs review | Record the conflict and the candidate categories, and put it on hold. |
| Input needs fixing | The label has evidence, but the OCR or catalog name describes another product; add it after fixing it and keeping the source. |
| Out of scope / not an item line | Record why it is excluded; do not force it into the 12 categories. |

When annotators disagree, first decide whether facts about the product are missing or the category rules do not cover it. In the first case, check the original receipt or packaging; in the second, record the decision with positive and negative examples and apply it to the training and validation sets again. When reviewing older data under v1.1, also look for soda and alcohol among records that need review or were excluded.
