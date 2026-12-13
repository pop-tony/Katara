# Katara Batch 1 — Design, Implementation, and Learning Guide

**Project:** Katara: An Intelligent Inventory Replenishment Agent for Small and Medium Enterprises (SMEs)  
**Team:** The White Lotus  
**Scope:** Learning historical product co-purchases and keeping a readable relationship knowledge base.

This guide covers the Batch 1 design, data contracts, code organization, demonstration, tests, and completion checklist. It is written for readers who are new to AI systems and Python.

## 1. What Katara is

Katara is a small, data-driven software agent. In this batch it observes three business datasets, checks that their identifiers agree, groups transaction lines into baskets, learns which product pairs appear together, saves those facts, and produces reports. “Agent” describes this bounded observe → analyze → remember → report cycle; it does not mean that Batch 1 independently takes business actions.

An SME can have thousands of receipts but no practical way to compare all the baskets by hand. A shop owner might know that some shoppers commonly buy Garri and Sugar, but may not know how often, whether it is a recurring pattern, or which other pairs are worth investigating. Katara turns the receipt history into consistent, countable evidence. A person can then inspect that evidence rather than relying only on memory.

### A first-year AI mental model

Think of a transaction as a small set of items in one shopping basket. If basket 17 contains Garri, Sugar, and Milk, Katara records three unordered pairs: Garri–Sugar, Garri–Milk, and Milk–Sugar. It repeats that work for all baskets, counts how many distinct baskets contain each pair, measures the count relative to the complete history, and remembers pairs that pass a minimum-count rule.

This is descriptive learning from examples. It tells us what was present together in the supplied records. It does not show that one purchase caused another, explain a shopper's reason, or guarantee that a pattern will persist.

### Batch 1 in the whole system

```text
Business records
      │
      ▼
Batch 1: validate → group baskets → count product pairs
      │
      ├──► Knowledge base (versioned JSON)
      └──► Relationship reports (CSV and Markdown)
                   │
                   ▼
        A later Katara batch can read the stored facts
```

Batch 1 owns the trustworthy, inspectable relationship layer. Keeping this responsibility small makes its results easier to explain, test, and review before any later component relies on them.

## 2. Dataset design

All three CSV files are UTF-8. Dates use ISO `YYYY-MM-DD`; IDs are stable text keys, not row numbers to be inferred. The files are intentionally separate: product descriptions belong in the catalog, time-varying stock belongs in inventory snapshots, and purchased items belong in transaction lines.

### `data/products.csv`

**Purpose:** The canonical catalog. It gives each item one stable ID and a readable name so transactions can refer to products without repeating descriptions.

| Column | Type | Example | Why it exists and how Katara uses it |
|---|---|---|---|
| `product_id` | Non-empty string; unique | `P001` | Primary key. Inventory and transaction rows must reference an ID in this file. |
| `product_name` | Non-empty string | `Garri` | Human-readable label in reports and the knowledge base. |
| `category` | Non-empty string | `Staples` | Descriptive grouping for people reviewing the catalog; not used to count pairs. |
| `unit` | Non-empty string | `kg` | Makes the catalog meaningful to an SME; it is not used as a transaction-pair weight. |

Example:

```csv
product_id,product_name,category,unit
P001,Garri,Staples,kg
P002,Sugar,Sweeteners,kg
P003,Milk,Dairy,litre
```

The supplied sample has 20 distinct products, from Garri and Sugar to Soap and Bottled Water. Names, categories, units, and sample prices are illustrative SME records, not a recommended price list.

### `data/inventory.csv`

**Purpose:** Dated observations of the quantity physically recorded at a business location. Batch 1 loads and validates the file, checks catalog references, and reports the number of records read. Inventory does not affect whether a pair is counted: co-purchases come from receipts.

| Column | Type | Example | Why it exists and how Katara uses it |
|---|---|---|---|
| `snapshot_date` | ISO date | `2026-01-01` | Identifies when the stock count was observed. |
| `product_id` | Catalog ID | `P001` | Links the observation to a product. Unknown IDs are rejected. |
| `quantity_on_hand` | Non-negative whole number | `21` | Records the observed physical quantity in the product's catalog unit; Batch 1 validates it, but does not use it to create relationships. |
| `location_id` | Non-empty string | `SHOP-01` | Distinguishes business locations and prevents two locations from being mistaken for duplicate snapshots. |

