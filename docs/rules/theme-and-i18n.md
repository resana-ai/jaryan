# Theme and Internationalization Rules

**Status**: Binding  
**Applies to**: All Resana Products  
**Last Updated**: 2026-10-05

---

## §1. Mandatory Theme Support

All user-facing interfaces MUST support exactly three theme modes:

### Day Theme (`day`)
- **Primary Background**: `#ffffff` (Pure white)
- **Secondary Background**: `#f8fafc` (Slate 50)
- **Card Background**: `#ffffff` with `rgba(0,0,0,0.02)` border
- **Text Primary**: `#0f172a` (Slate 900)
- **Text Secondary**: `#64748b` (Slate 500)
- **Text Muted**: `#94a3b8` (Slate 400)
- **Accent Primary**: `#3b82f6` (Blue 500)
- **Accent Secondary**: `#10b981` (Emerald 500)
- **Border Color**: `rgba(0,0,0,0.08)`
- **Shadow**: `0 1px 3px rgba(0,0,0,0.1), 0 1px 2px rgba(0,0,0,0.06)`

### Night Theme (`night`)
- **Primary Background**: `#0f172a` (Slate 900)
- **Secondary Background**: `#1e293b` (Slate 800)
- **Card Background**: `#334155` (Slate 700) with `rgba(255,255,255,0.05)` border
- **Text Primary**: `#f1f5f9` (Slate 100)
- **Text Secondary**: `#cbd5e1` (Slate 300)
- **Text Muted**: `#94a3b8` (Slate 400)
- **Accent Primary**: `#60a5fa` (Blue 400)
- **Accent Secondary**: `#34d399` (Emerald 400)
- **Border Color**: `rgba(255,255,255,0.08)`
- **Shadow**: `0 4px 6px rgba(0,0,0,0.3), 0 2px 4px rgba(0,0,0,0.2)`

### Dark Blue Theme (`dark-blue`)
- **Primary Background**: `#060913`
- **Secondary Background**: `#0D1426`
- **Card Background**: `linear-gradient(145deg, rgba(30, 41, 75, 0.6), rgba(15, 23, 42, 0.9))`
- **Text Primary**: `#e2e8f0` (Slate 200)
- **Text Secondary**: `#cbd5e1` (Slate 300)
- **Text Muted**: `#94a3b8` (Slate 400)
- **Accent Primary**: `#38bdf8` (Sky Blue) with glow effect
- **Accent Secondary**: `#8b5cf6` (Violet 500)
- **Border Color**: `rgba(139, 92, 246, 0.25)`
- **Shadow**: `0 8px 24px rgba(6, 9, 19, 0.7), 0 0 20px rgba(139, 92, 246, 0.15)`
- **Glow Effect**: `box-shadow: 0 0 40px rgba(139, 92, 246, 0.4)`

---

## §2. Persian/English Language Support

All text content MUST support both Persian (`fa`) and English (`en`) locales:

### Text Direction Requirements
- **Persian (`fa`)**: RTL (right-to-left) layout
- **English (`en`)**: LTR (left-to-right) layout
- **Mixed Content**: Use CSS `dir="auto"` for automatic detection

### Font Requirements
- **Persian**: Primary font stack: `'Vazir', 'Tahoma', sans-serif`
- **English**: Primary font stack: `'Inter', -apple-system, sans-serif`
- **Fallback**: System fonts for better performance

### Typography Scale
```css
/* Headings */
--font-size-h1: clamp(1.75rem, 4vw, 2.25rem);
--font-size-h2: clamp(1.5rem, 3vw, 1.875rem);
--font-size-h3: clamp(1.25rem, 2.5vw, 1.5rem);

/* Body */
--font-size-base: 1rem;
--font-size-sm: 0.875rem;
--font-size-xs: 0.75rem;

/* Line Heights */
--line-height-tight: 1.25;
--line-height-normal: 1.5;
--line-height-relaxed: 1.75;
```

---

## §3. Component Styling Standards

### Buttons
```css
.btn-primary {
  background: var(--accent-gradient, var(--accent-primary));
  background-size: 150% 150%;
  color: var(--text-on-accent);
  border-radius: 9999px;
  padding: 0.75rem 1.5rem;
  font-weight: 600;
  transition: all 0.3s ease;
  box-shadow: var(--shadow-sm);
}

.btn-primary:hover {
  background-position: 100% 0;
  box-shadow: var(--shadow-md);
  transform: translateY(-1.5px);
  filter: brightness(1.1);
}

/* Dark Blue Theme Enhancement */
[data-theme="dark-blue"] .btn-primary {
  box-shadow: 0 4px 15px rgba(255, 92, 71, 0.3), 0 0 20px rgba(139, 92, 246, 0.2);
}
[data-theme="dark-blue"] .btn-primary:hover {
  box-shadow: 0 6px 25px rgba(255, 92, 71, 0.5), 0 0 30px rgba(56, 189, 248, 0.4);
}
```

### Cards
```css
.card {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: 1.25rem;
  padding: 1.5rem;
  box-shadow: var(--shadow-sm);
  transition: all 0.3s ease;
}

.card:hover {
  box-shadow: var(--shadow-md);
  transform: translateY(-2px);
}

/* Dark Blue Theme Enhancement */
[data-theme="dark-blue"] .card {
  backdrop-filter: blur(16px);
  box-shadow: var(--shadow-sm), inset 0 1px 0 rgba(255, 255, 255, 0.05);
}
[data-theme="dark-blue"] .card:hover {
  box-shadow: var(--shadow-lg), var(--shadow-glow);
}
```

