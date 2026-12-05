# 17Lands card identity reconciliation

The reconciliation report audits the name-to-Scryfall identity boundary without changing source metrics or the canonical scoring model.

## Generated report

The canonical metrics publication workflow writes:

`website/static/data/reconciliation/{SET}/current.json`

Each record retains the complete observed metric object and includes the match kind, candidate Scryfall printing IDs, Oracle IDs, set codes, layouts, and any matching face name.

## Resolution rules

1. Exact full-name matches in the draft set take precedence.
2. Front-face names from Scryfall `card_faces` are considered when no exact same-set match exists.
3. Exact names and front-face names from other acquired set catalogs are reported as cross-set candidates.
4. A unique Oracle ID resolves card identity. A printing ID is emitted only when exactly one printing candidate remains.
5. Multiple Oracle IDs remain ambiguous. No candidate remains unmatched.

This distinction matters because 17Lands reports multifaced cards under the drafted face name, while Scryfall may store the combined card name. Reprints can also appear in 17Lands data under a different set's printing code.

## Scope and limitations

The report uses only acquired Scryfall catalogs under `website/static/data/sets/*/scryfall/*-cards.json`. An unmatched name means only that the supplied catalogs did not contain a candidate. It does not prove that the card is absent from Scryfall or the draft environment.

The report is intentionally diagnostic. It does not attach metrics to a printing, rewrite imported records, infer set membership, or change scoring. A unique Oracle identity with multiple printings remains printing-ambiguous. Review these reports before using their candidates to expand the importer or canonical card join.

## Rebuild locally

```bash
python3 scripts/reconcile_17lands_cards.py \
  --observed /path/to/observed.json \
  --catalog-root website/static/data/sets \
  --set SOS \
  --output website/static/data/reconciliation/SOS/current.json
```

Run its tests with:

```bash
python3 -m unittest scripts.test_reconcile_17lands_cards
```
