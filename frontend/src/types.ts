export type CategoryId =
  `${'C' | 'N'}${'01' | '02' | '03' | '04' | '05' | '06' | '07' | '08' | '09' | '10' | '11' | '12'}`;
export type CategorySchema = 'receipt-12-v2' | 'receipt-12-v4';
export type Workspace = 'personal' | 'demo';
export type Box = [number, number, number, number];
export interface ReceiptItem {
  item_id: string;
  original_name: string;
  name: string;
  price_cents: number | null;
  box: Box | null;
  predicted_category: CategoryId | null;
  final_category: CategoryId | null;
  confidence: number | null;
  review_reasons?: string[];
  postprocessing?: {
    category: CategoryId;
    score: number;
    evidence: Record<string, string>;
    method: string;
  };
  model_prediction?: {
    category: CategoryId;
    confidence: number;
    category_schema_version: string;
  };
}
export interface Correction {
  at: string;
  item_id: string | null;
  field: string;
  before: unknown;
  after: unknown;
}
export interface Receipt {
  schema_version: 1;
  category_schema_version: CategorySchema;
  receipt_id: string;
  source: 'demo' | 'manual' | 'model';
  image_url: string;
  image_width: number;
  image_height: number;
  file_name: string;
  file_type: string;
  file_blob?: Blob;
  preview_blob?: Blob;
  warnings?: string[];
  model_category_schema_version?: string;
  store: string;
  date: string;
  currency: 'USD';
  subtotal_cents: number | null;
  tax_cents: number | null;
  total_cents: number | null;
  confirmed: boolean;
  discrepancy_acknowledged: boolean;
  field_boxes: Partial<
    Record<'store' | 'date' | 'subtotal_cents' | 'tax_cents' | 'total_cents', Box>
  >;
  items: ReceiptItem[];
  corrections: Correction[];
  created_at: string;
  updated_at: string;
}
export type Stage = 'ocr' | 'fields' | 'pairing' | 'classification';
