# Issue FE-001: Next.js 16 Version & Icon/Animation Library Misalignments

## Metadata
- **Issue ID**: FE-001
- **Severity**: Medium
- **Category**: Frontend Standards & Package Compliance
- **Component**: `services/jaryan-web/package.json`
- **Applicable Standards**:
  - `docs/rules/engineering-handbook.md §3` (Stack and Versions)
  - `docs/rules/engineering-handbook.md §7.3` (Frontend package.json standard)
  - `docs/rules/engineering-handbook.md §8.3` (Icons: lucide-react)

---

## 1. Description & Code Evidence

A review of `services/jaryan-web/package.json` reveals several discrepancies against the mandatory standards specified in **Handbook §3 & §7.3**:

```json
// Current services/jaryan-web/package.json
{
  "dependencies": {
    "@headlessui/react": "^2.2.10",
    "@heroicons/react": "^2.2.0",
    "framer-motion": "^14.0.0",
    "next": "^16.0.0",
    "next-intl": "^3.25.0",
    "lucide-react": "^1.52.0"
  }
}
```

Discrepancies identified:
1. **Next.js Version**: Configured with `^16.0.0` instead of the baseline `^16.3.8` (Next.js 16.3 introduced enhanced Server Actions and Cache Components).
2. **Animation Library**: Uses `framer-motion: ^14.0.0` instead of the official modern successor package `motion: ^13.5.0` (Framer Motion was rebranded to Motion).
3. **Redundant Icon Library**: Includes `@heroicons/react: ^2.2.0` alongside `lucide-react`. The Resana Design System strictly standardizes on `lucide-react` with `strokeWidth={1.75}`.
4. **Localization Version**: Uses `next-intl: ^3.25.0` instead of `^4.14.8` (Next-Intl v4 is required for Next.js 16 compatibility with `proxy.ts`).
5. **Missing Dev Dependencies**: Lacks `@axe-core/playwright` and `@tailwindcss/postcss` in devDependencies.

---

## 2. Impact & Risk Analysis

1. **Bundle Size Bloat**: Importing both `@heroicons/react` and `lucide-react` duplicates SVG assets in client bundles, violating the < 170KB JS budget for Iranian mobile connections (**Handbook §7.8**).
2. **Visual Inconsistency**: Icons from Heroicons differ in corner radius and stroke weights compared to `@resana/ui` design system primitives.

---

## 3. Expected Dependencies per Handbook (§7.3)

```json
{
  "dependencies": {
    "@resana/ui": "^3.0.0",
    "@tanstack/react-query": "^5.104.1",
    "lucide-react": "^1.49.0",
    "motion": "^13.5.0",
    "next": "^16.3.8",
    "next-intl": "^4.14.8",
    "openapi-fetch": "^0.17.0",
    "react": "^19.3.0",
    "react-dom": "^19.3.0",
    "react-hook-form": "^7.89.0",
    "zod": "^4.6.5"
  }
}
```

---

## 4. Remediation Steps

1. **Align Dependencies**: Update `services/jaryan-web/package.json` to pin standard versions.
2. **Remove Unused Libraries**: `pnpm remove @headlessui/react @heroicons/react framer-motion`.
3. **Install Standard Motion Package**: `pnpm add motion@^13.5.0 next-intl@^4.14.8`.
4. **Refactor Imports**: Replace `import { motion } from "framer-motion"` with `import { motion } from "motion/react"`.
