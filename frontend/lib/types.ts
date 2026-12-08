export type SourceCategory = "ec_platform" | "marketplace" | "directory";

export interface Source {
  id: number;
  source_name: string;
  source_category: SourceCategory;
  source_url: string | null;
  country: string;
  connection_type: string;
  connector_key: string;
  config: Record<string, unknown>;
  description: string | null;
  enabled: boolean;
  sort_order: number;
  last_checked_at: string | null;
  last_status: string | null;
  last_message: string | null;
  state: Record<string, unknown>;
  availability: string[];
  methods: string[];
  connector_label: string | null;
  platform: string | null;
  description_display?: string | null;
}

export interface Website {
  id: number;
  store_name: string | null;
  website_url: string;
  normalized_domain: string;
  detected_platform: string | null;
  platform_evidence: string | null;
  discovery_source_id: number | null;
  discovery_source_name: string | null;
  contact_page_url: string | null;
  email_address: string | null;
  email_source_url: string | null;
  has_contact_form: boolean;
  contact_status: string;
  discovery_date: string;
  last_checked_at: string | null;
  status: string;
  http_status: number | null;
  error_message: string | null;
}

export interface WebsitePage {
  items: Website[];
  total: number;
  page: number;
  page_size: number;
}

export interface JobEvent {
  t: string;
  level: "info" | "warning" | "error";
  msg: string;
}

export interface Job {
  id: number;
  source_id: number | null;
  source_name: string | null;
  created_at: string | null;
  started_at: string | null;
  completed_at: string | null;
  status: "queued" | "running" | "completed" | "failed" | "cancelling" | "cancelled";
  total_discovered: number;
  total_new: number;
  total_duplicates: number;
  total_invalid: number;
  total_filtered: number;
  total_failed: number;
  message: string | null;
  error_message: string | null;
  events: JobEvent[];
  contacts_total: number;
  contacts_done: number;
}

export interface ConnectorInfo {
  key: string;
  label: string;
  category: SourceCategory;
  platform: string | null;
  supported_methods: { name: string; label: string }[];
  default_config: Record<string, unknown>;
  notes: string;
}

export interface Meta {
  categories: Record<SourceCategory, string>;
  connection_types: Record<string, string>;
  connectors: ConnectorInfo[];
  methods: Record<string, string>;
  platforms: string[];
  desktop?: boolean;
}

export interface Facets {
  platforms: { name: string | null; count: number }[];
  sources: { id: number; name: string; count: number }[];
  totals: { websites: number; with_email: number; with_contact_page: number };
  status_labels: Record<string, string>;
  contact_labels: Record<string, string>;
}

export interface AppSetting {
  key: string;
  label: string;
  group: string;
  secret: boolean;
  help: string;
  url: string;
  is_set: boolean;
  value: string;
  origin: "ui" | "env" | "none";
}