Example:

```csv
snapshot_date,product_id,quantity_on_hand,location_id
2026-01-01,P001,21,SHOP-01
2026-01-01,P002,22,SHOP-01
```

The supplied sample has 100 records: 20 catalog products observed at one shop on each of five dates. This repeated shape makes it possible to test dated inventory input without implying that stock levels form part of the relationship score.

### `data/transactions.csv`

**Purpose:** The source of customer basket evidence. Each row is one purchased product line, not necessarily one entire receipt. Rows with the same `transaction_id` are one basket.

| Column | Type | Example | Why it exists and how Katara uses it |
|---|---|---|---|
| `transaction_id` | Non-empty string | `T0002` | Groups multiple product lines into one receipt/basket. |
| `transaction_date` | ISO date | `2026-01-02` | Dates the purchase and supports traceability. |
| `customer_id` | Pseudonymous string; may be blank | `C016` | Lets the source represent a returning customer without a name. The Batch 1 pair counter does not use it and does not retain it in learned relationship records. Never put a real name, phone number, or other direct identifier here. |
| `product_id` | Catalog ID | `P001` | Identifies the purchased item; must exist in the product catalog. |
| `quantity` | Positive whole number | `4` | Preserves the recorded line quantity. Pair counting treats product presence as binary: buying four units still makes one product occurrence in that basket. |
| `unit_price` | Finite non-negative decimal | `8.50` | Preserves the recorded line price for context; it is not used in relationship calculations. |
| `currency` | Non-empty code | `GHS` | Makes the price's currency explicit. The sample uses Ghana cedis; the relationship engine ignores prices and currency. |

Example:

```csv
transaction_id,transaction_date,customer_id,product_id,quantity,unit_price,currency
T0002,2026-01-02,C016,P001,4,8.50,GHS
T0002,2026-01-02,C016,P002,4,18.00,GHS
```

The supplied CSV contains 200 distinct transaction IDs and 755 line rows. The difference is expected: a basket commonly contains several products. Empty baskets are not represented. A basket with only one distinct product is allowed but creates no product pair.

### Data-quality rules

The loader rejects missing files, missing required headers, empty required fields, duplicate catalog IDs, malformed dates/numbers, non-positive transaction quantities, negative stock, duplicate inventory snapshots for the same date/product/location, and references to unknown products. It fails with a file and row-specific message rather than silently dropping a record. Extra CSV columns are ignored so a business can retain unrelated source fields without changing the engine.

## 3. Batch 1 data flow

```mermaid
flowchart TD
    P[products.csv<br/>catalog and display names]
    I[inventory.csv<br/>dated stock observations]
    T[transactions.csv<br/>line items grouped by transaction_id]
    L[Data loader<br/>schema, type, and reference validation]
    E[Relationship engine<br/>distinct baskets → unordered pairs → counts and metrics]
    K[knowledge/relationships.json<br/>versioned machine-readable facts]
    R[reports/relationships.csv<br/>tabular result]
    M[reports/relationships.md<br/>readable summary]
    P --> L
    I --> L
    T --> L
    L --> E
    E --> K
    E --> R
    E --> M
```

The product catalog is loaded first because it is the reference list used to validate both other datasets. Inventory is read and validated but does not feed the pair counter. The transaction loader preserves typed lines; the engine groups those lines by transaction ID and converts each group to a set of product IDs. It then writes the same learned relationships to the JSON knowledge base and two report formats.

### Sequence diagram

```mermaid
sequenceDiagram
    actor Operator
    participant CLI as Katara command line
    participant Loader as Data loader
    participant Engine as Relationship engine
    participant KB as Knowledge base writer
    participant Reports as Report generator
    Operator->>CLI: Run Batch 1 with data directory and threshold
    CLI->>Loader: Load products, inventory, and transaction lines
    Loader-->>CLI: Validated DatasetBundle or clear input error
    CLI->>Engine: Discover relationships from transaction lines
    Engine-->>CLI: Sorted Relationship records
    CLI->>KB: Save JSON records and run metadata
    CLI->>Reports: Write CSV and Markdown
    CLI-->>Operator: Print input counts, output paths, and result count
```

