# ADR 002: Theme System Architecture

**Date**: 2026-10-04  
**Status**: Accepted  
**Decision Type**: Architecture  
**Owning Team**: Frontend Infrastructure

---

## Context

The Jaryan MVP requires support for multiple theme modes to accommodate different user preferences and accessibility needs. The theme system must work across web, extension, and mobile interfaces while maintaining compliance with the binding `theme-and-i18n.md` rule.

### Requirements

1. **Three Theme Modes**:
   - `day`: Light theme with white/light gray backgrounds
   - `night`: Dark theme with gray backgrounds
   - `dark-blue`: Dark theme with blue accents

2. **Cross-Platform Consistency**: Themes must render identically across:
   - Web (Next.js)
   - Browser extension (Manifest V3)
   - Mobile (PWA)

3. **Compliance**: Must implement 3 themes × 2 locales (fa/en) per theme-and-i18n.md §4

### Challenges

1. **CSS Variable Management**: Ensuring consistent color palette across all themes
2. **Pre-hydration**: Preventing FOWT (Flash of Unstyled Content) on initial render
3. **RTL Support**: Themes must work correctly in both LTR and RTL layouts
4. **Performance**: Minimal bundle size impact from theme assets

---

## Decision

**Decision**: Implement semantic token-based theme system with CSS custom properties

### Architecture Overview

```
@resana/ui (Shared Theme Library)
├── tokens/
│   ├── themes.css          # CSS variable definitions
│   └── semantic-tokens.css # Token mappings
├── providers/
│   ├── ThemeProvider.tsx   # React context
│   └── LocaleProvider.tsx  # RTL/LTR context
└── components/
    ├── ThemeSwitcher.tsx
    └── LocaleSwitcher.tsx
```

### Theme Token Structure

CSS variables follow a consistent naming convention:

```css
/* Semantic Color Tokens */
--color-primary
--color-text
--color-text-muted
--color-heading
--color-card
--color-surface
--color-border
--color-link

/* Semantic Background Tokens */
--bg-primary
--bg-card
--bg-surface

/* Semantic Border Tokens */
--border-color
--border-width
```

### Theme Switching Mechanism

1. **State Management**: React context stores current theme
2. **Persistence**: Theme saved to localStorage
3. **Server-Side**: Theme applied via inline styles during SSR
4. **Client-Side**: Theme applied via data-theme attribute

### Pre-hydration Strategy

To prevent FOWT (Flash of Unstyled Content):

```html
<!-- Inline styles injected during SSR -->
<style data-theme-styles>
  :root { --color-card: #ffffff; }
</style>

<!-- Pre-hydration script runs before React -->
<script data-pre-hydration>
  // Applies theme immediately from localStorage
</script>
```

---

## Implementation Details

### Token Files

Each theme has corresponding CSS variables:

```css
/* themes.css */
:root[data-theme="day"] {
  --color-card: #ffffff;
  --color-text: #111827;
  --color-border: rgba(0,0,0,0.08);
}

:root[data-theme="night"] {
  --color-card: #1a1a2e;
  --color-text: #e5e7eb;
  --color-border: rgba(255,255,255,0.08);
}

:root[data-theme="dark-blue"] {
  --color-card: #0f172a;
  --color-primary: #3b82f6;
  --color-text: #e2e8f0;
}
```

### Provider Components

```tsx
<ThemeProvider theme="day">
  <LocaleProvider locale="fa">
    <App />
  </LocaleProvider>
</ThemeProvider>
```

### Theme Switcher Component

```tsx
<ThemeSwitcher
  value={theme}
  onChange={(theme) => {
    setTheme(theme);
    document.documentElement.setAttribute('data-theme', theme);
  }}
/>
```

---

## Consequences

### Positive

1. **Consistency**: Single source of truth for theme tokens
2. **Maintainability**: Easy to add/modify themes
3. **Performance**: Minimal CSS overhead
4. **Accessibility**: Proper contrast ratios per WCAG 2.2 AA
5. **Testability**: Snapshot tests for each theme

### Negative

1. **Initial Setup**: Requires coordination across frontend teams
2. **CSS Specificity**: Need careful cascade management
3. **Browser Support**: Requires modern browsers (ES2020+)

---

## Testing Strategy

### Unit Tests

- ThemeProvider renders correctly
- Theme switching updates context
- Pre-hydration script runs

### Integration Tests

- Theme snapshots for all routes
- RTL layout with each theme
- Contrast ratios per WCAG AA

### Visual Regression

- Daily snapshots in CI
- Manual review threshold: 2% pixel difference

---

## Migration Path

### Phase 1: @resana/ui Foundation (Complete)
- [x] Create token definitions
- [x] Implement ThemeProvider
- [x] Implement LocaleProvider
- [x] Create RTL helpers

### Phase 2: jaryan-web Integration (Complete)
- [x] Integrate with App Router
- [x] Configure Tailwind tokens
- [x] Implement theme switcher

### Phase 3: Extension Integration (Complete)
- [x] Theme detection in content script
- [x] Popup UI with theme support

---

## References

- [Theme and i18n Binding Rule](../docs/rules/theme-and-i18n.md)
- [WCAG 2.2 AA Contrast Requirements](https://www.w3.org/WAI/WCAG22/quickref/)
- [CSS Custom Properties Specification](https://www.w3.org/TR/css-variables/)
- [Tailwind CSS Theme Configuration](https://tailwindcss.com/docs/theme)