# Task 2: Data File Parser Package and CLI

## Project Description

This project is part of my Python Development Internship at Torodo.

The program reads 32 KL-3 tea delivery export files using Python. It loads grower information from `growers.csv` and validates each delivery record according to the given format specification.

It checks dates, shift details, grower codes, quantities, moisture values, FLC values and checksums. It also identifies duplicate records, cancelled bags and invalid lines.

Valid records are saved in `out/collections.jsonl`. Rejected records and their reasons are saved in `out/rejects.csv`. A summary of the processing results is saved in `out/summary.json`.

## How to Run

From the project root, run:

```bash
PYTHONPATH=starter python -m klparse exports --growers growers.csv --out out
```

## Results

- Files processed: 32
- Accepted records: 1,738
- Accepted quantity: 39,541.94 kg
- Rejected lines: 61
- Ignored lines: 15

## Testing

All 8 provided unit tests passed, and all output shape checks passed.
