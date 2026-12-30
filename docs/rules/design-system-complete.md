# Resana Unified Design System & Styling Guide
**Version:** 1.0.0 (October 2026)  
**Standard for Services:** `jaryan-web`, `masir-web`, `resana-portal`, and all upcoming Resana ecosystem services.

---

## 1. Brand Color Palette & Gradients

The Resana brand uses a warm, high-contrast, modern palette designed for Persian and international user interfaces.

| Color Name | Hex Code | CSS Variable | Semantic Usage |
| :--- | :--- | :--- | :--- |
| **Copper (مس)** | `#FF9A4D` | `--copper` | Gradient start, accent highlights, active tags |
| **Red Copper (مس قرمز)** | `#FF5C47` | `--red-copper` | Primary brand action, primary buttons, focal points |
| **Violet (بنفش نئونی)** | `#8B5CF6` | `--violet` | Secondary accents, focus rings, tech accents |
| **Sky Blue (آبی آسمانی)** | `#38BDF8` | `--sky-blue` | Gradient end, telemetry badges, telemetry graphs |
| **Ink (جوهر تاریک)** | `#0B1020` | `--ink` | Night theme background, primary dark text |
| **Paper (کاغذ گرم)** | `#F6F4EF` | `--paper` | Day surface tint, warm cards background |

### Signature Brand Gradient
```css
--accent-gradient: linear-gradient(135deg, #FF9A4D 0%, #FF5C47 35%, #8B5CF6 70%, #38BDF8 100%);
```

---

## 2. Multi-Theme System Tokens

Resana uses 3 first-class themes configured via `data-theme` attribute on the `<html>` or `<body>` element:
1. `day` (Default light theme)
2. `night` (High-contrast OLED/dark theme)
3. `dark-blue` (Deep space blue gradient theme)

### Theme CSS Tokens Reference

```css
/* =============================================================================
 * 1. DAY THEME (Light)
 * ============================================================================= */
:root,
:root[data-theme="day"] {
  --bg-primary: #F8FAFC;
  --bg-secondary: #F1F5F9;
  --bg-card: #FFFFFF;
  --bg-surface: #FFFFFF;
  --bg-surface-subtle: #F8FAFC;
  --bg-surface-hover: #F1F5F9;
  --bg-overlay: rgba(11, 16, 32, 0.45);

  --text-primary: #0B1020;
  --text-secondary: #475569;
  --text-muted: #94A3B8;
  --text-on-accent: #FFFFFF;

  --accent-primary: #FF5C47;
  --accent-primary-hover: #E04834;
  --accent-secondary: #8B5CF6;
  --accent-secondary-hover: #7C3AED;
  --accent-subtle: rgba(255, 92, 71, 0.08);

  --border-color: rgba(11, 16, 32, 0.08);
  --border-color-hover: rgba(139, 92, 246, 0.3);
  --shadow-sm: 0 1px 2px 0 rgba(0, 0, 0, 0.04);
  --shadow-md: 0 4px 12px -2px rgba(11, 16, 32, 0.06), 0 2px 6px -1px rgba(11, 16, 32, 0.03);
  --shadow-lg: 0 12px 24px -4px rgba(11, 16, 32, 0.08), 0 4px 10px -2px rgba(11, 16, 32, 0.04);

  --radius-btn: 9999px;
  --radius-card: 1.25rem;
  --radius-input: 9999px;
  --radius-badge: 9999px;
}

/* =============================================================================
 * 2. NIGHT THEME (Dark)
 * ============================================================================= */
:root[data-theme="night"] {
  --bg-primary: #0B1020;
  --bg-secondary: #131A2E;
  --bg-card: #182238;
  --bg-surface: #1E2B47;
  --bg-surface-subtle: #141C30;
  --bg-surface-hover: #243354;
  --bg-overlay: rgba(0, 0, 0, 0.75);

  --text-primary: #F8FAFC;
  --text-secondary: #CBD5E1;
  --text-muted: #8393A8;
  --text-on-accent: #FFFFFF;

  --accent-primary: #FF705E;
  --accent-primary-hover: #FF5C47;
  --accent-secondary: #A78BFA;
  --accent-secondary-hover: #8B5CF6;
  --accent-subtle: rgba(255, 112, 94, 0.12);

  --border-color: rgba(255, 255, 255, 0.08);
  --border-color-hover: rgba(167, 139, 250, 0.4);
  --shadow-sm: 0 2px 4px rgba(0, 0, 0, 0.3);
  --shadow-md: 0 6px 16px rgba(0, 0, 0, 0.4);
  --shadow-lg: 0 16px 32px rgba(0, 0, 0, 0.5);

  --radius-btn: 9999px;
  --radius-card: 1.25rem;
  --radius-input: 9999px;
  --radius-badge: 9999px;
}

/* =============================================================================
 * 3. DARK-BLUE THEME (Deep Space Blue with Neon Glows)
 * ============================================================================= */
:root[data-theme="dark-blue"] {
  --bg-primary: #060913;
  --bg-secondary: #0D1426;
  --bg-card: linear-gradient(145deg, rgba(30, 41, 75, 0.6), rgba(15, 23, 42, 0.9));
  --bg-surface: linear-gradient(145deg, rgba(38, 50, 88, 0.7), rgba(22, 33, 62, 0.9));
  --bg-surface-subtle: rgba(13, 20, 38, 0.6);
  --bg-surface-hover: linear-gradient(145deg, rgba(45, 62, 105, 0.8), rgba(30, 45, 84, 0.95));
  --bg-overlay: rgba(6, 9, 19, 0.85);

  --text-primary: #F1F5F9;
  --text-secondary: #94A3B8;
  --text-muted: #64748B;
  --text-on-accent: #FFFFFF;

  --accent-primary: #38BDF8;
  --accent-primary-hover: #0EA5E9;
  --accent-secondary: #8B5CF6;
  --accent-secondary-hover: #7C3AED;
  --accent-subtle: rgba(56, 189, 248, 0.12);

  --border-color: rgba(139, 92, 246, 0.25);
  --border-color-hover: rgba(56, 189, 248, 0.6);
  --shadow-sm: 0 4px 12px rgba(0, 0, 0, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.05);
  --shadow-md: 0 8px 24px rgba(6, 9, 19, 0.7), 0 0 20px rgba(139, 92, 246, 0.15), inset 0 1px 0 rgba(255, 255, 255, 0.1);
  --shadow-lg: 0 16px 36px rgba(0, 0, 0, 0.8), 0 0 35px rgba(56, 189, 248, 0.3), inset 0 1px 0 rgba(255, 255, 255, 0.1);
  --shadow-glow: 0 0 40px rgba(139, 92, 246, 0.4);

  --radius-btn: 9999px;
  --radius-card: 1.25rem;
  --radius-input: 9999px;
  --radius-badge: 9999px;
}
```

