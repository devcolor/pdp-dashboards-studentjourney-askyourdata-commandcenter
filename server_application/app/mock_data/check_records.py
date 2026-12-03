"""Check the dashboards' stored records match the tables: mise run api:check-records.

On PostgreSQL, ar_cohort_records is a materialized view. This compares it with
ar_cohort_records_live, the same SQL as a plain view, and exits with 1 if they differ, saying how
to fix it. On SQLite the records are a plain view, so they always match.
"""

import asyncio
import sys

from app.db.session import SessionLocal
from app.mock_data.cohort_records import VIEW_NAME, cohort_records_drift, refresh_cohort_records


async def _check(fix: bool) -> int:
    async with SessionLocal() as session:
        drift = await cohort_records_drift(session)
        if drift and fix:
            await refresh_cohort_records(session)
            await session.commit()
            print(f"{VIEW_NAME} was {drift:,} rows behind the tables. Refreshed it.")
            return 0
        if drift:
            print(
                f"{VIEW_NAME} is {drift:,} rows behind the tables: something wrote to them without "
                "refreshing it. Refresh now with mise run api:check-records --fix, and find the "
                "write that skipped refresh_cohort_records (app/mock_data/cohort_records.py)."
            )
            return 1
        print(f"{VIEW_NAME} matches the tables.")
        return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(_check(fix="--fix" in sys.argv[1:])))
