// Written by branding/apply_brand.py from branding/brand.json.
const kBrandCompany = 'RojaDesk';
const kBrandWebsiteUrl = '';
const kBrandPrivacyUrl = '';
const kBrandSourceUrl = 'https://github.com/Mohammad-Baghery/rojadesk';

/// Shown by the installer. Falls back to the license the app is published under.
const kBrandAgreementUrl = kBrandPrivacyUrl != ''
    ? kBrandPrivacyUrl
    : 'https://www.gnu.org/licenses/agpl-3.0.html';
