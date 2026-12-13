# Acceptance criteria

## S0
- [ ] Clean install on 64-bit Windows with Python 3.13.
- [ ] CLI help works.
- [ ] Database initialization is idempotent.
- [ ] Foreign keys and WAL are enabled.
- [ ] Unit tests pass.
- [ ] Runtime data and logs are ignored by Git.

## S1-S4 (per source)
- [ ] Live request succeeds without bypassing access controls.
- [ ] Response schema and field mapping are tested with fixtures.
- [ ] Source timestamps and UTC conversion are verified.
- [ ] Pagination/incremental strategy is demonstrated.
- [ ] Duplicate rerun inserts zero duplicate normalized records.
- [ ] Failure state and bounded retry are tested.
- [ ] Data source terms and document rights are reviewed.

## S5
- [ ] Scheduler prevents overlapping runs for the same source.
- [ ] Restart/recovery is tested.
- [ ] Database integrity check passes.
- [ ] Export JSON/CSV is validated.
- [ ] Operations and troubleshooting docs are complete.
