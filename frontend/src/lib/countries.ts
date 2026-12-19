export interface CountryOption {
  code: string;
  name: string;
}

export const ISO_COUNTRIES: CountryOption[] = [
  { code: 'IN', name: 'India (IN)' },
  { code: 'US', name: 'United States (US)' },
  { code: 'GB', name: 'United Kingdom (GB)' },
  { code: 'CA', name: 'Canada (CA)' },
  { code: 'SG', name: 'Singapore (SG)' },
  { code: 'AU', name: 'Australia (AU)' },
  { code: 'DE', name: 'Germany (DE)' },
  { code: 'FR', name: 'France (FR)' },
  { code: 'JP', name: 'Japan (JP)' },
  { code: 'AE', name: 'United Arab Emirates (AE)' },
  { code: 'IE', name: 'Ireland (IE)' },
  { code: 'NL', name: 'Netherlands (NL)' },
  { code: 'PK', name: 'Pakistan (PK)' },
  { code: 'KR', name: 'South Korea (KR)' },
  { code: 'BR', name: 'Brazil (BR)' },
  { code: 'MX', name: 'Mexico (MX)' },
  { code: 'SE', name: 'Sweden (SE)' },
  { code: 'CH', name: 'Switzerland (CH)' },
  { code: 'ES', name: 'Spain (ES)' },
  { code: 'IT', name: 'Italy (IT)' },
  { code: 'NZ', name: 'New Zealand (NZ)' },
  { code: 'MY', name: 'Malaysia (MY)' },
  { code: 'TH', name: 'Thailand (TH)' },
  { code: 'ID', name: 'Indonesia (ID)' },
  { code: 'PH', name: 'Philippines (PH)' },
  { code: 'VN', name: 'Vietnam (VN)' },
  { code: 'LK', name: 'Sri Lanka (LK)' },
  { code: 'NP', name: 'Nepal (NP)' },
  { code: 'BD', name: 'Bangladesh (BD)' },
  { code: 'ZA', name: 'South Africa (ZA)' },
  { code: 'EG', name: 'Egypt (EG)' },
  { code: 'PE', name: 'Peru (PE)' },
];

export const CURRENCY_OPTIONS = [
  { code: 'INR', label: 'INR — Indian Rupee' },
  { code: 'USD', label: 'USD — US Dollar' },
  { code: 'EUR', label: 'EUR — Euro' },
  { code: 'GBP', label: 'GBP — British Pound' },
  { code: 'SGD', label: 'SGD — Singapore Dollar' },
  { code: 'CAD', label: 'CAD — Canadian Dollar' },
  { code: 'AUD', label: 'AUD — Australian Dollar' },
  { code: 'JPY', label: 'JPY — Japanese Yen' },
  { code: 'AED', label: 'AED — UAE Dirham' },
];