## 4. Relationship discovery engine

### Goal and contract

- **Input:** Validated `TransactionLine` records, a product catalog keyed by ID, and a positive `min_occurrences` threshold.
- **Output:** A sorted list of `Relationship` records, each containing two product IDs/names, transaction count, support, directional and conservative confidence, qualitative labels, and lift.
- **No side effects:** The engine calculates results; separate modules persist and report them.

The implementation uses only Python's standard library: dictionaries and sets to form baskets, `Counter` to count products and pairs, and `itertools.combinations` to enumerate each pair. With 20 products and small CSV files, this keeps the core algorithm visible to students and avoids an unnecessary runtime dependency. A dataframe library can be useful for larger tabular transformations, but is not needed for this clearly defined set-and-count task.

### Internal steps

1. Group all line items by `transaction_id`.
2. Make a set of product IDs for each transaction. This removes duplicate product lines from the same basket.
3. Generate every two-product combination in each set. Combinations are unordered, so Garri–Sugar is the same relationship as Sugar–Garri.
4. Count the number of baskets containing each pair, and separately count how many baskets contain each individual product.
5. Apply the minimum occurrence filter. The default is two baskets; a user can set another positive integer.
6. Calculate and round the measures; sort by occurrence count descending and IDs ascending to make repeated runs easy to compare.

### Measures and labels

Let `N` be the number of distinct transaction IDs, `pair(A,B)` the number of baskets containing both products, and `basket(A)` the number containing product A.

```text
Occurrences(A,B)        = pair(A,B)
Support(A,B)            = pair(A,B) / N × 100
Confidence(A → B)        = pair(A,B) / basket(A) × 100
Confidence(B → A)        = pair(A,B) / basket(B) × 100
Reported confidence      = min(Confidence(A → B), Confidence(B → A))
Lift(A,B)                = pair(A,B) × N / (basket(A) × basket(B))
```

“Strength” is deliberately defined as a support band, not as a vague judgement:

| Strength | Support interval |
|---|---:|
| Weak | Below 10% |
| Medium | At least 10% and below 30% |
| Strong | At least 30% |

“Confidence level” is a separate, conservative label from reported confidence:

| Confidence level | Reported confidence |
|---|---:|
| Low | Below 30% |
| Medium | At least 30% and below 60% |
| High | At least 60% |

Lift is supplementary context: above 1 means the pair appears together more often than would be expected from the two individual basket rates under an independence comparison; below 1 means less often. It does not change the strength band. The minimum occurrence filter also guards against presenting a one-off coincidence as retained knowledge, but a small sample can still produce unstable percentages. Interpret every measure with the transaction count and business context.

### Worked examples

**One basket:** `Garri, Sugar, Milk` becomes the set `{Garri, Sugar, Milk}` and generates exactly these three unordered pairs:

```text
Garri–Sugar
Garri–Milk
Milk–Sugar
```

Each pair has one occurrence. If this were the entire dataset, each has 100% support because it is in the only basket; each directional confidence is also 100%. But the default minimum is two, so none would be retained. This demonstrates why a large-looking percentage is not enough without an occurrence count.

**Five-basket example:**

| Basket | Products |
|---|---|
| T1 | Garri, Sugar, Milk |
| T2 | Garri, Sugar |
| T3 | Garri, Milk |
| T4 | Sugar, Milk |
| T5 | Garri, Sugar |

For Garri–Sugar, the pair occurs in T1, T2, and T5: 3 occurrences. It appears in 3/5 = 60% of all baskets. Garri appears in 4 baskets and Sugar in 4, so both directional confidences are 3/4 = 75%; reported confidence is 75%, confidence level High, and support strength Strong. The pair also passes the default count threshold.

For Garri–Milk, the pair occurs in T1 and T3: 2 occurrences, 40% support, and 2/4 = 50% in both directions. Its strength is Strong and confidence level Medium. It is less frequent than Garri–Sugar in this example.

An illustrative “95% / 212 occurrences” record would mean 212 of about 223 baskets contained the pair: 212/223 × 100 ≈ 95.07%. It is an example of interpreting a record, not a result from the supplied 200-basket sample.

