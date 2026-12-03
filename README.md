# Open eClass Deadline Widget

A Python desktop widget that collects assignment deadlines from Open eClass and displays them with live countdowns.

## University selection

At startup, choose an institution from the built-in Greek Open eClass catalog in `universities.json`. The catalog is seeded from the [official Open eClass installations directory](https://docs.openeclass.org/el/4.3/installations); listed URLs are candidates and should be rechecked because installations can change.

**Current authentication support:** University of Western Macedonia (UOWM) is the only enabled and previously implemented CAS integration. Other universities are deliberately marked `catalog_only`: their login flows and page structures have not yet been verified. Selecting one displays an explanation and exits safely rather than trying UOWM-specific login assumptions.

## Changes in the multi-university branch

- Startup university picker; selected institution is saved in `config.json`.
- Per-university SQLite database names, preventing course-code collisions between institutions.
- Per-university credential files (`.env.<university_id>`) so credentials are not accidentally reused when switching institutions.
- Generic CAS login configuration and post-login validation against the selected eClass host.
- Existing UOWM `.env` and `eclass.db` are retained for backward compatibility.

## Run from source

1. Install dependencies with `pip install -r requirements.txt`.
2. Keep `universities.json` next to `runner.py`.
3. Run `python runner.py`.
4. Select UOWM to use the currently supported login adapter.

## Packaged build

Include `universities.json` alongside `runner.exe` and `config.json` in the packaged folder. The packaging workflow/spec must also bundle this JSON file.

## Security note

Credential storage remains file-based for now to avoid a dependency change in this first architecture step. Keep `.env*` files private and out of Git. A later change should migrate storage to Windows Credential Manager / Python keyring.

## Next steps

1. Verify additional university URLs and authentication providers with volunteers.
2. Implement and test a separate adapter for each confirmed login flow.
3. Compare Open eClass versions and assignment-page markup.
4. Evaluate official API access where institutions enable it.
5. Add automated tests and CI before enabling more universities.
