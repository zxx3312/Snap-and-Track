import type { CategoryId, CategorySchema, Receipt } from './types';

type Category = { id: CategoryId; name: string; definition: string; color: string };
export const legacyCategories: Category[] = [
  { id: 'C01', name: 'Fruit', definition: 'Fresh fruit', color: '#6d8d42' },
  { id: 'C02', name: 'Vegetables', definition: 'Fresh vegetables', color: '#498465' },
  { id: 'C03', name: 'Frozen vegetables', definition: 'Frozen vegetables', color: '#81b2a4' },
  {
    id: 'C04',
    name: 'Meat & seafood',
    definition: 'Retail meat, poultry, seafood and processed meat',
    color: '#b87968',
  },
  {
    id: 'C05',
    name: 'Dairy, eggs & tofu',
    definition: 'Dairy products, eggs and tofu',
    color: '#c6a66b',
  },
  {
    id: 'C06',
    name: 'Grains & bakery',
    definition: 'Grains, baked goods and sweets',
    color: '#b68b51',
  },
  {
    id: 'C07',
    name: 'Packaged foods',
    definition:
      'Noodles, convenience staples, canned foods including canned fish, retail ready meals and packaged savory snacks',
    color: '#bd936f',
  },
  {
    id: 'C08',
    name: 'Drinks',
    definition: 'Juice, water, soda, alcohol, ready-to-drink tea and sports or energy drinks',
    color: '#769caf',
  },
  {
    id: 'C09',
    name: 'Pantry essentials',
    definition: 'Condiments, spreads and cooking oils',
    color: '#b4a04d',
  },
  {
    id: 'C10',
    name: 'Prepared meat',
    definition: 'Freshly prepared meat, poultry and seafood dishes',
    color: '#ab7070',
  },
  {
    id: 'C11',
    name: 'Meals & takeout',
    definition: 'Freshly prepared staples, soups, vegetable dishes and meal combinations',
    color: '#8c83a5',
  },
  {
    id: 'C12',
    name: 'Household',
    definition: 'Non-food household and personal care products',
    color: '#7b8d93',
  },
];
export const categories: Category[] = [
  { id: 'N01', name: 'Fruit', definition: 'Fresh fruit', color: '#6d8d42' },
  { id: 'N02', name: 'Vegetables', definition: 'Fresh vegetables', color: '#498465' },
  { id: 'N03', name: 'Frozen vegetables', definition: 'Frozen vegetables', color: '#81b2a4' },
  {
    id: 'N04',
    name: 'Meat & seafood',
    definition:
      'Retail meat, poultry, seafood and processed meat; canned fish belongs to Packaged foods',
    color: '#b87968',
  },
  {
    id: 'N05',
    name: 'Dairy, eggs & tofu',
    definition: 'Dairy products, eggs and tofu',
    color: '#c6a66b',
  },
  {
    id: 'N06',
    name: 'Bread & grains',
    definition: 'Bread, breakfast cereals, oats, flour and rice',
    color: '#b68b51',
  },
  {
    id: 'N07',
    name: 'Sweets & desserts',
    definition: 'Cakes, cookies, chocolate, candy, ice cream and pudding',
    color: '#ab7070',
  },
  {
    id: 'N08',
    name: 'Packaged foods',
    definition:
      'Instant noodles, pasta, canned foods including canned fish, and packaged savory snacks',
    color: '#bd936f',
  },
  {
    id: 'N09',
    name: 'Drinks',
    definition: 'Juice, water, soda, alcohol, ready-to-drink tea and sports or energy drinks',
    color: '#769caf',
  },
  {
    id: 'N10',
    name: 'Pantry essentials',
    definition: 'Condiments, sauces, spreads and cooking oils',
    color: '#b4a04d',
  },
  {
    id: 'N11',
    name: 'Prepared meals',
    definition:
      'Prepared dishes, meals, sandwiches, pizza, frozen ready meals and ready-to-eat rice',
    color: '#8c83a5',
  },
  {
    id: 'N12',
    name: 'Household',
    definition: 'Non-food household and personal care products',
    color: '#7b8d93',
  },
];
export const categoriesFor = (schema: CategorySchema) =>
  schema === 'receipt-12-v2' ? legacyCategories : categories;
export const reportingCategories = (receipts: Receipt[]) => [
  ...categories,
  ...legacyCategories
    .filter((c) => receipts.some((r) => r.items.some((i) => i.final_category === c.id)))
    .map((c) => ({ ...c, name: c.name + ' (earlier categories)' })),
];
export const category = (id: CategoryId | null) =>
  [...categories, ...legacyCategories].find((c) => c.id === id);
export const isCategory = (value: unknown): value is CategoryId =>
  [...categories, ...legacyCategories].some((c) => c.id === value);
export const isCategoryFor = (value: unknown, schema: CategorySchema) =>
  categoriesFor(schema).some((c) => c.id === value);
