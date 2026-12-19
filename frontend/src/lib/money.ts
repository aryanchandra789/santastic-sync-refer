/**
 * Decimal-safe currency minor-unit conversion without IEEE-754 float math.
 * Follows AGENTS.md & DATA_MODEL.md Section 5.
 */

const ZERO_DECIMAL_CURRENCIES = new Set(['JPY', 'KRW', 'VND', 'CLP', 'ISK']);
const THREE_DECIMAL_CURRENCIES = new Set(['KWD', 'BHD', 'OMR', 'JOD', 'TND']);

export function getCurrencyExponent(currencyCode: string): number {
  const code = (currencyCode || 'USD').trim().toUpperCase();
  if (ZERO_DECIMAL_CURRENCIES.has(code)) return 0;
  if (THREE_DECIMAL_CURRENCIES.has(code)) return 3;
  return 2;
}

export function parseMajorToMinorUnits(raw: string, currencyCode: string): number {
  const cleaned = (raw || '').trim().replace(/,/g, '');
  if (!cleaned) {
    throw new Error('Please enter a valid non-negative amount.');
  }
  if (!/^\d+(\.\d+)?$/.test(cleaned)) {
    throw new Error('Amount must be a non-negative number.');
  }

  const exponent = getCurrencyExponent(currencyCode);
  const [wholePart, fracPart = ''] = cleaned.split('.');
  if (fracPart.length > exponent) {
    throw new Error(
      exponent === 0
        ? `${currencyCode.toUpperCase()} does not use fractional subunits.`
        : `${currencyCode.toUpperCase()} supports at most ${exponent} decimal places.`
    );
  }

  const paddedFrac = fracPart.padEnd(exponent, '0');
  const combinedDigits = `${wholePart}${paddedFrac}`.replace(/^0+(?=\d)/, '');
  const minor = Number.parseInt(combinedDigits || '0', 10);
  if (!Number.isSafeInteger(minor) || minor < 0) {
    throw new Error('Amount is out of supported range.');
  }
  return minor;
}

export function minorUnitsToInputString(amountMinor: number, currencyCode: string): string {
  const exponent = getCurrencyExponent(currencyCode);
  const safeMinor = Math.max(0, Math.trunc(amountMinor || 0));
  if (exponent === 0) {
    return String(safeMinor);
  }
  const str = String(safeMinor).padStart(exponent + 1, '0');
  const whole = str.slice(0, str.length - exponent);
  const frac = str.slice(str.length - exponent);
  return `${whole}.${frac}`;
}

export function formatMinorUnits(amountMinor: number, currencyCode: string): string {
  const code = (currencyCode || 'USD').trim().toUpperCase();
  const majorStr = minorUnitsToInputString(amountMinor, code);
  const exponent = getCurrencyExponent(code);
  const [whole, frac] = majorStr.split('.');
  const groupedWhole = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return exponent === 0 ? `${code} ${groupedWhole}` : `${code} ${groupedWhole}.${frac}`;
}