---

## 3. Typography & Local Fonts

All services must load local font assets from `/public/fonts` without external Google Fonts dependencies (ensuring offline capability and Persian accessibility inside Iran).

### Font Declarations
```css
@font-face {
  font-family: 'Estedad';
  src: url('/fonts/iranyekan-regular.woff') format('woff');
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}

@font-face {
  font-family: 'Estedad';
  src: url('/fonts/iranyekan-medium.woff') format('woff');
  font-weight: 500;
  font-style: normal;
  font-display: swap;
}

@font-face {
  font-family: 'Estedad';
  src: url('/fonts/iranyekan-bold.woff') format('woff');
  font-weight: 700;
  font-style: normal;
  font-display: swap;
}

@font-face {
  font-family: 'Sora Variable';
  src: url('/fonts/cube.woff') format('woff');
  font-weight: normal;
  font-style: normal;
  font-display: swap;
}

/* RTL / Persian Typography */
html[lang="fa"],
html[dir="rtl"] {
  font-family: 'Estedad', Tahoma, sans-serif;
}

/* LTR / English Typography */
html[lang="en"],
html[dir="ltr"] {
  font-family: 'Sora Variable', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}
```

---

## 4. Reusable UI Components & Class Names

### 1. Pill Buttons (`.btn-primary` and `.btn-secondary`)
All buttons must be strictly pill-shaped (`rounded-full` or `var(--radius-btn)`).

