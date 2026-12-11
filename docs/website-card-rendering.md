# Website card-rendering shortcodes

The website exposes three reusable shortcodes. Keep card metadata and relationships in the reviewed catalog; shortcodes only render presentation.

## Mana symbols

Use one symbol per shortcode. The value may include braces or omit them.

```text
{{< mana "W" >}} {{< mana "2/W" >}} {{< mana "W/U" >}} {{< mana "W/P" >}}
{{< mana "S" >}} {{< mana "T" >}} {{< mana "Q" >}} {{< mana "E" >}}
```

The shortcode maps hybrid and phyrexian separators to Scryfall's SVG symbol filenames. It uses Scryfall's public card-symbol artwork rather than a five-symbol local approximation.

## Full card image

Provide an image URL from reviewed card metadata:

```text
{{< card-image name="Example Card" src="https://cards.scryfall.io/normal/front/..." >}}
```

## Inline card name with preview

```text
{{< card name="Example Card" image="https://cards.scryfall.io/normal/front/..." >}}
```

The preview appears on hover for pointer users. Clicking or tapping the name opens the shared Card Detail HUD. The HUD shows the full card face, both independent score models and their grades, and all matching archetype/synergy, functional-role, and downside detections. Each match identifies whether it changes an archetype score; metadata-only matches are explicitly marked as having no scoring effect.

Pass a set code when the card name appears in more than one draft format, or when you want a specific format's grades and detections. An optional Scryfall printing ID (`id`) selects an exact printing:

```text
{{< card name="Example Card" set="ECL" id="scryfall-printing-id" image="https://cards.scryfall.io/normal/front/..." >}}
{{< card-image name="Example Card" set="ECL" id="scryfall-printing-id" src="https://cards.scryfall.io/normal/front/..." >}}
```

A unique card name can be resolved automatically. If a name appears in multiple acquired formats, the HUD asks which format to inspect.

## Image provenance

The macOS app reads the reviewed catalog bundled in its app target. Overview images are fetched and checksum-verified before being cached in Application Support. Fetching happens when the reference view opens, not during a draft. The website currently references the official Wizards media URLs directly.