### Inputs
```css
.input-primary {
  background: var(--bg-surface);
  border: 1px solid var(--border-color);
  border-radius: 0.5rem;
  padding: 0.75rem 1rem;
  color: var(--text-primary);
  transition: all 0.2s ease;
}

.input-primary:focus {
  border-color: var(--accent-primary);
  box-shadow: 0 0 0 3px rgba(59,130,246,0.1);
  outline: none;
}
```

---

## §4. Implementation Requirements

### CSS Custom Properties
All themes MUST be implemented using CSS custom properties:

```css
:root[data-theme="day"] {
  --bg-primary: #ffffff;
  --bg-secondary: #f8fafc;
  --bg-card: #ffffff;
  --text-primary: #0f172a;
  --text-secondary: #64748b;
  --text-muted: #94a3b8;
  --accent-primary: #3b82f6;
  --accent-secondary: #10b981;
  --border-color: rgba(0,0,0,0.08);
  --shadow-sm: 0 1px 3px rgba(0,0,0,0.1), 0 1px 2px rgba(0,0,0,0.06);
  --shadow-md: 0 4px 6px rgba(0,0,0,0.1), 0 2px 4px rgba(0,0,0,0.06);
}

:root[data-theme="night"] {
  --bg-primary: #0f172a;
  --bg-secondary: #1e293b;
  --bg-card: #334155;
  --text-primary: #f1f5f9;
  --text-secondary: #cbd5e1;
  --text-muted: #94a3b8;
  --accent-primary: #60a5fa;
  --accent-secondary: #34d399;
  --border-color: rgba(255,255,255,0.08);
  --shadow-sm: 0 4px 6px rgba(0,0,0,0.3), 0 2px 4px rgba(0,0,0,0.2);
  --shadow-md: 0 8px 15px rgba(0,0,0,0.3), 0 4px 6px rgba(0,0,0,0.2);
}

:root[data-theme="dark-blue"] {
  --bg-primary: #060913;
  --bg-secondary: #0D1426;
  --bg-card: linear-gradient(145deg, rgba(30, 41, 75, 0.6), rgba(15, 23, 42, 0.9));
  --text-primary: #e2e8f0;
  --text-secondary: #cbd5e1;
  --text-muted: #94a3b8;
  --accent-primary: #38bdf8;
  --accent-secondary: #8b5cf6;
  --border-color: rgba(139, 92, 246, 0.25);
  --glow-effect: 0 0 40px rgba(139, 92, 246, 0.4);
  --shadow-sm: 0 8px 32px rgba(59,130,246,0.1), 0 4px 16px rgba(0,0,0,0.2);
  --shadow-md: 0 12px 40px rgba(59,130,246,0.15), 0 8px 24px rgba(0,0,0,0.3);
}
```

### Theme Switcher Placement
Theme switcher MUST be placed in:
- **Primary Location**: Top-right navigation bar
- **Secondary Location**: User settings/preferences page
- **Mobile Location**: Navigation drawer or settings panel

### Language Switcher Placement
Language switcher MUST be placed:
- **Primary Location**: Top navigation bar, next to theme switcher
- **Format**: Flag icons or text labels (`EN`/`فا`)
- **Mobile**: Navigation drawer or header

---

## §5. Performance Requirements

### Bundle Size Limits
- **Theme CSS**: Maximum 15KB gzipped
- **Font Loading**: Use font-display: swap
- **Critical CSS**: Inline theme variables for FOUC prevention

### Loading Strategy
```html
<!-- Pre-hydration theme script -->
<script>
  (function() {
    const theme = localStorage.getItem('resana-theme') || 'day';
    const locale = localStorage.getItem('resana-locale') || 'fa';
    document.documentElement.setAttribute('data-theme', theme);
    document.documentElement.setAttribute('lang', locale);
    document.documentElement.setAttribute('dir', locale === 'fa' ? 'rtl' : 'ltr');
  })();
</script>
```

---

## §6. Accessibility Requirements

### Contrast Ratios (WCAG 2.2 AA)
- **Normal Text**: Minimum 4.5:1 contrast ratio
- **Large Text**: Minimum 3:1 contrast ratio
- **UI Components**: Minimum 3:1 contrast ratio

### Focus Management
- **Focus Indicators**: Visible focus rings on all interactive elements
- **Tab Order**: Logical tab navigation
- **Screen Readers**: Proper ARIA labels for theme/language switchers

---

## §7. Testing Requirements

### Visual Regression Tests
- Screenshot tests for all three themes
- Cross-browser compatibility (Chrome, Firefox, Safari, Edge)
- Mobile responsive testing

### Accessibility Tests
- Automated contrast ratio checking
- Screen reader compatibility
- Keyboard navigation testing

### Performance Tests
- Lighthouse scores ≥90 for all themes
- Theme switching latency <100ms
- Font loading optimization

---

## §8. Compliance Validation

This rule is **binding** and **mandatory**. Non-compliance blocks production deployment.

### Automated Checks
- [ ] Three themes implemented (`day`, `night`, `dark-blue`)
- [ ] Two locales supported (`fa`, `en`)
- [ ] CSS custom properties used
- [ ] Theme/language switchers present
- [ ] Contrast ratios meet WCAG AA
- [ ] Performance budgets met

### Manual Review
- [ ] Visual consistency across themes
- [ ] RTL/LTR layouts correct
- [ ] Typography scales properly
- [ ] Interactive elements have proper focus states

---

**Enforcement**: This rule supersedes individual team preferences. Violations require immediate remediation before code review approval.

**Questions**: Contact Frontend Architecture team for clarification or exemption requests.