## 5. Katara knowledge base

The knowledge base is a versioned JSON file at `knowledge/relationships.json`. Each record represents one unordered product pair; IDs provide stable identity and names make the file readable. The top-level metadata records the schema version, UTC generation time, number of analyzed transaction baskets, selected threshold, and number of relationships.

Example record:

```json
{
  "product_a_id": "P001",
  "product_a_name": "Garri",
  "product_b_id": "P002",
  "product_b_name": "Sugar",
  "occurrences": 101,
  "support_percent": 50.5,
  "confidence_a_to_b_percent": 92.66,
  "confidence_b_to_a_percent": 77.69,
  "confidence_percent": 77.69,
  "confidence_level": "high",
  "strength": "strong",
  "lift": 1.426
}
```

The illustrative values above are the result of running the supplied sample. `occurrences` is transaction count, `support_percent` is the relationship's share of all baskets, and `confidence_percent` is the lower directional confidence. Thus a “95% strength, 212 occurrences” example is possible if its dataset contains roughly 223 baskets; it is not a fixed score or a hard-coded relationship.

Batch 1 stores no customer-level profile or direct identifier. The source schema permits a pseudonymous customer code, but the pair engine only uses transaction ID and product ID and the JSON record contains aggregate pair facts. Later components can read this stable file without re-reading every receipt, while retaining the ability to inspect how each summary was calculated.

The CSV report is convenient for sorting or classroom inspection; the Markdown report is a readable summary. JSON is the canonical structured knowledge format. These outputs are generated by running the program, not manually edited into a second source of truth.

## 6. Project structure and design decisions

```text
Katara/
├── data/
│   ├── products.csv
│   ├── inventory.csv
│   └── transactions.csv
├── docs/
│   └── batch1-design.md
├── knowledge/
│   └── relationships.json       # generated by a run
├── reports/
│   ├── relationships.csv        # generated by a run
│   └── relationships.md        # generated by a run
├── scripts/
│   └── generate_sample_data.py
├── src/
│   └── katara/
│       ├── __init__.py
│       ├── __main__.py
│       ├── data_loader.py
│       ├── knowledge_base.py
│       ├── main.py
│       ├── models.py
│       ├── relationship_engine.py
│       └── report_generator.py
├── tests/
│   └── test_batch1.py
├── pyproject.toml
└── README.md
```

| Path | Responsibility |
|---|---|
| `data/` | Input CSVs only; keep raw observations separate from generated knowledge. |
| `knowledge/` | Machine-readable retained relationship facts. |
| `reports/` | Human-readable/tabular views derived from the same engine result. |
| `src/katara/models.py` | Immutable dataclasses defining products, inventory records, transaction lines, the loaded bundle, and relationships. Typed records make the boundaries between modules explicit. |
| `src/katara/data_loader.py` | CSV reading, required-column checks, value parsing, and product-reference validation. It raises a clear `DataLoadError` rather than silently skipping bad rows. |
| `src/katara/relationship_engine.py` | Pure basket and pair calculations. It does not read or write files. |
| `src/katara/knowledge_base.py` | JSON serialization and top-level run metadata. |
| `src/katara/report_generator.py` | CSV and Markdown rendering of the same relationship list. |
| `src/katara/main.py` | CLI argument parsing and orchestration. |
| `src/katara/__init__.py`, `__main__.py` | Package marker/version and `python -m katara` entry point. |
| `scripts/generate_sample_data.py` | Deterministic generation of the requested sample counts for repeatable demos/tests. |
| `tests/test_batch1.py` | Focused unit tests for loading, validation, pair statistics, and output writing. |
| `docs/batch1-design.md` | Learning guide and implementation documentation. |
| `pyproject.toml` | Python project metadata and source-package discovery. The implementation uses only Python's standard library. |
| `README.md` | Short setup and run instructions linking to this full guide. |

The components are separated so a change to CSV parsing does not require changing the pair formulas, and report formatting does not alter learned facts. Immutable dataclasses keep a relationship's fields together without requiring a database server for this small local knowledge store.

## 7. Implementation plan and code map

The code is organized as a single pass through the data. The command-line entry point calls the loader, passes typed transaction lines to the engine, and gives the resulting list to both output writers.

