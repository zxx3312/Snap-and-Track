import type { CategoryId } from './types';

export const categories: { id: CategoryId; name: string; definition: string; color: string }[] = [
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
export const category = (id: CategoryId | null) => categories.find((c) => c.id === id);
export const isCategory = (value: unknown): value is CategoryId =>
  categories.some((c) => c.id === value);