```css
.btn-primary {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  background: var(--accent-gradient);
  background-size: 150% 150%;
  color: #FFFFFF;
  font-weight: 600;
  font-size: 0.875rem;
  padding: 0.65rem 1.6rem;
  border-radius: 9999px;
  border: none;
  cursor: pointer;
  box-shadow: 0 4px 15px rgba(255, 92, 71, 0.3), 0 0 20px rgba(139, 92, 246, 0.2);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  text-decoration: none;
  white-space: nowrap;
}

.btn-primary:hover:not(:disabled) {
  transform: translateY(-1.5px);
  background-position: 100% 0;
  box-shadow: 0 6px 25px rgba(255, 92, 71, 0.5), 0 0 30px rgba(56, 189, 248, 0.4);
  filter: brightness(1.1);
}

.btn-secondary {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  background: var(--bg-surface);
  color: var(--text-primary);
  font-weight: 500;
  font-size: 0.875rem;
  padding: 0.65rem 1.4rem;
  border-radius: 9999px;
  border: 1px solid var(--border-color);
  cursor: pointer;
  box-shadow: var(--shadow-sm);
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
  text-decoration: none;
  white-space: nowrap;
}

.btn-secondary:hover:not(:disabled) {
  background: var(--bg-surface-hover);
  border-color: var(--border-color-hover);
  transform: translateY(-1px);
}
```

### 2. Form Inputs & Select Dropdowns (`.input-primary`)
Supports dark mode options and RTL dropdown arrows without white background artifacts:

```css
.input-primary {
  width: 100%;
  background: var(--bg-surface);
  color: var(--text-primary);
  border: 1px solid var(--border-color);
  border-radius: 9999px;
  padding: 0.75rem 1.25rem;
  font-size: 0.875rem;
  outline: none;
  transition: all 0.2s ease;
}

.input-primary:focus {
  border-color: var(--accent-secondary);
  box-shadow: 0 0 0 3px rgba(139, 92, 246, 0.15);
}

/* Ensures dark-mode option dropdowns match theme background */
select.input-primary option,
select option {
  background-color: var(--bg-card) !important;
  color: var(--text-primary) !important;
}
```

### 3. Surface Cards (`.card`)
```css
.card {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-card);
  box-shadow: var(--shadow-sm);
  transition: all 0.3s ease;
  position: relative;
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  overflow: hidden;
}

.card::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0; bottom: 0;
  border-radius: inherit;
  background: radial-gradient(800px circle at var(--mouse-x, 50%) var(--mouse-y, 50%), rgba(255,255,255,0.06), transparent 40%);
  z-index: 0;
  pointer-events: none;
  opacity: 0;
  transition: opacity 0.5s ease;
}

.card:hover::before {
  opacity: 1;
}

.card:hover {
  border-color: var(--border-color-hover);
  box-shadow: var(--shadow-lg), var(--shadow-glow);
  transform: translateY(-2px);
}

.card > * {
  position: relative;
  z-index: 1;
}
```

### 4. Pill Badges (`.badge-*`)
```css
.badge {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.25rem 0.75rem;
  border-radius: 9999px;
  font-size: 0.75rem;
  font-weight: 600;
}

.badge-primary {
  background: var(--accent-subtle);
  color: var(--accent-primary);
  border: 1px solid rgba(255, 92, 71, 0.2);
}

.badge-secondary {
  background: var(--bg-surface);
  color: var(--text-secondary);
  border: 1px solid var(--border-color);
}

.badge-success {
  background: var(--success-bg);
  color: var(--success);
  border: 1px solid rgba(16, 185, 129, 0.2);
}

.badge-warning {
  background: var(--warning-bg);
  color: var(--warning);
  border: 1px solid rgba(245, 158, 11, 0.2);
}

.badge-danger {
  background: var(--danger-bg);
  color: var(--danger);
  border: 1px solid rgba(239, 68, 68, 0.2);
}
```

---

## 5. Security & Privacy Rules

1. **No Credentials in Frontend UI:** Never output default usernames or passwords on screens, even under development badges or mock helpers.
2. **Environment Variables:** All admin secrets (`NEXT_PUBLIC_ADMIN_USERNAME`, etc.) must be read exclusively from `.env.local` and never hardcoded in component JSX.
3. **Privacy by Default:** Do not transmit user search queries, tracker items, or saved jobs without explicit user authentication and consent.
4. **Attribution & 24h SLA:** All indexed sources retain canonical attribution with opt-out mechanisms.

---

## 6. How to Reuse for Next Service (`masir-web`, etc.)

1. Copy `/public/fonts` into the new service's `/public/fonts`.
2. Copy `app/globals.css` theme tokens and component classes.
3. Use `lucide-react` for all icons (zero emojis).
4. Apply pill buttons (`rounded-full`, `.btn-primary`, `.btn-secondary`).
5. Ensure `params: Promise<{ locale: string }>` in Next.js 15 pages.
