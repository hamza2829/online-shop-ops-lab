# Runbook: five most likely incidents

Run `python -m ops.analyze` first. It groups failures in `logs/*.log` and links each category to a section below.

## 1. Payment provider failures
**Signal:** `integration_failed` with `service=payment`; orders in `payment_failed`.
**Check:** cause `timeout`/`server_error`/`unavailable` = provider side; `card_declined`/`invalid_amount` = customer/data side.
**Act:** provider side: confirm the provider status, then run `python -m automation.retry_queue`. Customer side: no retry, contact the customer.
**Done when:** no new payment failures, queue shows `recovered`.

## 2. Shipping label failures
**Signal:** `service=shipping`; orders in `shipping_failed` with `payment_status=captured`.
**Check:** `invalid_address` means bad data, everything else is the carrier.
**Act:** fix the address on the order or wait for the carrier, then run the retry queue. Payment is not captured twice and stock is not reduced twice.
**Done when:** order is `confirmed` with a tracking number.

## 3. Stock mismatch or oversell
**Signal:** `low_stock`, `insufficient_stock:*` validation issues, `unknown_sku` in sync.
**Check:** compare `reports/low_stock_alert.json` with the warehouse export.
**Act:** run `python -m integrations.sync --from-api`; add missing SKUs to the catalogue; reorder items under the threshold.
**Done when:** the next sync reports 0 unknown SKUs and no oversold lines.

## 4. Order validation rejections
**Signal:** `order_rejected` with issue codes.
**Check:** `fraud_*` codes need manual review; `invalid_zip`/`missing_*` are data errors.
**Act:** fraud: review the order, never auto-approve. Data errors: contact the customer.
**Done when:** each rejected order is approved manually, corrected, or cancelled.

## 5. Warehouse sync errors
**Signal:** `bad_row` warnings or the sync job fails.
**Check:** the line numbers in the log; non-numeric stock, negative stock, missing columns.
**Act:** ask the warehouse to correct the export. Valid rows are already applied; rerun the sync after the fix (it is idempotent).
**Done when:** `sync_complete` shows `bad_rows: 0`.