```text
main()
 ├─ build_parser()
 ├─ load_datasets()
 │   ├─ load_products()
 │   ├─ load_inventory()
 │   └─ load_transactions()
 ├─ discover_relationships()
 ├─ save_knowledge_base()
 ├─ write_relationship_csv()
 └─ write_relationship_markdown()
```

### Data structures, classes, and functions

- **`Product`, `InventoryRecord`, `TransactionLine`, `DatasetBundle`, `Relationship`** (`models.py`): frozen dataclasses. A `Product` dictionary keyed by `product_id` gives direct lookup. A `DatasetBundle` holds that catalog plus tuples of validated inventory records and transaction lines. A `Relationship` stores all pair metrics and exposes `to_dict()` for stable serialization.
- **`DataLoadError`** (`data_loader.py`): the input-specific exception type.
- **`_read_rows(path, required_columns)`**: reads UTF-8-with-BOM-safe CSV, verifies headers, and returns row dictionaries.
- **`_required_text(...)`, `_parse_date(...)`**: small shared parsers that attach file/row context to invalid values.
- **`load_products(path)`**: builds the keyed catalog and enforces unique IDs.
- **`load_inventory(path, known_product_ids)`**: parses stock snapshots and checks IDs, quantities, and duplicate snapshot keys.
- **`load_transactions(path, known_product_ids)`**: parses each receipt line, validates numeric values and product IDs, and retains optional pseudonymous customer IDs only in the in-memory source record.
- **`load_datasets(...)`**: enforces the load order and returns one `DatasetBundle`.
- **`discover_relationships(lines, products, min_occurrences=2)`**: groups a dictionary of `transaction_id → set(product_id)`, counts single-product basket frequency in a `Counter`, counts pair frequency in another `Counter`, computes metrics, filters, and returns a deterministic list.
- **`_strength_for_support(...)`, `_confidence_label(...)`**: make the documented score bands explicit and centrally defined.
- **`save_knowledge_base(...)`**: creates the target folder and writes versioned JSON.
- **`write_relationship_csv(...)`, `write_relationship_markdown(...)`**: create the reports folder and render the result list in two formats.
- **`build_parser()`**: declares CLI options. **`_project_root()`** resolves defaults relative to the installed package location. **`main(argv=None)`** validates options, handles input errors, coordinates the modules, and prints a concise run summary.
- **`build_transactions()`**, **`write_csv(...)`**, and **`main()`** (`scripts/generate_sample_data.py`): produce repeatable synthetic baskets and the catalog/inventory CSVs. A fixed random seed makes the same sample on each run.

No pandas dependency is needed for the current CSV size and pair-by-set algorithm. Standard-library parsing and counters are intentionally used so first-year students can follow the full path from each row to each result. A future increase in data scale can be evaluated separately without changing the definitions in this guide.

## 8. Running and understanding the demonstration

From the project root in PowerShell:

```powershell
python scripts\generate_sample_data.py
$env:PYTHONPATH = "src"
python -m katara
```

The generator reports 20 products, 100 inventory records, and 200 distinct transaction baskets (755 line items). The engine groups all lines having the same transaction ID; it does not treat the 755 lines as 755 separate purchases.

For example, T0002 in the supplied file contains Garri and Sugar. The basket becomes `{P001, P002}` and contributes one count to pair `(P001, P002)`. T0004 and other baskets can contribute additional counts. A basket containing three unique items contributes three pairs. Repeating a product on two lines in one receipt still contributes only one occurrence for any pair involving that product.

The generated sample's leading results are:

| Pair | Occurrences | Support | Conservative confidence | Strength |
|---|---:|---:|---:|---|
| Garri ↔ Sugar | 101 | 50.50% | 77.69% | Strong |
| Rice ↔ Cooking Oil | 67 | 33.50% | 85.90% | Strong |
| Sugar ↔ Tea | 54 | 27.00% | 41.54% | Medium |
| Garri ↔ Tea | 53 | 26.50% | 48.62% | Medium |
| Sugar ↔ Bread | 53 | 26.50% | 40.77% | Medium |
| Garri ↔ Bread | 52 | 26.00% | 47.71% | Medium |
| Bread ↔ Tea | 50 | 25.00% | 80.65% | Medium |

