export type CategoryId =
  `${'C' | 'N'}${'01' | '02' | '03' | '04' | '05' | '06' | '07' | '08' | '09' | '10' | '11' | '12'}`;
export type CategorySchema = 'receipt-12-v2' | 'receipt-12-v4';
export type Workspace = 'personal' | 'demo';
export type Box = [number, number, number, number];
export type Preprocessing = 'original' | 'contrast' | 'padded' | 'upscale';
export type AmountField =
  | 'payment_cents'
  | 'subtotal_cents'
  | 'tax_cents'
  | 'tip_cents'
  | 'service_charge_cents'
  | 'discount_cents'
  | 'total_cents';
export type ReceiptField = 'store' | 'date' | AmountField;
export interface RecognitionCandidate {
  candidate_id: string;
  source: 'ocr' | 'layoutlmv3';
  text: string;
  label: string;
  box: Box;
  line_id: number;
  line_text: string;
  line_box: Box;
  confidence: number | null;
  ocr_confidence: number | null;
  amount_cents: number | null;
  date_value: string;
}
export interface DetectedText {
  text: string;
  box: Box;
  source_ids?: string[];
  reason?: string;
  kind?: string;
}
export interface ReceiptItem {
  item_id: string;
  original_name: string;
  name: string;
  price_cents: number | null;
  box: Box | null;
  amount_box?: Box | null;
  source_ids?: string[];
  options?: DetectedText[];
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
  /** Present only on a split bill. Null means the personal payment needs review. */
  payment_cents?: number | null;
  tip_cents?: number | null;
  service_charge_cents?: number | null;
  discount_cents?: number | null;
  discount_in_subtotal?: boolean;
  confirmed: boolean;
  discrepancy_acknowledged: boolean;
  field_boxes: Partial<Record<ReceiptField, Box>>;
  field_sources?: Partial<Record<ReceiptField, string[]>>;
  recognition_candidates?: RecognitionCandidate[];
  raw_fields?: unknown[];
  raw_ocr?: unknown;
  omitted_candidates?: DetectedText[];
  items: ReceiptItem[];
  corrections: Correction[];
  created_at: string;
  updated_at: string;
}
export type Stage = 'ocr' | 'fields' | 'pairing' | 'classification';
