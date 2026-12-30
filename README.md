# Flexible Income & Expense Parser

A Python console program that reads messy financial messages (bank SMS, receipts, personal notes) from a text file, extracts the important details, converts every amount to KGS and writes a clean report.

## Links

- **Presentation:** [Google Slides](https://docs.google.com/presentation/d/13obO55xwaAJFzdA4tn_tcyF664fbyZl9NDoVw6HIpbs/edit?usp=sharing)
- **Video walkthrough (20 min):** ADD_VIDEO_LINK_HERE

## How to Run

Python 3.10 or newer is required. No extra libraries are needed.

```bash
python parser.py                       # input.txt -> output_1.txt
python parser.py my_input.txt out.txt  # your own files
python run_tests.py                    # run all 10 tests
```

## Example

| Input line | Result |
|---|---|
| `Received +1500 USD salary from TechCorp` | INCOME, 1500.00 USD = 130,500.00 KGS, "salary from TechCorp" |
| `Coffee -4.50$` | EXPENSE, 4.50 USD = 391.50 KGS, "Coffee" |
| `Paid $50 lunch` | EXPENSE, 50.00 USD = 4,350.00 KGS, "lunch" |
| `+500 USD` | INCOME, 500.00 USD = 43,500.00 KGS, "Uncategorized" |
| `Transfer 100` | UNKNOWN, warning: Missing currency & type |

## Overview

### Design

The program is a pipeline. Each step is done by small functions with one responsibility:

```text
input.txt -> read lines -> parse each line -> convert and sum -> build report -> output_1.txt
```

| Step | Functions |
|---|---|
| Read | `read_lines` |
| Recognize one word | `parse_number`, `detect_currency`, `split_money_token` |
| Understand the line | `find_amount_index`, `find_currency_index`, `classify_transaction`, `extract_note` |
| Create a record | `parse_line`, `parse_lines`, `make_record`, `build_warning` |
| Custom templates | `match_template`, `parse_with_template` |
| Calculate | `convert_to_base`, `calculate_totals` |
| Write the report | `format_record`, `build_report`, `generate_report`, `main` |

### Challenges

- **Word order is not fixed.** The program looks at what each word means, not at its position.
- **Several numbers in one line.** In `Bought 2 books 500 KGS` the amount is 500, not 2. A number with a currency next to it has priority.
- **Different number formats.** `1,500.50`, `4,50` and `1500` are all valid, while `1.2.3` is reported as a missing amount instead of crashing the program.
- **Conflicting keywords.** In `Paid salary 20000 KGS` the verb `paid` is more important than the word `salary`.

### Possible Improvements

- Load current exchange rates from the internet instead of a fixed dictionary
- Support more currencies and keywords in other languages
- Read dates and build monthly reports

## Algorithms and Data Structures

**Data structures**

- **Dictionaries:** `EXCHANGE_RATES` stores rates, `CURRENCY_MAP` turns every currency spelling into one code, and each transaction is a dictionary
- **Sets:** keywords are stored in sets, so `words & KEYWORDS` quickly finds common words
- **Lists:** store the words of a line and all parsed records

**Parsing algorithm for one line**

1. Split the line into words.
2. Choose the amount: a number with an attached currency, then a number next to a currency, then a number with a sign, then the first number.
3. Find the currency attached to the amount, next to it, or anywhere in the line.
4. Find the type: attached `+`/`-`, then verbs (`received`, `paid`), then other keywords (`salary`, `bill`), then a separate sign at the start of the line.
5. The remaining words become the note. If nothing is left, the note is `Uncategorized`.
6. If something is missing, add a warning and do not include the entry in the totals.

The parser uses only string methods, without regular expressions. Each line is processed in O(n), where n is its length.

## Custom Templates (Bonus)

A header line sets a template for all lines below it:

```text
# TEMPLATE: [NOTE] | [AMOUNT] [CURRENCY] | [TYPE]
Monthly rent | 18000 KGS | expense
```

If a line does not match the template, the program parses it in the usual way.

## Tests

Inputs are in `tests/inputs`, expected reports are in `tests/outputs`.

| Test | What it checks |
|---|---|
| 01 | Example from the assignment |
| 02 | Different word order |
| 03 | Currency symbols attached to numbers |
| 04 | Currency codes and conversion |
| 05 | Number formats and corrupted numbers |
| 06 | Missing description |
| 07 | Missing type and separate signs |
| 08 | Missing amount or currency, several numbers |
| 09 | Custom templates |
| 10 | Empty file |

## Screenshots

**Program run**

![Program run](screenshots/run_demo.png)

**Tests**

![Tests](screenshots/tests_demo.png)

## Project Structure

```text
expense_parser/
├── parser.py          # main program
├── run_tests.py       # test runner
├── input.txt          # example input
├── output_1.txt       # example report
├── tests/
│   ├── inputs/        # input_01.txt ... input_10.txt
│   └── outputs/       # output_01.txt ... output_10.txt
├── screenshots/
└── README.md
```
