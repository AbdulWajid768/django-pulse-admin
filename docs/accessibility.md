# Accessibility

Pulse Admin aims to meet the Web Content Accessibility Guidelines (WCAG) 2.2 at
level AA on top of Django's admin, which is itself built with accessibility in
mind. **Pulse has not had a formal audit**, and this page does not claim
conformance. It lists what is built in, how it is checked, and the gaps we know
about.

Found a problem? Open an issue on
[GitHub](https://github.com/AbdulWajid768/django-pulse-admin/issues) with the
page, the browser and any assistive technology you use.

## Built in

**Keyboard**

- Everything Pulse adds can be reached and used with the keyboard. Focus is
  always visible.
- Charts take focus: ←/→ move the crosshair, and each chart has a "View as
  table" disclosure with the same numbers.
- Fieldset and inline tabs follow the ARIA tabs pattern: ←/→, Home and End
  move between tabs, and the tab with the first error opens first and shows an
  error count.
- Sortable rows (`pulse_sortable`) move with the arrow keys as well as by
  dragging.
- The "Rows" and language menus apply at once when chosen with a pointer. From
  the keyboard they wait for the Apply button (or Enter), so moving through the
  options does not reload the page (WCAG 3.2.2, On Input).
- The dashboard's Customize mode uses buttons (move earlier, move later, hide)
  rather than drag and drop. Each is labelled with the widget's name.
- Related-object dialogs are native `<dialog>` elements opened as modals, so
  focus stays inside them and Esc closes them.
- **Shortcuts.** Single-key shortcuts (`/ ? n j k x [ ] g h`) can be turned off
  by each user in the shortcuts panel (press **?**), or for everyone with
  `KEYBOARD_SHORTCUTS = False`, as WCAG 2.1.4 (Character Key Shortcuts) asks.
  Shortcuts with Ctrl or ⌘ stay on.

**Screen readers**

- Toasts are announced through a `role="status"` live region and stay while
  hovered or focused. Warnings and errors are not turned into toasts: they stay
  in the page.
- Charts have an `aria-label` and a data table.
- Menus and toggles expose their state (`aria-expanded`, `aria-pressed`), and
  icon-only buttons have labels.
- Filter chips are a labelled list, and each remove button names its filter.

**Visual**

- The four theme presets were chosen so button text meets AA contrast (4.5:1)
  in light and dark mode. Text on a custom `BRAND_COLOR` is black or white,
  whichever has more contrast.
- Changes are shown by arrow and sign, not colour alone. The chart palette was
  checked for colour-vision deficiency in both modes.
- `prefers-reduced-motion` turns off animations and transitions.
- Forced-colours (Windows High Contrast) mode keeps borders, focus rings and
  selected states visible.
- Users can choose larger text in the Appearance panel, and the layout
  reflows down to phone widths.

## How it is checked

- The JavaScript test suite (jsdom) covers keyboard behaviour: tabs, the Apply
  button, shortcuts and the switch that turns them off, toasts, sortable rows
  and the Customize buttons.
- Features are tried with the keyboard alone in a Chromium browser during
  development.
- Preset contrast was calculated by hand when the presets were made; no test
  checks it automatically.

## Known gaps

- No systematic testing yet with screen readers (NVDA, JAWS, VoiceOver,
  TalkBack) or speech input.
- No automated audit (such as axe) runs in CI.
- Hidden conditional fields (`pulse_conditional_fields`) disappear without an
  announcement when the field they depend on changes.
- A custom theme (`--pa-*` variables) or `BRAND_COLOR` can lower contrast
  elsewhere on the page; check your colours.
- Pages from third-party admin apps keep their own markup; Pulse only restyles
  them.
