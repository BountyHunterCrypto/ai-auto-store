# Freelance Invoice Tracker CSV Template

# Freelance Invoice Tracker CSV Template

## 1. Raw CSV Template

Save as `invoices.csv`:

```csv
invoice_id,client_code,client_name,project_name,billing_type,issue_date,due_date,payment_terms,currency,qty_hours,unit_rate,reimbursable_exp,subtotal,tax_rate_pct,tax_amount,total_billed,status,paid_date,amount_paid_inv_curr,fx_rate_to_base,gross_base_curr,fees_base_curr,net_settled_base,payment_method,notes
```

## 2. Schema Specification

Base currency assumed `USD` (adjust `*_base_curr` logic to match home tax jurisdiction).

| Column | Type | Format / Allowed Values | Formula / Derivation |
| :--- | :--- | :--- | :--- |
| `invoice_id` | `string` | Unique `INV-YYYY-NNN` | Primary key; sequential |
| `client_code` | `string` | Uppercase 3–8 chars (`ACME`) | Grouping key for CLI/SQL queries |
| `client_name` | `string` | Legal entity name | Quote if containing commas |
| `project_name` | `string` | Short identifier | Repo or SOW name |
| `billing_type` | `enum` | `FIXED`, `HOURLY`, `RETAINER`, `EXPENSE` | Contract model |
| `issue_date` | `date` | `YYYY-MM-DD` (ISO 8601) | Date sent to client |
| `due_date` | `date` | `YYYY-MM-DD` (ISO 8601) | `issue_date + terms_days` |
| `payment_terms` | `enum` | `DUE_ON_RECEIPT`, `NET_15`, `NET_30`, `NET_45` | Contractual terms |
| `currency` | `string` | ISO 4217 (`USD`, `EUR`, `GBP`, `CAD`) | Invoice billing currency |
| `qty_hours` | `decimal` | `0.00` | `1.00` for fixed/retainer; hours for hourly |
| `unit_rate` | `decimal` | `0.00` | Milestone price or hourly rate |
| `reimbursable_exp` | `decimal` | `0.00` | Pass-through cloud/SaaS/travel costs |
| `subtotal` | `decimal` | `0.00` | `(qty_hours * unit_rate) + reimbursable_exp` |
| `tax_rate_pct` | `decimal` | `0.00` | VAT/GST/Sales tax percentage (e.g., `20.00`) |
| `tax_amount` | `decimal` | `0.00` | `ROUND(subtotal * (tax_rate_pct / 100), 2)` |
| `total_billed` | `decimal` | `0.00` | `subtotal + tax_amount` |
| `status` | `enum` | `DRAFT`, `SENT`, `PARTIAL`, `PAID`, `OVERDUE`, `VOID` | Lifecycle state |
| `paid_date` | `date` | `YYYY-MM-DD` or empty | Date funds cleared bank/processor |
| `amount_paid_inv_curr` | `decimal` | `0.00` | Gross received in invoice currency |
| `fx_rate_to_base` | `decimal` | `0.0000` | `1.0000` if `currency == base`; spot rate on `paid_date` |
| `gross_base_curr` | `decimal` | `0.00` | `ROUND(amount_paid_inv_curr * fx_rate_to_base, 2)` |
| `fees_base_curr` | `decimal` | `0.00` | Stripe/Wise/SWIFT fees deducted (tax-deductible) |
| `net_settled_base` | `decimal` | `0.00` | `gross_base_curr - fees_base_curr` |
| `payment_method` | `enum` | `ACH`, `WIRE`, `WISE`, `STRIPE`, `CHECK`, `CRYPTO`, empty | Settlement rail |
| `notes` | `string` | Free text (quoted) | PO#, wire ref, late fee notes, tax exemptions |

## 3. Setup

### Option A: Version-Controlled CSV + CLI (`duckdb` / `sqlite3`)
1. Initialize inside a private git repo alongside tax/receipt artifacts:
   ```bash
   mkdir -p ~/freelance-ops/ledger && cd ~/freelance-ops/ledger
   git init
   # Paste header into invoices.csv
   ```
2. Query directly without importing using DuckDB:
   ```bash
   # Accounts Receivable (Unpaid & Overdue)
   duckdb -c "
   SELECT invoice_id, client_code, due_date, currency, (total_billed - amount_paid_inv_curr) AS balance_due
   FROM read_csv_auto('invoices.csv')
   WHERE status IN ('SENT', 'PARTIAL', 'OVERDUE')
   ORDER BY due_date ASC;"

   # Quarterly Gross Revenue & Deductible Processing Fees (Cash Basis)
   duckdb -c "
   SELECT DATE_TRUNC('quarter', paid_date) AS quarter,
          SUM(gross_base_curr) AS gross_rev,
          SUM(fees_base_curr) AS total_fees,
          SUM(net_settled_base) AS net_cash
   FROM read_csv_auto('invoices.csv')
   WHERE status IN ('PAID', 'PARTIAL')
   GROUP BY 1 ORDER BY 1;"
   ```

### Option B: Google Sheets / Excel / LibreOffice Calc
1. Import `invoices.csv` with comma delimiter, UTF-8 encoding, and text format forced for `invoice_id` and `*_date` columns.
2. Freeze Row 1 and Columns `A:B`.
3. Apply spreadsheet formulas for Row 2 (drag down):
   - `M2` (`subtotal`): `=ROUND((J2*K2)+L2, 2)`
   - `O2` (`tax_amount`): `=ROUND(M2*(N2/100), 2)`
   - `P2` (`total_billed`): `=M2+O2`
   - `U2` (`gross_base_curr`): `=ROUND(S2*T2, 2)`
   - `W2` (`net_settled_base`): `=U2-V2`
   - Conditional formatting on `Q` (`status`): `=AND(Q2="SENT", G2<TODAY())` -> Highlight Red (`OVERDUE` alert).

## 4. Usage Workflow

### State Machine
```text
DRAFT ──(send)──► SENT ──(due_date < today)──►