In the complete run, 127 pairs occur at least twice and are written to `knowledge/relationships.json`, `reports/relationships.csv`, and `reports/relationships.md`. The retained pair count reflects the sample and default threshold, not a fixed product limit. The report includes all qualifying results; read its counts and confidence columns alongside the strength label.

## 9. Test cases and validation

Run the focused suite:

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

| Test | Input/condition | Expected result |
|---|---|---|
| Catalog/inventory/transaction loading | Two catalog items, one inventory row, and a two-line basket | Two products, one inventory record, two transaction lines loaded. |
| Invalid catalog reference | A transaction references `UNKNOWN` | `DataLoadError` identifies the row and unknown product ID. |
| Pair generation and metrics | Five baskets from the worked example; a repeated Garri line occurs in T1 | Garri–Sugar is counted 3 times (not 4), support is 60%, both directional confidences are 75%, confidence is High, strength is Strong. |
| Minimum count | Same five baskets with minimum 3 | Only the pair with three occurrences is retained. |
| Invalid threshold | Minimum set to 0 | Engine raises a clear `ValueError`; CLI rejects the argument. |
| Knowledge/report persistence | Two baskets both contain Garri and Sugar | JSON contains two occurrences and transaction count 2; CSV has one relationship row; Markdown includes both product names. |

The test suite checks the computed behavior rather than just implementation details. For a manual end-to-end check, regenerate sample CSVs, run `python -m katara`, confirm the three reported input counts, and open the JSON plus both report files. Change a transaction's product ID to an unknown value and rerun: the program should stop with a row-specific message and should not claim a successful learning run.

## 10. Batch 1 completion checklist

### Technical deliverables

- [ ] Keep the three CSV schemas and stable product IDs documented.
- [ ] Validate file presence, headers, dates, numeric values, duplicate keys, and foreign product IDs.
- [ ] Keep pair generation based on distinct products per distinct transaction.
- [ ] Use and document the minimum pair occurrence threshold and every reported metric.
- [ ] Save the relationship knowledge base in versioned JSON.
- [ ] Generate both CSV and Markdown relationship reports.
- [ ] Ensure generated sample inputs can be rebuilt with the fixed-seed script.
- [ ] Confirm the CLI prints counts and output locations and surfaces malformed input.

### Documentation deliverables

- [ ] Explain the agent's purpose, business context, and Batch 1 boundary in first-year-friendly language.
- [ ] Document each dataset field and include realistic example rows.
- [ ] Include the data-flow and sequence diagrams.
- [ ] Explain pair generation, count semantics, score labels, and worked examples.
- [ ] Describe project folders, modules, data structures, and function roles.
- [ ] Provide setup, execution, and test commands.

### Research and reasoning deliverables

- [ ] Explain that basket co-occurrence is descriptive evidence, not proof of cause.
- [ ] Explain why a percentage must be read with its occurrence count and sample size.
- [ ] Explain the difference between support, directional confidence, reported confidence, lift, and qualitative labels.
- [ ] Record the design rationale for excluding quantity, price, inventory level, and customer identity from pair counting.
- [ ] Review whether the selected count threshold and score bands are appropriate for the actual SME data before treating results as useful business knowledge.

### Testing deliverables

- [ ] Run all unit tests and retain the output in the team demonstration notes.
- [ ] Check the three sample input counts and the 200 distinct transaction IDs.
- [ ] Verify a known relationship by hand against its transaction baskets.
- [ ] Verify an unknown product reference fails clearly.
- [ ] Verify JSON, CSV, and Markdown are all regenerated from one run.

### Demonstration deliverables

- [ ] Show the sample product, inventory, and transaction records.
- [ ] Trace one two-product basket and one three-product basket into their pair contributions.
- [ ] Explain at least one pair's occurrences, support, directional confidence, confidence label, and strength.
- [ ] Open the saved JSON knowledge record and corresponding report rows.
- [ ] State the sample-data limits and avoid treating the synthetic sample as a measured business fact.

When all applicable checks are complete and the team can explain one result from raw basket rows through the saved knowledge record, Batch 1's learning layer is ready for review.
