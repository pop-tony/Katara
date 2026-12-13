# Katara — Batch 1

**Katara: An Intelligent Inventory Replenishment Agent for Small and Medium Enterprises (SMEs)**  
**Team:** The White Lotus

Batch 1 is Katara's learning phase: it validates product, inventory, and transaction data; counts products purchased together; saves the resulting product relationships as a small knowledge base; and writes human-readable reports. It does not make operational decisions.

## Run it

From the project root, with Python 3.10 or later:

```powershell
python scripts\generate_sample_data.py
$env:PYTHONPATH = "src"
python -m katara
```

The sample generator is deterministic and writes exactly 20 products, 100 dated inventory records, and 200 distinct transaction baskets. The transaction CSV contains one row per product line, so it has more than 200 data rows.

Alternatively, install the package in editable mode with `python -m pip install -e .`, then run `python -m katara` without setting `PYTHONPATH`.

To run the tests:

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

For a different occurrence threshold or data/output directories:

```powershell
python -m katara --help
python -m katara --min-occurrences 3
```

By default, the program reads `data\products.csv`, `data\inventory.csv`, and `data\transactions.csv`; writes `knowledge\relationships.json`; and writes `reports\relationships.csv` and `reports\relationships.md`.

## Where to start

- [Batch 1 design and learning guide](docs/batch1-design.md) — project explanation, dataset definitions, diagrams, algorithm, knowledge format, component plan, walkthrough, and completion checklist.
- [Python package](src/katara) — loaders, association engine, knowledge writer, report writer, and command-line entry point.
- [Tests](tests) — focused checks for loading, validation, pair counting, and saved outputs.
- [Sample data](data) — the three input CSV files.
- [Sample-data generator](scripts/generate_sample_data.py) — reproducibly rebuilds the input CSVs.

## Project boundary

The Batch 1 engine describes historical co-purchases only. Product-pair statistics summarize the supplied transaction file; they do not establish causation or guarantee that future baskets will behave the same way. Read the design guide for the score definitions and limitations.
