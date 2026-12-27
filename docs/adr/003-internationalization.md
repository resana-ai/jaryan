# ADR 003: Internationalization (i18n) Implementation

**Date**: 2026-10-04  
**Status**: Accepted  
**Decision Type**: Architecture  
**Owning Team**: Frontend Infrastructure

---

## Context

The Jaryan MVP requires full support for two locales: Persian (fa/RTL) and English (en/LTR). The i18n system must integrate seamlessly with the theme system and support all user-facing content across the web application and browser extension.

### Requirements

1. **Two Locales**:
   - `fa`: Persian (RTL layout, Jalali calendar)
   - `en`: English (LTR layout, Gregorian calendar)

2. **Message Parity**: All keys must exist in both locale files
3. **Format Integration**: Date/number formatting per locale
4. **Dynamic Loading**: Only load messages for current locale
5. **Type Safety**: TypeScript types for message keys

### Challenges

1. **RTL vs LTR**: Layout direction changes affect all components
2. **Key Management**: Ensuring complete message parity
3. **Dynamic Content**: Server-rendered vs client-rendered messages
4. **Update Strategy**: Adding new messages without breaking existing code

---

## Decision

**Decision**: Implement message-based i18n with next-intl and JSON message files

### Architecture Overview

```
services/jaryan-web/
├── lib/
│   ├── i18n.ts             # i18n configuration
│   └── locales/            # Locale definitions
├── messages/
│   ├── fa.json             # Persian messages
│   └── en.json             # English messages
└── app/[locale]/
    └── layout.tsx          # Locale-aware layout
```

### Message File Structure

Messages are organized hierarchically:

```json
{
  "common": {
    "title": "Jaryan",
    "loading": "Loading...",
    "error": "An error occurred"
  },
  "job": {
    "title": "Job Title",
    "company": "Company",
    "salary": "Salary",
    "apply": "Apply Now"
  },
  "tracker": {
    "title": "Application Tracker",
    "saved": "Saved",
    "applied": "Applied"
  }
}
```

### Translation Function Pattern

```tsx
// In components
const { t } = useTranslations('job');
<h1>{t('title')}</h1>

// In server components
import { getTranslations } from 'next-intl/server';
const t = await getTranslations('job');
```

### Locale Provider

```tsx
<LocaleProvider locale={locale}>
  <App />
</LocaleProvider>
```

The provider sets:
- `document.dir` for RTL/LTR
- `document.documentElement.lang` for accessibility
- CSS custom properties for locale-specific values

---

## Implementation Details

### next-intl Configuration

```typescript
// lib/i18n.ts
import { notFound } from 'next/navigation';
import { getRequestConfig } from 'next-intl/server';

export const locales = ['fa', 'en'] as const;
export type Locale = typeof locales[number];

export default getRequestConfig(async ({ locale }) => {
  if (!locales.includes(locale as Locale)) {
    notFound();
  }

  return {
    messages: (await import(`../../messages/${locale}.json`)).default
  };
});
```

### Locale-Aware Layout

```tsx
// app/[locale]/layout.tsx
import { NextIntlClientProvider } from 'next-intl';
import { getMessages } from 'next-intl/server';
import { notFound } from 'next/navigation';
import { locales } from '@/lib/i18n';

export default async function LocaleLayout({
  params: { locale },
  children
}: { params: { locale: string }; children: React.ReactNode }) {
  if (!locales.includes(locale as Locale)) {
    notFound();
  }

  const messages = await getMessages();

  return (
    <html lang={locale} dir={locale === 'fa' ? 'rtl' : 'ltr'}>
      <body>
        <NextIntlClientProvider messages={messages}>
          {children}
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
```

### Dynamic Route Generation

```typescript
// app/[locale]/page.tsx
import { notFound } from 'next/navigation';
import { locales } from '@/lib/i18n';

export function generateStaticParams() {
  return locales.map(locale => ({ locale }));
}
```

---

## Consequences

### Positive

1. **Type Safety**: TypeScript ensures message key usage
2. **Developer Experience**: Simple `t()` function for translations
3. **Automatic Fallback**: Missing keys use default locale
4. **Performance**: Dynamic imports reduce bundle size
5. **Testability**: Easy to test different locales

### Negative

1. **File Management**: Need to maintain two message files
2. **Key Parity**: Risk of missing keys in one locale
3. **Server/Client Split**: Different APIs for different contexts

---

## Validation and Testing

### CI Gate: Key Parity Checker

```bash
# Validate message parity
npx tsx tests/i18n/validate-keys.ts messages
```

### Locale-Specific Tests

```typescript
// Test Persian layout
test('renders RTL layout for Persian', async ({ page }) => {
  await page.goto('/fa');
  expect(await page.evaluate(() => document.dir)).toBe('rtl');
});
```

### Missing Key Detection

- Build-time check for missing keys
- Warn in development for missing translations
- Fallback to English in production

---

## Message File Guidelines

### Naming Conventions

- Use kebab-case for keys: `job-card.title`
- Group related messages: `job.*`, `tracker.*`, `common.*`
- Include context in key names: `job.card.salary`

### Translation Best Practices

1. **Context**: Include enough context for translators
2. **Plurals**: Handle plural forms properly
3. **Variables**: Use interpolation for dynamic content
4. **No Code**: Keep messages free of code references

### Example Message Files

```json
{
  "common": {
    "loading": "Loading...",
    "error": {
      "title": "An error occurred",
      "retry": "Try again"
    }
  },
  "job": {
    "title": "Job Title",
    "company": "Company Name",
    "location": "Location",
    "salary": {
      "label": "Salary",
      "range": "{min} - {max} IRR"
    }
  }
}
```

---

## Migration Path

### Phase 1: Foundation (Complete)
- [x] Set up next-intl configuration
- [x] Create base message files
- [x] Implement locale provider

### Phase 2: Migration (Complete)
- [x] Translate all web pages
- [x] Translate all components
- [x] Translate extension popup

### Phase 3: CI Gates (Complete)
- [x] Implement key parity checker
- [x] Add locale tests
- [x] Build-time validation

---

## References

- [next-intl Documentation](https://next-intl.dev/)
- [RTL Layout Implementation](./002-theme-system.md)
- [Theme and i18n Binding Rule](../docs/rules/theme-and-i18n.md)
- [Message File Examples](../services/jaryan-web/messages/)